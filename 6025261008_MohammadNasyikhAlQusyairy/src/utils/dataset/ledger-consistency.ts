import { canonicalJson } from '@/utils/config.ts';
import type { LedgerEvent } from '@/types/index.ts';

export function oneEvent(events: LedgerEvent[], eventType: string, trialId: string, errors: string[], { required = false }: { required?: boolean } = {}) {
  const matches = events.filter((item) => item.eventType === eventType);
  if (matches.length > 1) errors.push(`${trialId}: duplicate ${eventType} ledger events`);
  if (required && matches.length === 0) errors.push(`${trialId}: missing ${eventType} ledger event`);
  return matches[0];
}

function checkTrialIdentityAndFactors(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  for (const item of events) {
    if (item.experimentId !== undefined && item.experimentId !== result.experimentId) errors.push(`${trialId}: ledger experimentId disagrees with result`);
    if (item.runId !== undefined && item.runId !== result.runId) errors.push(`${trialId}: ledger runId disagrees with result`);
  }
  const initialized = oneEvent(events, 'trial_initialized', trialId, errors, { required: true });
  if (!initialized) return;

  const factors = result.factors ?? {};
  for (const [factor, ledgerField] of [['durability', 'durability'], ['failureModel', 'failureModel'], ['mitigation', 'mitigation'], ['ackToFaultMs', 'targetDeltaMs']]) {
    if (factors[factor] !== initialized[ledgerField]) errors.push(`${trialId}: result factor ${factor} disagrees with trial_initialized ledger`);
  }
}

function checkAcceptanceEvidence(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  const ack = oneEvent(events, 'http_acceptance_ack', trialId, errors);
  const ledgerOnlyO4Evidence = result.oracle === 'O4'
    && ['INFRA_FAILURE', 'CLEANUP_FAILURE'].includes(result.status);
  if (ack) {
    for (const field of ['redisAck', 'httpAck']) {
      if (result[field] === undefined && !ledgerOnlyO4Evidence) errors.push(`${trialId}: result is missing ${field} recorded in http_acceptance_ack ledger`);
      else if (result[field] !== undefined && result[field] !== ack[field]) errors.push(`${trialId}: result ${field} disagrees with http_acceptance_ack ledger`);
    }
    if (result.proofIdHash !== ack.proofIdHash) errors.push(`${trialId}: proofIdHash disagrees with http_acceptance_ack ledger`);
    if (ack.httpAck === true && ack.status !== 200) errors.push(`${trialId}: acceptance ACK ledger has non-success HTTP status`);
  }
}

function checkStateSnapshots(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  const ledgerOnlyO4Evidence = result.oracle === 'O4'
    && ['INFRA_FAILURE', 'CLEANUP_FAILURE'].includes(result.status);
  const preFault = oneEvent(events, 'pre_fault_state_inspection', trialId, errors);
  if (preFault && result.preFaultStatePresent === undefined && !ledgerOnlyO4Evidence) errors.push(`${trialId}: result is missing preFaultStatePresent recorded in ledger`);
  else if (preFault && result.preFaultStatePresent !== undefined && result.preFaultStatePresent !== preFault.keyPresent) errors.push(`${trialId}: preFaultStatePresent disagrees with ledger`);

  const afterRestart = oneEvent(events, 'recovered_state_inspection', trialId, errors);
  if (afterRestart) {
    if (result.stateAfterRedisRestartPresent !== undefined && result.stateAfterRedisRestartPresent !== afterRestart.keyPresent) {
      errors.push(`${trialId}: stateAfterRedisRestartPresent disagrees with ledger`);
    }
    if (result.stateAfterRedisRestartPttlMs !== undefined && result.stateAfterRedisRestartPttlMs !== afterRestart.pttlMs) {
      errors.push(`${trialId}: stateAfterRedisRestartPttlMs disagrees with ledger`);
    }
  }

  const snapshotPhase = result.replayStateSnapshotPhase;
  const snapshotEventType = snapshotPhase === 'after_ledger_restoration'
    ? 'recovery_state_inspection_after_restore'
    : 'recovered_state_inspection';
  const recovered = oneEvent(events, snapshotEventType, trialId, errors, { required: snapshotPhase === 'after_ledger_restoration' });
  const replayEvent = oneEvent(events, 'replay_response', trialId, errors);
  if (recovered && result.replayStateSnapshotPhase === 'after_ledger_restoration'
      && result.stateAfterRestorationPresent !== undefined
      && result.stateAfterRestorationPresent !== recovered.keyPresent) {
    errors.push(`${trialId}: stateAfterRestorationPresent disagrees with ledger`);
  }
  if (replayEvent && result.recoveredStatePresent !== replayEvent.replayStateBeforeReplay) {
    errors.push(`${trialId}: recoveredStatePresent disagrees with replay_response ledger`);
  }
  if (replayEvent && result.replayStatePttlMs !== replayEvent.pttlBeforeReplayMs) {
    errors.push(`${trialId}: replayStatePttlMs disagrees with replay_response ledger`);
  }

  if (snapshotPhase === 'after_ledger_restoration') {
    if (result.stateAfterRestorationPttlMs !== undefined && recovered && result.stateAfterRestorationPttlMs !== recovered.pttlMs) {
      errors.push(`${trialId}: stateAfterRestorationPttlMs disagrees with ledger`);
    }
  }
}

