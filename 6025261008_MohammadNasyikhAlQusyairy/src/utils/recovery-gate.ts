import { readFile } from 'node:fs/promises';
import { verifyLedgerText } from '@/utils/ledger.ts';

export function remainingReplayTtlMs(expiresAtUnixMs: any, nowUnixMs: any) {
  let expires;
  let now;
  try {
    expires = BigInt(expiresAtUnixMs);
    now = BigInt(nowUnixMs);
  } catch {
    throw new Error('invalid_replay_expiration_deadline');
  }
  const remainingMs = expires - now;
  if (remainingMs <= 0n) return 0;
  return remainingMs > BigInt(Number.MAX_SAFE_INTEGER) ? Number.MAX_SAFE_INTEGER : Number(remainingMs);
}

export async function restoreFromLedger({
  ledgerPath,
  redis,
  gate,
  currentTrialId,
  currentReplayKey,
  event,
  nowMs = () => redis.timeMs(),
}: any) {
  const startedMs = await nowMs();
  gate.setGate(false);
  const integrity = verifyLedgerText(await readFile(ledgerPath, 'utf8'));
  if (!integrity.valid) throw new Error('ledger_integrity_failure');

  const acknowledgements = integrity.events.filter((item) => item.eventType === 'http_acceptance_ack'
    && item.trialId === currentTrialId
    && item.httpAck === true
    && item.redisAck === true
    && typeof item.replayKey === 'string');
  const expirations = new Map();
  for (const item of integrity.events) {
    if (item.eventType !== 'pre_fault_state_inspection' || item.trialId !== currentTrialId || typeof item.replayKey !== 'string') continue;
    if (!item.keyPresent || !Number.isInteger(item.pttlMs) || item.pttlMs < 0 || !/^\d+$/.test(String(item.replayKeyExpiresAtUnixMs ?? ''))) {
      throw new Error('replay_expiration_metadata_missing_or_invalid');
    }
    const value = String(item.replayKeyExpiresAtUnixMs);
    const previous = expirations.get(item.replayKey);
    if (previous && previous !== value) throw new Error('conflicting_replay_expiration_deadlines');
    expirations.set(item.replayKey, value);
  }

  const keys = new Set();
  for (const record of acknowledgements) {
    if (!expirations.has(record.replayKey)) throw new Error('acknowledged_replay_key_expiration_missing');
    keys.add(record.replayKey);
  }
  if (!keys.has(currentReplayKey)) throw new Error('current_acknowledged_replay_key_missing');

  let restoredCount = 0;
  let expiredCount = 0;
  for (const key of keys) {
    const expiryNs = expirations.get(key);
    const remainingMs = remainingReplayTtlMs(expiryNs, await nowMs());
    if (remainingMs <= 0) {
      if (await redis.get(key) !== null) await redis.del(key);
      expiredCount += 1;
      continue;
    }

    const existing = await redis.get(key);
    if (existing !== null && existing !== '1') throw new Error('unexpected_replay_state_value');
    if (existing === null) {
      const inserted = await redis.setNxPxAt(key, '1', expiryNs);
      if (inserted !== 'OK') {
        if (await redis.get(key) !== '1') throw new Error('replay_state_restore_failed');
      }
    }

    if (await redis.pexpireAt(key, expiryNs) !== 1) {
      if (await redis.get(key) === null) { expiredCount += 1; continue; }
      throw new Error('replay_state_expiration_clamp_failed');
    }
    const state = await redis.get(key);
    const actualExpiryMs = await redis.pexpireTime(key);
    if (state === null && actualExpiryMs === -2) { expiredCount += 1; continue; }
    if (state !== '1' || actualExpiryMs !== Number(expiryNs)) {
      throw new Error('replay_state_restore_verification_failed');
    }
    restoredCount += 1;
  }

  const restorationDurationMs = Number(await nowMs()) - Number(startedMs);
  await event('recovery_gate_opened', {
    restoredReplayKeyCount: restoredCount,
    expiredReplayKeyCount: expiredCount,
    ledgerTerminalHash: integrity.terminalHash,
    restorationDurationMs,
  });
  gate.setGate(true);
  return { restoredCount, expiredCount, ledgerTerminalHash: integrity.terminalHash };
}
