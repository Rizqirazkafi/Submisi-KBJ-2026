import type { RedisReply } from '@/types/index.ts';

export function parseRedisInfo(infoText: string): Record<string, string> {
  const fields: Record<string, string> = {};
  for (const line of infoText.split(/\r?\n/)) {
    if (!line || line.startsWith('#')) continue;
    const separator = line.indexOf(':');
    if (separator < 1) continue;
    fields[line.slice(0, separator)] = line.slice(separator + 1);
  }
  return fields;
}

export function replicationOffset(info: RedisReply): Record<string, string | number | null> {
  const fields = parseRedisInfo(typeof info === 'string' ? info : '');
  return {
    role: fields.role ?? null,
    masterReplOffset: Number(fields.master_repl_offset ?? NaN),
    slaveReplOffset: Number(fields.slave_repl_offset ?? fields.replica_repl_offset ?? NaN),
    masterLinkStatus: fields.master_link_status ?? null,
    masterSyncInProgress: fields.master_sync_in_progress ?? null,
  };
}
