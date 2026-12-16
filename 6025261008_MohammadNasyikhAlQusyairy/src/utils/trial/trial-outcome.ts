import { wallNow } from '@/utils/trial/trial-clock.ts';
import type {
  ExperimentConfig, ExperimentTrial, HttpResponse, ProbeResult,
  JsonWebKeyRecord, ReplayClassification, ReplayStateSnapshot, RedisReply, ResumeResult, TrialFaultContext,
} from '@/types/index.ts';
import { safeErrorCode, safeErrorDetail } from '@/utils/trial/trial-errors.ts';

const jsonLatency = (value: number | bigint | string | undefined): number | string | null =>
  value === undefined ? null : typeof value === 'bigint' ? value.toString() : value;

export class TrialOutcome {
  proof: string | null = null;
  proofIatSeconds: number | null = null;
  expectedHtu: string | null = null;
  holder: { privateJwk: JsonWebKeyRecord; publicJwk: JsonWebKeyRecord } | null = null;
  token: string | null = null;
  address: { port: number } | null = null;
  proofHash: string | null = null;
  first: HttpResponse | null = null;
  firstAckNs: bigint | null = null;
  beforeFaultValue: RedisReply | null = null;
  replayStateSnapshot: ReplayStateSnapshot | null = null;
  replay: HttpResponse | null = null;
  stateAfterRedisRestart: ReplayStateSnapshot | null = null;
  stateAfterRestoration: ReplayStateSnapshot | null = null;
  recoveryGateProbe: HttpResponse | null = null;
  gateProbeResults: ProbeResult[] = [];
  restorationDurationMs: number | null = null;
  freshControl: HttpResponse | null = null;
  freshControlPassed: boolean | null = null;
  faultRequestedNs: bigint | null = null;
  proofValidityMs: number | null = null;
  futureSkewSeconds: number | null = null;
  proofAgeAtRecoveryMs: number | null = null;
  proofAgeAtReplayMs: number | null = null;
  faultCompletedNs: bigint | null = null;
  recoveryReadyNs: bigint | null = null;
  restartRequestedNs: bigint | null = null;
  failoverEvidence: any = null;
  lazyfsFaultPostconditions: TrialFaultContext['lazyfsFaultPostconditions'] = null;
  gateClosedNs: bigint | null = null;
  gateOpenedNs: bigint | null = null;
  classification: ReplayClassification | null = null;
  acceptanceAck: { redisAck: boolean | undefined; httpAck: boolean } | null = null;
  preFaultStatePresent: boolean | null = null;
  executionStage = 'trial_initialization';

  constructor(
    public readonly config: ExperimentConfig,
    public readonly trial: ExperimentTrial,
    public readonly runId: string,
    public readonly smoke: boolean,
    public readonly startedAt: string,
  ) {}

  infrastructureFailure(error: unknown): ResumeResult {
    return {
      schemaVersion: 1,
      experimentId: this.config.experimentId,
      runId: this.runId,
      trialId: this.trial.trialId,
      status: 'INFRA_FAILURE',
      oracle: 'O4',
      factors: this.trial,
      proofIdHash: this.proofHash,
      ...(this.acceptanceAck ?? {}),
      ...(this.preFaultStatePresent === null ? {} : { preFaultStatePresent: this.preFaultStatePresent }),
      errorStage: this.executionStage,
      errorCode: safeErrorCode(error),
      errorDetail: safeErrorDetail(error),
      startedAt: this.startedAt,
      finishedAt: wallNow(),
      smoke: this.smoke,
    };
  }

