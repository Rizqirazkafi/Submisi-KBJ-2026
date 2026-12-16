import type { RedisReadClient, ReplayStateSnapshot, RestorationEvidence, RecoveryRestoration } from '@/types/index.ts';

export async function inspectReplayState(redis: RedisReadClient, replayKey: string): Promise<ReplayStateSnapshot> {
  const value = await redis.get?.(replayKey) ?? null;
  const pttlMs = await redis.pttl?.(replayKey) ?? -2;
  const stringValue = typeof value === 'string' ? value : null;
  const numericPttl = typeof pttlMs === 'number' ? pttlMs : Number(pttlMs);
  return {
    keyPresent: stringValue === '1' && Number.isFinite(numericPttl) && numericPttl > 0,
    valuePresent: stringValue !== null,
    value: stringValue,
    pttlMs: numericPttl,
  };
}

export function validateRestorationEvidence(restoration: RecoveryRestoration, snapshot: ReplayStateSnapshot): RestorationEvidence {
  if (restoration?.restoredCount === 1 &&
      (snapshot?.keyPresent !== true || snapshot?.value !== '1' || !Number.isFinite(snapshot?.pttlMs) || snapshot.pttlMs <= 0)) {
    return { valid: false, reason: 'restored_count_without_present_key_and_positive_ttl' };
  }
  if (restoration?.restoredCount > 1) {
    return { valid: false, reason: 'unexpected_restored_count_for_single_trial_key' };
  }
  return { valid: true, reason: null };
}

