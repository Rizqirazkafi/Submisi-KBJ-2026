import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { DockerInstrument } from '@/instruments/DockerInstrument.ts';
import { LedgerInstrument } from '@/instruments/LedgerInstrument.ts';
import { RedisInstrument } from '@/instruments/RedisInstrument.ts';
import { sha256b64 } from '@/utils/dpop.ts';
import { configHash } from '@/utils/config.ts';
import { RecoveryGateProcedure } from '@/procedures/RecoveryGateProcedure.ts';
import { TrialCleanupProcedure } from '@/procedures/TrialCleanupProcedure.ts';
import {
  waitRedis, waitRedisRole,
  FAILOVER_REDIS_COMMAND_TIMEOUT_MS,
} from '@/utils/trial/trial-readiness.ts';
import { wallNow, sleepUntil } from '@/utils/trial/trial-clock.ts';
import { replicationOffset } from '@/utils/trial/redis-info.ts';
import { requestProof } from '@/utils/trial/trial-http.ts';
import { inspectReplayState, validateRestorationEvidence } from '@/utils/trial/trial-replay-state.ts';
import {
  TrialOutcome,
} from '@/utils/trial/trial-outcome.ts';
import { TrialReplay } from '@/utils/trial/trial-replay.ts';
import { setupTrialInfrastructure, createTrialProofAndResourceServer } from '@/utils/trial/trial-setup.ts';
import type {
  ExperimentConfig, ExperimentTrial, TrialFaultContext, DockerContainerInstrument,
  LazyFSInstrumentInterface, RedisTreatment, ResourceServerControl,
  ResumeResult,
} from '@/types/index.ts';

type TrialFailureProcedure = {
  failureModel: string;
  prepareFault?(context: TrialFaultContext): Promise<void>;
  execute(context: TrialFaultContext): Promise<TrialFaultContext>;
};

type RunTrialOptions = {
  config: ExperimentConfig;
  trial: ExperimentTrial;
  runId: string;
  rootDir: string;
  failureProcedure: TrialFailureProcedure | null;
  smoke?: boolean;
};

export class TrialRunner {
  // Trial paths and execution metadata
  private readonly runDir: string;
  private readonly trialDir: string;
  private ledger: LedgerInstrument | null = null;
  private result: ResumeResult | undefined;
  private cleanupStatus = 'not_started';
  private executionStage = 'trial_initialization';
  private acceptanceAck: { redisAck: boolean | undefined; httpAck: boolean } | null = null;
  private preFaultStatePresent: boolean | null = null;

  // Infrastructure and Redis resources
  private redisInfra: DockerInstrument | null = null;
  private replicaInfra: DockerInstrument | null = null;
  private readonly redisInfras: DockerContainerInstrument[] = [];
  private redis: RedisInstrument | null = null;
  private serverRedis: RedisInstrument | null = null;
  private replicaRedis: RedisInstrument | null = null;
  private lazyfs: LazyFSInstrumentInterface | null = null;
  private treatment: RedisTreatment | null = null;

  // Initial proof and replay state
  private proof: string | null = null;
  private proofIatSeconds: number | null = null;
  private token: string | null = null;
  private resource: ResourceServerControl | null = null;
  private address: { port: number } | null = null;
  private replayKey: string | null = null;
  private outcome: TrialOutcome;

  constructor(
    private readonly config: ExperimentConfig,
    private readonly trial: ExperimentTrial,
    private readonly runId: string,
    rootDir: string,
    private readonly failureProcedure: TrialFailureProcedure | null,
    private readonly smoke = false,
  ) {
    this.runDir = path.join(rootDir, 'results', runId);
    this.trialDir = path.join(this.runDir, 'trials', trial.trialId);
    const startedAt = wallNow();
    this.outcome = new TrialOutcome(
      config,
      trial,
      runId,
      smoke,
      startedAt,
    );
  }