  trialSuccess(): ResumeResult {
    const c = this;
    const timingToleranceMs = c.config.timingToleranceMs ?? null;
    const classification = c.classification!;
  return {
    schemaVersion: 1,
    experimentId: c.config.experimentId,
    runId: c.runId,
    trialId: c.trial.trialId,
    status: classification.status,
    oracle: classification.oracle,
    classificationReason: classification.reason,
    timingToleranceMs,
    timingDeviation: timingToleranceMs != null ? Math.abs(Number(c.faultRequestedNs - c.firstAckNs) / 1e6 - c.trial.ackToFaultMs) > timingToleranceMs : null,
    factors: c.trial,
    proofIdHash: c.proofHash,
    redisAck: true,
    httpAck: true,
    preFaultStatePresent: c.beforeFaultValue === '1',
    // This legacy field is the replay-time snapshot; the two phase-specific fields below disambiguate it.
    recoveredStatePresent: c.replayStateSnapshot.keyPresent,
    stateAfterRedisRestartPresent: c.stateAfterRedisRestart.keyPresent,
    stateAfterRestorationPresent: c.stateAfterRestoration.keyPresent,
    stateAfterRedisRestartPttlMs: c.stateAfterRedisRestart.pttlMs,
    stateAfterRestorationPttlMs: c.stateAfterRestoration.pttlMs,
    replayStateSnapshotPhase: c.trial.mitigation === 'recovery_gate' ? 'after_ledger_restoration' : 'after_redis_restart_no_restoration',
    replayStatus: c.replay.status,
    replayReason: c.replay.body.reason,
    replayStatePttlMs: c.replayStateSnapshot.pttlMs,
    recoveryGateProbe: c.recoveryGateProbe ? {
      status: c.recoveryGateProbe.status,
      reason: c.recoveryGateProbe.body.reason,
      latencyNs: jsonLatency(c.recoveryGateProbe.latencyNs),
      passed: c.recoveryGateProbe.status === 503 && c.recoveryGateProbe.body.reason === 'recovery_not_ready',
    } : null,
    gateProbeCount: c.gateProbeResults.length,
    gateProbe503Count: c.gateProbeResults.filter((item: ProbeResult) => item.status === 503 && item.reason === 'recovery_not_ready').length,
    gateProbeLatenciesNs: c.gateProbeResults.map((item: ProbeResult) =>
      typeof item.latencyNs === 'bigint' ? item.latencyNs.toString() : item.latencyNs),
    restorationDurationMs: c.restorationDurationMs,
    freshControlLatencyNs: jsonLatency(c.freshControl.latencyNs),
    freshLegitimateControl: { status: c.freshControl.status, reason: c.freshControl.body.reason, redisAck: c.freshControl.redisAck, passed: c.freshControlPassed },
    actualAckToFaultMs: Number(c.faultRequestedNs - c.firstAckNs) / 1e6,
    proofValidityMs: c.proofValidityMs,
    futureSkewSeconds: c.futureSkewSeconds,
    replayDelayMs: Number(c.trial.replayDelayMs ?? 0),
    proofAgeAtRecoveryMs: c.proofAgeAtRecoveryMs,
    proofAgeAtReplayMs: c.proofAgeAtReplayMs,
    firstRequestLatencyNs: jsonLatency(c.first.latencyNs),
    firstResponseLatencyNs: jsonLatency(c.first.responseLatencyNs),
    firstVerificationLatencyNs: jsonLatency(c.first.verificationLatencyNs),
    firstRedisWriteLatencyNs: jsonLatency(c.first.redisWriteLatencyNs),
    replayRequestLatencyNs: jsonLatency(c.replay.latencyNs),
    replayResponseLatencyNs: jsonLatency(c.replay.responseLatencyNs),
    replayVerificationLatencyNs: jsonLatency(c.replay.verificationLatencyNs),
    faultCompletionMs: Number(c.faultCompletedNs - c.faultRequestedNs) / 1e6,
    recoveryDurationMs: Number(c.recoveryReadyNs - c.restartRequestedNs) / 1e6,
    serviceDowntimeMs: Number(c.recoveryReadyNs - c.faultRequestedNs) / 1e6,
    acknowledgedReplayStateLost: c.beforeFaultValue === '1' && !c.stateAfterRedisRestart.keyPresent,
    replicationLagBytes: c.failoverEvidence && Number.isFinite(c.failoverEvidence.primaryAtFault.masterReplOffset) && Number.isFinite(c.failoverEvidence.replicaAtFault.slaveReplOffset) ? Math.max(0, c.failoverEvidence.primaryAtFault.masterReplOffset - c.failoverEvidence.replicaAtFault.slaveReplOffset) : null,
    lazyfsFaultPostconditions: c.lazyfsFaultPostconditions,
    failoverEvidence: c.failoverEvidence,
    recoveryGateDurationMs: c.gateClosedNs && c.gateOpenedNs ? Number(c.gateOpenedNs - c.gateClosedNs) / 1e6 : null,
    startedAt: c.startedAt,
    finishedAt: wallNow(),
    dataIntegrity: 'REPLAY_STATE_OBSERVED; FULL_MEDIA_INTEGRITY_NOT_ASSESSED',
    smoke: c.smoke,
  };
  }
}
