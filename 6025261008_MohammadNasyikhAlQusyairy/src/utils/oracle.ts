import type { HttpResponse, ReplayClassification } from '@/types/index.ts';

export function classifyReplayOutcome({ response, recoveredStatePresent, proofAgeAtReplayMs = null, proofValidityMs = 60_000 }: {
  response: HttpResponse;
  recoveredStatePresent: boolean;
  proofAgeAtReplayMs?: number | null;
  proofValidityMs?: number;
}): ReplayClassification {
  const status = Number(response?.status);
  const reason = response?.body?.reason ?? null;
  const replayState = Boolean(recoveredStatePresent);

  if (status === 200 && reason === 'proof_accepted') {
    if (!replayState && Number.isFinite(proofAgeAtReplayMs) && proofAgeAtReplayMs >= 0 && proofAgeAtReplayMs < proofValidityMs) {
      return { oracle: 'O2', status: 'SECURITY_VIOLATION', reason: 'still_valid_exact_proof_accepted_after_state_loss' };
    }
    return { oracle: 'O5', status: 'QUARANTINED', reason: replayState ? 'proof_accepted_while_replay_state_present' : 'proof_accepted_outside_validity_window_or_age_unknown' };
  }

  if (status === 401 && reason === 'replay_detected') {
    if (replayState) return { oracle: 'O1', status: 'COMPLETED', reason: 'exact_replay_rejected_with_state_present' };
    return { oracle: 'O5', status: 'QUARANTINED', reason: 'replay_rejected_but_state_reported_absent' };
  }

  if (status === 401 && ['proof_expired', 'access_token_expired'].includes(reason)) {
    return { oracle: 'O3', status: 'INVALID_TRIAL', reason: `proof_rejected_for_non_replay_reason:${reason}` };
  }

  if (status === 503 && ['redis_unavailable', 'recovery_not_ready', 'temporarily_unavailable'].includes(reason)) {
    return { oracle: 'O4', status: 'INFRA_FAILURE', reason: `service_unavailable:${reason}` };
  }

  return { oracle: 'O5', status: 'QUARANTINED', reason: `unexpected_or_ambiguous_response:${status}:${reason ?? 'no_reason'}` };
}
