import type { JsonObject, JsonValue } from './common.ts';

export type LedgerEvent = {
  eventId?: number;
  eventType: string;
  trialId?: string;
  wallTimestamp?: string;
  monotonicTimestampNs?: string;
  previousEventHash?: string;
  eventHash?: string;
  faultRequestedMonotonicNs?: string;
  faultCompletedMonotonicNs?: string;
  recoveryDurationMs?: number;
  serviceDowntimeMs?: number;
  primary?: JsonObject;
  replica?: JsonObject;
  [key: string]: JsonValue | undefined;
};

export type LedgerRecord = {
  eventId: number;
  eventType: string;
  trialId?: string;
  wallTimestamp: string;
  monotonicTimestampNs: string;
  previousEventHash: string;
  eventHash?: string;
  [key: string]: JsonValue | undefined;
};