  private event = async (eventType: string, details: Record<string, unknown> = {}) => {
    if (!this.ledger) throw new Error('Trial ledger is not open');
    return this.ledger.append({
      ...details,
      experimentId: this.config.experimentId,
      trialId: this.trial.trialId,
      eventType,
      durability: this.trial.durability,
      failureModel: this.trial.failureModel,
      mitigation: this.trial.mitigation,
      replicaLagMode: this.trial.replicaLagMode ?? 'none',
      replayDelayMs: this.trial.replayDelayMs ?? 0,
      proofValidityMs: this.trial.proofValidityMs ?? this.config.profile.proofValidityMs,
      targetDeltaMs: this.trial.ackToFaultMs,
    });
  };

  async execute(): Promise<ResumeResult> {
    try {
      await this.initialize();
      await this.acceptInitialProof();
      await this.executeFault();
      await this.recoverAndInspect();
      await this.classify();
    } catch (error) {
      this.outcome.acceptanceAck = this.acceptanceAck;
      this.outcome.preFaultStatePresent = this.preFaultStatePresent;
      this.outcome.executionStage = this.executionStage;
      this.result = this.outcome.infrastructureFailure(error);
      if (this.ledger) {
        await this.event('trial_infrastructure_failure', {
          errorStage: this.executionStage,
          errorCode: this.result?.errorCode,
          errorDetail: this.result?.errorDetail,
        }).catch(() => { });
      }
    } finally {
      await this.cleanup();
    }
    return this.result!;
  }

  // Inisialisasi trial: buat direktori, buka ledger, setup infrastruktur, buat proof dan resource server
  private async initialize(): Promise<void> {

    // Buat direktori trial dan buka ledger untuk mencatat event trial
    await mkdir(this.trialDir, { recursive: true, mode: 0o700 });
    this.ledger = await new LedgerInstrument(path.join(this.runDir, 'ledger.jsonl')).open();

    await this.event('trial_initialized', { smoke: this.smoke });
    await this.event('configuration_validated', { configHash: configHash(this.config) });

    const infrastructure = await setupTrialInfrastructure({
      config: this.config,
      trial: this.trial,
      runId: this.runId,

      runDir: this.runDir,
      redisInfras: this.redisInfras,
      event: this.event,

    });

    // simpan di state
    ({
      lazyfs: this.lazyfs,
      redisInfra: this.redisInfra,
      replicaInfra: this.replicaInfra,
      replicaRedis: this.replicaRedis,
      redis: this.redis,
      treatment: this.treatment
    } = infrastructure);

    // Jeda terkontrol antara Redis siap dan proof pertama. Jeda diberikan sebelum
    // proof dibuat sehingga umur proof dan interval ACK-to-fault tidak berubah.
    const preProofDelayMs = this.trial.preProofDelayMs;
    if (preProofDelayMs !== undefined) {
      const delayStartedNs = process.hrtime.bigint();
      await sleepUntil(delayStartedNs + BigInt(preProofDelayMs) * 1_000_000n);
      await this.event('pre_proof_delay_completed', {
        preProofDelayMs,
        actualPreProofDelayMs: Number(process.hrtime.bigint() - delayStartedNs) / 1e6,
      });
    }

    const proof = await createTrialProofAndResourceServer({
      config: this.config,
      trial: this.trial,
      event: this.event,
      identity: infrastructure.identity,

    });

    // simpan di state
    ({
      proof: this.proof,
      proofIatSeconds: this.proofIatSeconds,
      token: this.token,
      resource: this.resource,
      serverRedis: this.serverRedis,
      address: this.address
    } = proof);
    this.outcome.proof = proof.proof;
    this.outcome.proofIatSeconds = proof.proofIatSeconds;
    this.outcome.expectedHtu = proof.expectedHtu;
    this.outcome.holder = proof.holder;
    this.outcome.token = proof.token;
    this.outcome.address = proof.address;
    this.outcome.proofHash = proof.proofHash;
    this.outcome.proofValidityMs = proof.proofValidityMs;
    this.outcome.futureSkewSeconds = proof.futureSkewSeconds;
  }

