import { randomBytes, createHash } from 'node:crypto';
import { createDpopProof } from '@/utils/dpop.ts';
import { classifyReplayOutcome } from '@/utils/oracle.ts';
import { requestProof } from '@/utils/trial/trial-http.ts';
import { inspectReplayState } from '@/utils/trial/trial-replay-state.ts';
import type {
  EventAppender, HttpResponse, RedisClient, ReplayClassification,
  ReplayStateSnapshot,
} from '@/types/index.ts';
import type { TrialOutcome } from '@/utils/trial/trial-outcome.ts';

export class TrialReplay {
  replayDelayMs = 0;
  replayStateSnapshot: ReplayStateSnapshot | null = null;
  replay: HttpResponse | null = null;
  classification: ReplayClassification | null = null;
  freshControl: HttpResponse | null = null;
  freshControlPassed = false;
  proofAgeAtReplayMs = 0;

  constructor(
    private readonly outcome: TrialOutcome,
    private readonly redis: RedisClient,
    private readonly replayKey: string,
    private readonly event: EventAppender,
  ) { }

  async evaluate(): Promise<void> {
    const trial = this.outcome.trial;
    const trialId = trial.trialId;
    this.replayDelayMs = Number(trial.replayDelayMs ?? 0);
    if (!Number.isFinite(this.replayDelayMs) || this.replayDelayMs < 0) {
      throw new Error(`Invalid replayDelayMs: ${trial.replayDelayMs}`);
    }
    if (this.replayDelayMs > 0) {
      await this.event('temporal_replay_delay_started', { replayDelayMs: this.replayDelayMs });
      await new Promise<void>((resolve) => setTimeout(resolve, this.replayDelayMs));
      await this.event('temporal_replay_delay_completed', { replayDelayMs: this.replayDelayMs });
    }

    this.replayStateSnapshot = await inspectReplayState(this.redis, this.replayKey);
    const replayRequestId = `${trialId}-replay`;
    this.replay = await requestProof({
      address: this.outcome.address!,
      token: this.outcome.token!,
      proof: this.outcome.proof!,
      requestId: replayRequestId,
    });
    const replaySentNs = BigInt(this.replay.requestStartedNs ?? this.replay.responseNs);
    this.proofAgeAtReplayMs = Date.now() - this.outcome.proofIatSeconds! * 1000;
    this.classification = classifyReplayOutcome({
      response: this.replay,
      recoveredStatePresent: this.replayStateSnapshot.keyPresent,
      proofAgeAtReplayMs: this.proofAgeAtReplayMs,
      proofValidityMs: this.outcome.proofValidityMs!,
    });
    await this.event('replay_response', {
      requestId: replayRequestId,
      proofIdHash: this.outcome.proofHash,
      responseStatus: this.replay.status,
      responseReason: this.replay.body.reason,
      oracle: this.classification.oracle,
      classificationReason: this.classification.reason,
      replayMonotonicNs: replaySentNs.toString(),
      replayResponseMonotonicNs: this.replay.responseReceivedNs ?? this.replay.responseNs,
      replayRequestStartedMonotonicNs: this.replay.requestStartedNs ?? null,
      redisAck: this.replay.redisAck,
      proofAgeAtReplayMs: this.proofAgeAtReplayMs,
      replayStateBeforeReplay: this.replayStateSnapshot.keyPresent,
      pttlBeforeReplayMs: this.replayStateSnapshot.pttlMs,
      replayStateSnapshotPhase: trial.mitigation === 'recovery_gate'
        ? 'after_ledger_restoration'
        : 'after_redis_restart_no_restoration',
    });

    const freshControlJti = randomBytes(16).toString('base64url');
    const freshControlProof = await createDpopProof({
      proofPrivateJwk: this.outcome.holder!.privateJwk,
      proofPublicJwk: this.outcome.holder!.publicJwk,
      accessToken: this.outcome.token!,
      method: 'POST',
      htu: this.outcome.expectedHtu!,
      jti: freshControlJti,
      nowSeconds: Math.floor(Date.now() / 1000),
    });
    const freshControlHash = createHash('sha256').update(freshControlProof, 'ascii').digest('hex');
    const freshControlRequestId = `${trialId}-fresh-control`;
    this.freshControl = await requestProof({
      address: this.outcome.address!,
      token: this.outcome.token!,
      proof: freshControlProof,
      requestId: freshControlRequestId,
    });
    this.freshControlPassed =
      this.freshControl.status === 200
      && !!this.freshControl.redisAck
      && this.freshControl.body.reason === 'proof_accepted';
    await this.event('fresh_legitimate_control_response', {
      requestId: freshControlRequestId,
      proofIdHash: freshControlHash,
      responseStatus: this.freshControl.status,
      responseReason: this.freshControl.body.reason,
      redisAck: this.freshControl.redisAck,
      passed: this.freshControlPassed,
    });

    this.outcome.replayStateSnapshot = this.replayStateSnapshot;
    this.outcome.replay = this.replay;
    this.outcome.classification = this.classification;
    this.outcome.freshControl = this.freshControl;
    this.outcome.freshControlPassed = this.freshControlPassed;
    this.outcome.proofAgeAtReplayMs = this.proofAgeAtReplayMs;
  }
}
