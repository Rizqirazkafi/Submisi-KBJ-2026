import { FAILOVER_REDIS_COMMAND_TIMEOUT_MS } from '@/constants/trial.ts';
import type { RedisReadClient, RedisTreatment, DurabilityId } from '@/types/index.ts';
import { parseRedisInfo } from '@/utils/trial/redis-info.ts';

export { FAILOVER_REDIS_COMMAND_TIMEOUT_MS };

export function validateRedisTreatmentConfig(settings: Record<string, unknown>, treatment: RedisTreatment, durability: DurabilityId): string | null {
  const expectedSave = (treatment.save ?? []).join(' ');
  if (settings.save !== expectedSave || settings.appendonly !== treatment.appendonly || settings.dir !== '/data') {
    return `effective_redis_config_mismatch:${durability}`;
  }
  if (treatment.appendfsync && settings.appendfsync !== treatment.appendfsync) return `effective_appendfsync_mismatch:${durability}`;
  for (const key of ['no-appendfsync-on-rewrite', 'auto-aof-rewrite-percentage', 'auto-aof-rewrite-min-size', 'aof-use-rdb-preamble']) {
    if (treatment[key] === undefined) continue;
    const expected = key === 'auto-aof-rewrite-min-size' ? normalizeRedisSize(treatment[key]) : String(treatment[key]);
    const actual = key === 'auto-aof-rewrite-min-size' ? normalizeRedisSize(settings[key]) : settings[key];
    if (actual !== expected) return `effective_${key}_mismatch:${durability}`;
  }
  return null;
}

function normalizeRedisSize(value: unknown): string {
  const text = String(value ?? '').trim().toLowerCase();
  const match = /^(\d+(?:\.\d+)?)(b|kb|k|mb|m|gb|g|tb|t)?$/.exec(text);
  if (!match) return text;
  const factors: Record<string, number> = { b: 1, kb: 1024, k: 1024, mb: 1024 ** 2, m: 1024 ** 2, gb: 1024 ** 3, g: 1024 ** 3, tb: 1024 ** 4, t: 1024 ** 4 };
  return String(Number(match[1]) * (factors[match[2]] ?? 1));
}

function redisSettings(reply: unknown): Record<string, unknown> {
  const values = Array.isArray(reply) ? reply : [];
  const settings: Record<string, unknown> = {};
  for (let index = 0; index < values.length; index += 2) {
    const key = values[index];
    const value = values[index + 1];
    if (typeof key !== 'string') continue;
    settings[key] = Array.isArray(value)
      ? value.map((item) => Array.isArray(item) ? item.join(' ') : String(item)).join(' ')
      : value;
  }
  return settings;
}

export async function waitRedis(
  redis: RedisReadClient,
  expectedVersion: string,
  durability: DurabilityId,
  treatment: RedisTreatment,
  timeoutMs = 10_000,
) {
  const deadline = Date.now() + timeoutMs;
  let lastError: unknown;
  while (Date.now() < deadline) {
    try {
      if (await redis.ping?.() === 'PONG') {
        const infoReply = await redis.info?.('server');
        const info = typeof infoReply === 'string' ? infoReply : '';
        const actualVersion = parseRedisInfo(info).redis_version;
        if (actualVersion !== expectedVersion) {
          throw new Error(`Redis version mismatch: expected ${expectedVersion}, got ${actualVersion ?? 'unknown'}`);
        }
        const reply = await redis.configGet?.('save', 'appendonly', 'appendfsync', 'dir', 'auto-aof-rewrite-percentage', 'no-appendfsync-on-rewrite', 'auto-aof-rewrite-min-size', 'aof-use-rdb-preamble');
        const settings = redisSettings(reply);
        const mismatch = validateRedisTreatmentConfig(settings, treatment, durability);
        if (mismatch) throw new Error(mismatch);
        return { version: actualVersion, info, settings };
      }
    } catch (error) {
      lastError = error;
      const message = error instanceof Error ? error.message : String(error);
      // These indicate a wrong experiment environment, not a transient startup condition.
      if (/version mismatch|config mismatch|effective_.*_mismatch/.test(message)) throw error;
    }
    await new Promise<void>((resolve) => setTimeout(resolve, 50));
  }
  const detail = lastError instanceof Error ? lastError.message : lastError ? String(lastError) : 'no successful PING';
  throw new Error(`Redis readiness timed out: ${detail}`);
}

export async function waitRedisRole(redis: RedisReadClient, expectedRole: string, timeoutMs = 10_000): Promise<Record<string, string>> {
  const deadline = Date.now() + timeoutMs;
  let lastRole: string | null = null;
  let lastError: unknown;
  while (Date.now() < deadline) {
    try {
      const reply = await redis.info?.('replication');
      const fields = parseRedisInfo(typeof reply === 'string' ? reply : '');
      lastRole = fields.role ?? null;
      if (lastRole === expectedRole) return fields;
    } catch (error) { lastError = error; }
    await new Promise<void>((resolve) => setTimeout(resolve, 100));
  }
  const errorDetail = lastError instanceof Error ? `; lastError=${lastError.message}` : '';
  throw new Error(`Redis role did not become ${expectedRole} within ${timeoutMs} ms (lastRole=${lastRole ?? 'unknown'}${errorDetail})`);
}

export async function waitReplicaReady(replica: RedisReadClient, timeoutMs = 15_000): Promise<Record<string, string>> {
  const deadline = Date.now() + timeoutMs;
  let lastFields: Record<string, string> = {};
  while (Date.now() < deadline) {
    try {
      const reply = await replica.info?.('replication');
      lastFields = parseRedisInfo(typeof reply === 'string' ? reply : '');
      if (lastFields.role === 'slave' && lastFields.master_link_status === 'up' && lastFields.master_sync_in_progress === '0') return lastFields;
    } catch { /* Redis may still be starting; retry until the readiness deadline. */ }
    await new Promise<void>((resolve) => setTimeout(resolve, 100));
  }
  throw new Error(`Redis replica did not become synchronized: ${JSON.stringify(lastFields)}`);
}