  // Menerima proof awal: kirim permintaan pertama ke server resource untuk membuktikan dan menerima ACK
  private async acceptInitialProof(): Promise<void> {
    const address = this.address!;
    const token = this.token!;
    const proof = this.proof!;
    const redis = this.redis!;
    const requestId = `${this.trial.trialId}-first`;
    this.executionStage = 'first_proof_request';

    // Kirim permintaan pertama untuk membuktikan dan menerima ACK
    this.outcome.first = await requestProof({ address, token, proof, requestId });
    const first = this.outcome.first;
    this.outcome.firstAckNs = BigInt(first.responseNs!.toString());
    if (first.status !== 200 || !first.redisAck || !first.replayKeyHash) {
      throw new Error(`First proof was not acknowledged (status=${first.status}, redisAck=${first.redisAck})`);
    }
    this.replayKey = first.replayKeyHash;
    this.acceptanceAck = { redisAck: first.redisAck, httpAck: true };

    // Catat event ACK penerimaan pertama
    await this.event('http_acceptance_ack', {
      requestId, redisAck: first.redisAck, httpAck: true, status: first.status,
      proofIdHash: this.outcome.proofHash, replayKeyHash: sha256b64(this.replayKey),
      replayKey: this.replayKey, ackMonotonicNs: first.responseNs,
      ackLatencyNs: first.responseLatencyNs,
      dpopVerificationLatencyNs: first.verificationLatencyNs,
      redisWriteLatencyNs: first.redisWriteLatencyNs,
    });

    // Periksa state replay sebelum fault
    this.executionStage = 'pre_fault_state_inspection';
    this.outcome.beforeFaultValue = await redis.get(this.replayKey);
    const beforeFaultValue = this.outcome.beforeFaultValue;
    const replayExpiry = await redis.pttlAndTime(this.replayKey);
    const pttlMs = replayExpiry.ttlMs;
    this.preFaultStatePresent = beforeFaultValue === '1';

    // Catat event inspeksi state sebelum fault
    await this.event('pre_fault_state_inspection', {
      keyPresent: beforeFaultValue === '1', pttlMs,
      replayKey: this.replayKey, redisTimeSampledAtMs: replayExpiry.sampledAtMs,
      replayKeyExpiresAtUnixMs: replayExpiry.expiresAtMs,
    });

    // Jika state replay tidak ada atau TTL tidak valid sebelum fault, lempar error
    if (beforeFaultValue !== '1' || pttlMs < 1) {
      throw new Error('Replay state absent or TTL invalid before fault');
    }
  }