function checkFaultAndRecoveryTiming(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  const fault = oneEvent(events, 'fault_requested', trialId, errors);
  if (fault && result.actualAckToFaultMs !== undefined && result.actualAckToFaultMs !== fault.actualAckToFaultMs) {
    errors.push(`${trialId}: actualAckToFaultMs disagrees with fault_requested ledger`);
  }
  const faultDone = oneEvent(events, 'fault_completed', trialId, errors);
  if (fault && faultDone && result.faultCompletionMs !== undefined) {
    const start = fault.faultRequestedMonotonicNs;
    const end = faultDone.faultCompletedMonotonicNs;
    if (/^\d+$/.test(String(start)) && /^\d+$/.test(String(end))) {
      const expected = Number(BigInt(end) - BigInt(start)) / 1e6;
      if (!Number.isFinite(result.faultCompletionMs) || Math.abs(result.faultCompletionMs - expected) > 1e-6) errors.push(`${trialId}: faultCompletionMs disagrees with ledger timestamps`);
    } else errors.push(`${trialId}: invalid fault monotonic timestamps in ledger`);
  }
  const ready = oneEvent(events, 'recovery_ready', trialId, errors);
  if (ready && result.recoveryDurationMs !== undefined && result.recoveryDurationMs !== ready.recoveryDurationMs) {
    errors.push(`${trialId}: recoveryDurationMs disagrees with recovery_ready ledger`);
  }
  if (ready && result.serviceDowntimeMs !== undefined && result.serviceDowntimeMs !== ready.serviceDowntimeMs) {
    errors.push(`${trialId}: serviceDowntimeMs disagrees with recovery_ready ledger`);
  }
}

function checkFailoverEvidence(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  if (result.factors?.failureModel === 'F4') {
    const successfulOrAdjudicable = result.oracle !== 'O4';
    const offsets = oneEvent(events, 'failover_replication_snapshot', trialId, errors, { required: successfulOrAdjudicable });
    const promoted = oneEvent(events, 'redis_failover_promoted', trialId, errors, { required: successfulOrAdjudicable });
    if (offsets && result.failoverEvidence) {
      if (canonicalJson(result.failoverEvidence.primaryAtFault) !== canonicalJson(offsets.primary)) errors.push(`${trialId}: primary failover offsets disagree with ledger`);
      if (canonicalJson(result.failoverEvidence.replicaAtFault) !== canonicalJson(offsets.replica)) errors.push(`${trialId}: replica failover offsets disagree with ledger`);
      const primaryOffset = Number(offsets.primary?.masterReplOffset);
      const replicaOffset = Number(offsets.replica?.slaveReplOffset);
      const expectedLag = Number.isFinite(primaryOffset) && Number.isFinite(replicaOffset) ? Math.max(0, primaryOffset - replicaOffset) : null;
      if (result.replicationLagBytes !== expectedLag) errors.push(`${trialId}: replicationLagBytes disagrees with recorded replication offsets`);
    } else if (offsets && !result.failoverEvidence && successfulOrAdjudicable) errors.push(`${trialId}: F4 result is missing failoverEvidence`);
    if (promoted && result.failoverEvidence && canonicalJson(result.failoverEvidence.promoted) !== canonicalJson(promoted.replication)) errors.push(`${trialId}: promoted replica evidence disagrees with ledger`);
    if (result.failoverEvidence && result.failoverEvidence.promotionReply !== 'OK') errors.push(`${trialId}: F4 promotion did not return OK`);
  }
}

