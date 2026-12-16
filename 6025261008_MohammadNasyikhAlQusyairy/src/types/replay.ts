import type { JsonValue, OracleOutcome } from './common.ts';
import type { RedisClient } from './redis.ts';
import type { JsonWebKeyRecord } from './crypto.ts';
import type { ExperimentTrial } from './experiment.ts';

export type ReplayStateSnapshot = {
  keyPresent: boolean;
  valuePresent?: boolean;
  value: string | null;
  pttlMs: number;
};

export type HttpResponse = {
  status: number;
  body: { reason: string; [key: string]: JsonValue };
  redisAck?: boolean;
  replayKeyHash?: string;
  latencyNs?: number | bigint | string;
  requestStartedNs?: number | bigint | string;
  responseNs?: number | bigint | string;
  responseReceivedNs?: number | bigint | string;
  responseLatencyNs?: number | bigint | string;
  verificationLatencyNs?: number | bigint | string;
  redisWriteLatencyNs?: number | bigint | string;
  [key: string]: JsonValue | boolean | number | bigint | undefined;
};

export type ProbeResult = {
  status: number;
  reason: string;
  latencyNs: number | bigint | string;
};

export type RecoveryRestoration = {
  restoredCount: number;
  expiredCount?: number;
  [key: string]: JsonValue | undefined;
};

export type RestorationEvidence = {
  valid: boolean;
  reason: string | null;
  [key: string]: JsonValue | undefined;
};

export type ReplayControlResult = {
  replayDelayMs: number;
  replayStateSnapshot: ReplayStateSnapshot;
  replay: HttpResponse;
  classification: { oracle: OracleOutcome; status: string; reason: string };
  freshControl: HttpResponse;
  freshControlPassed: boolean;
  proofAgeAtReplayMs: number;
};

export type ReplayClassification = {
  oracle: OracleOutcome;
  status: string;
  reason: string;
};

export type ReplayAndControlOptions = {
  redis: RedisClient;
  replayKey: string;
  trial: ExperimentTrial;
  trialId: string;
  proof: string;
  proofHash: string;
  proofIatSeconds: number;
  proofValidityMs: number;
  expectedHtu: string;
  holder: { privateJwk: JsonWebKeyRecord; publicJwk: JsonWebKeyRecord };
  token: string;
  address: { port: number };
  requestProof: (options: { address: { port: number }; token: string; proof: string; requestId: string }) => Promise<HttpResponse>;
  inspectReplayState: (redis: RedisClient, replayKey: string) => Promise<ReplayStateSnapshot>;
  event: (eventType: string, details?: Record<string, unknown>) => Promise<unknown>;
};