  // Eksekusi fault: tunggu hingga waktu fault, jalankan prosedur fault, dan catat event terkait
  private async executeFault(): Promise<void> {
    const firstAckNs = this.outcome.firstAckNs!;

    // Tunggu hingga waktu fault yang ditentukan (ackToFaultMs) sebelum mengeksekusi fault
    await sleepUntil(firstAckNs + BigInt(Math.round(this.trial.ackToFaultMs * 1_000_000)));

    // Siapkan konteks untuk prosedur fault, termasuk semua state yang relevan dan infrastruktur
    const context: TrialFaultContext = {
      config: this.config, trial: this.trial, runId: this.runId, runDir: this.runDir,
      trialDir: this.trialDir, event: this.event, firstAckNs,
      resource: this.resource!,
      redisInfra: this.redisInfra!,
      redisInfras: this.redisInfras,
      redis: this.redis!,
      serverRedis: this.serverRedis!,
      replicaRedis: this.replicaRedis, replicaInfra: this.replicaInfra,
      lazyfs: this.lazyfs, treatment: this.treatment!,
      replicationOffset, waitRedis, waitRedisRole,
      failoverCommandTimeoutMs: FAILOVER_REDIS_COMMAND_TIMEOUT_MS,
      executionStage: this.executionStage, gateClosedNs: this.outcome.gateClosedNs,
      restartRequestedNs: this.outcome.restartRequestedNs, failoverEvidence: this.outcome.failoverEvidence,
      lazyfsFaultPostconditions: this.outcome.lazyfsFaultPostconditions,
    };

    // Pastikan prosedur fault tersedia dan sesuai dengan model kegagalan trial
    if (!this.failureProcedure) {
      throw new Error(`No treatment procedure supplied for ${this.trial.failureModel}`)
    };
    if (this.failureProcedure.failureModel !== this.trial.failureModel) {
      throw new Error(`Treatment procedure ${this.failureProcedure.failureModel} does not match trial failure model ${this.trial.failureModel}`);
    }

    // Siapkan fault
    await this.failureProcedure.prepareFault?.(context);
    this.outcome.faultRequestedNs = process.hrtime.bigint();
    context.faultRequestedNs = this.outcome.faultRequestedNs;

    // Catat event bahwa fault telah diminta, termasuk timestamp dan durasi dari ACK pertama hingga fault
    await this.event('fault_requested', {
      faultRequestedMonotonicNs: this.outcome.faultRequestedNs.toString(),
      actualAckToFaultMs: Number(this.outcome.faultRequestedNs - firstAckNs) / 1e6,
    });

    // Jika mitigasi trial adalah recovery_gate, tutup gate pada server resource sebelum mengeksekusi prosedur fault
    if (this.trial.mitigation === 'recovery_gate') {
      this.resource!.setGate(false);
      this.outcome.gateClosedNs = process.hrtime.bigint();
      context.gateClosedNs = this.outcome.gateClosedNs;

      // Catat event bahwa gate telah ditutup, termasuk timestamp dan alasan penutupan gate
      await this.event('recovery_gate_closed', {
        gateClosedMonotonicNs: this.outcome.gateClosedNs.toString(), reason: 'redis_fault_recovery',
      });
    }

    // Eksekusi prosedur fault yang sesuai dengan model kegagalan trial, dan perbarui state trial dengan hasil prosedur
    await this.failureProcedure.execute(context);
    this.outcome.faultCompletedNs = context.faultCompletedNs;
    this.executionStage = context.executionStage;
    this.outcome.restartRequestedNs = context.restartRequestedNs;
    this.outcome.failoverEvidence = context.failoverEvidence;
    this.outcome.lazyfsFaultPostconditions = context.lazyfsFaultPostconditions;
    this.redisInfra = context.redisInfra as DockerInstrument;
    this.lazyfs = context.lazyfs;

    // Jika model kegagalan trial adalah F1 (Redis process crash), restart Redis dan catat event terkait
    if (this.trial.failureModel === 'F1') {

      // Catat timestamp saat restart Redis diminta, dan catat event terkait
      this.outcome.restartRequestedNs = process.hrtime.bigint();
      await this.event('redis_restart_requested', {
        restartMonotonicNs: this.outcome.restartRequestedNs.toString(),
      });

      // Restart Redis menggunakan infrastruktur Redis yang ada, dan perbarui state trial dengan port baru
      const restarted = await this.redisInfra!.restart();

      // Perbarui port Redis di state trial dengan port baru dari container Redis yang direstart
      await this.redis!.reconnect(restarted.port);
      await this.serverRedis!.reconnect(restarted.port);

      // Catat event bahwa Redis telah direstart, termasuk ID container dan port baru
      await this.event('redis_restarted', {
        containerId: restarted.containerId, loopbackPort: restarted.port,
      });
    }
  }