function checkAcknowledgedStateLoss(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  if (result.acknowledgedReplayStateLost !== undefined) {
    const pre = oneEvent(events, 'pre_fault_state_inspection', trialId, errors);
    const after = oneEvent(events, 'recovered_state_inspection', trialId, errors);
    if (pre && after) {
      const expectedLost = pre.keyPresent === true && after.keyPresent === false;
      if (result.acknowledgedReplayStateLost !== expectedLost) errors.push(`${trialId}: acknowledgedReplayStateLost disagrees with state snapshots`);
    }
  }
}

function checkReplayAndClassification(result: any, events: any, errors: any) {
  const trialId = result.trialId;
  const replay = oneEvent(events, 'replay_response', trialId, errors);
  if (replay) {
    for (const [field, ledgerField] of [['oracle', 'oracle'], ['replayStatus', 'responseStatus'], ['replayReason', 'responseReason'], ['proofIdHash', 'proofIdHash']]) {
      if (result[field] !== replay[ledgerField]) errors.push(`${trialId}: result ${field} disagrees with replay_response ledger`);
    }
  }
  const classified = oneEvent(events, 'trial_classified', trialId, errors);
  const cleanup = oneEvent(events, 'cleanup_completed', trialId, errors, { required: true });
  if (cleanup && result.cleanupStatus !== cleanup.cleanupStatus) errors.push(`${trialId}: cleanupStatus disagrees with cleanup_completed ledger`);
  const cleanupOverride = result.status === 'CLEANUP_FAILURE' && cleanup?.cleanupStatus === 'CLEANUP_FAILURE';
  if (classified && (result.oracle !== classified.oracle || (result.status !== classified.trialStatus && !cleanupOverride))) errors.push(`${trialId}: result classification disagrees with trial_classified ledger`);

  const hasAcceptedOutcome = ['O1', 'O2', 'O3', 'O5'].includes(result.oracle);
  if (hasAcceptedOutcome) {
    for (const eventType of ['http_acceptance_ack', 'fault_requested', 'fault_completed', 'recovery_ready', 'recovered_state_inspection', 'replay_response', 'trial_classified']) {
      oneEvent(events, eventType, trialId, errors, { required: true });
    }
  }
  if (result.oracle === 'O4' && result.status !== 'INFRA_FAILURE' && result.status !== 'CLEANUP_FAILURE') errors.push(`${trialId}: O4 must remain classified as an infrastructure or cleanup failure`);
  const expectedStatus = ({ O1: 'COMPLETED', O2: 'SECURITY_VIOLATION', O3: 'INVALID_TRIAL', O4: 'INFRA_FAILURE', O5: 'QUARANTINED' } as Record<string, string>)[result.oracle];
  if (expectedStatus && result.status !== expectedStatus && result.status !== 'CLEANUP_FAILURE') errors.push(`${trialId}: ${result.oracle} outcome has inconsistent status ${result.status}`);
}

export function checkLedgerConsistency(result: any, events: any, errors: any) {
  checkTrialIdentityAndFactors(result, events, errors);
  checkAcceptanceEvidence(result, events, errors);
  checkStateSnapshots(result, events, errors);
  checkFaultAndRecoveryTiming(result, events, errors);
  checkFailoverEvidence(result, events, errors);
  checkAcknowledgedStateLoss(result, events, errors);
  checkReplayAndClassification(result, events, errors);
}