  // Pemulihan dan inspeksi: tunggu hingga Redis siap, periksa state replay setelah restart Redis, dan jika mitigasi adalah recovery_gate, jalankan prosedur recovery gate
  private async recoverAndInspect(): Promise<void> {

    // Tunggu hingga Redis siap setelah restart, dan catat timestamp saat pemulihan siap
    const recovered = await waitRedis(
      this.redis, this.config.redis.version, this.trial.durability,
      this.treatment!,
    );
    this.outcome.recoveryReadyNs = process.hrtime.bigint();
    this.outcome.proofAgeAtRecoveryMs = Date.now() - this.proofIatSeconds * 1000;
    await this.event('recovery_ready', {
      recoveryReadyMonotonicNs: this.outcome.recoveryReadyNs.toString(),
      recoveryDurationMs: Number(this.outcome.recoveryReadyNs! - this.outcome.restartRequestedNs!) / 1e6,
      serviceDowntimeMs: Number(this.outcome.recoveryReadyNs! - this.outcome.faultRequestedNs!) / 1e6,
      proofAgeAtRecoveryMs: this.outcome.proofAgeAtRecoveryMs,
      redisVersion: recovered.version, redisSettings: recovered.settings,
    });

    // Periksa state replay setelah restart Redis, dan catat event terkait
    this.outcome.stateAfterRedisRestart = await inspectReplayState(this.redis, this.replayKey);
    await this.event('recovered_state_inspection', {
      keyPresent: this.outcome.stateAfterRedisRestart.keyPresent,
      valuePresent: this.outcome.stateAfterRedisRestart.valuePresent,
      pttlMs: this.outcome.stateAfterRedisRestart.pttlMs,
      phase: 'after_redis_restart_before_restoration',
    });

    // Jika mitigasi trial adalah recovery_gate, jalankan prosedur recovery gate untuk memverifikasi pemulihan dan catat hasilnya
    this.outcome.gateProbeResults = [];
    this.outcome.restorationDurationMs = null;
    this.outcome.stateAfterRestoration = this.outcome.stateAfterRedisRestart;
    if (this.trial.mitigation === 'recovery_gate') {
      const recovery = await new RecoveryGateProcedure().execute({
        trial: this.trial,
        address: this.address!,

        token: this.token!,
        proof: this.proof!,

        event: this.event,
        ledgerPath: path.join(this.runDir, 'ledger.jsonl'),

        redis: this.redis,
        resource: this.resource!,
        replayKey: this.replayKey,

        requestProof,
        inspectReplayState,
        validateRestorationEvidence,

      });

      // Perbarui state
      this.outcome.recoveryGateProbe = recovery.recoveryGateProbe;
      this.outcome.gateProbeResults = recovery.gateProbeResults;
      this.outcome.restorationDurationMs = recovery.restorationDurationMs;
      this.outcome.stateAfterRestoration = recovery.stateAfterRestoration;
      this.outcome.gateOpenedNs = recovery.gateOpenedNs;
    }
  }

  // Klasifikasi hasil trial: evaluasi replay dan fresh control, bangun hasil trial, dan catat event klasifikasi
  private async classify(): Promise<void> {

    // Simpan replay state dan lakukan evaluasi
    const replay = new TrialReplay(
      this.outcome,
      this.redis!,
      this.replayKey!,
      this.event,
    );
    await replay.evaluate();
    const classification = replay.classification!;
    this.result = this.outcome.trialSuccess();

    // Catat event klasifikasi trial, termasuk oracle, status trial, dan alasan klasifikasi
    await this.event('trial_classified', {
      oracle: classification.oracle, trialStatus: this.result.status,
      classificationReason: classification.reason,
    });
  }

  private async cleanup(): Promise<void> {
    if (this.ledger) {
      this.result = await new TrialCleanupProcedure().execute({
        resource: this.resource, redisInfras: this.redisInfras,
        redisClients: [this.redis, this.serverRedis, this.replicaRedis].filter(Boolean),
        trialDir: this.trialDir, trial: this.trial, event: this.event,
        lazyfs: this.lazyfs, cleanupStatus: this.cleanupStatus,
        result: this.result!, ledger: this.ledger,
        lazyfsFaultPostconditions: this.outcome.lazyfsFaultPostconditions,
      });
    } else {
      await mkdir(this.trialDir, { recursive: true, mode: 0o700 }).catch(() => { });
      await writeFile(
        path.join(this.trialDir, 'result.json'),
        `${JSON.stringify(this.result, null, 2)}\n`,
        { flag: 'wx', mode: 0o600 },
      ).catch(() => { });
    }
  }

}

export async function runTrial(options: RunTrialOptions) {
  return new TrialRunner(
    options.config,
    options.trial,
    options.runId,
    options.rootDir,
    options.failureProcedure,
    options.smoke,
  ).execute();
}
