import type { DurabilityId, JsonValue, JsonObject } from './common.ts';
import type { RedisReply, RedisClient } from './redis.ts';
import type { RedisTreatment, ExperimentConfig, ExperimentTrial } from './experiment.ts';
import type { LedgerRecord } from './ledger.ts';
import type { HttpResponse, ProbeResult, ReplayStateSnapshot, RestorationEvidence, RecoveryRestoration } from './replay.ts';
import { ResumeResult } from './resume.ts';

export type DockerContainerInstrument = {
  name: string;
  networkName: string | null;
  port: number | null;
  containerId: string | null;
  start(): Promise<{ containerId: string; name: string; port: number;[key: string]: JsonValue }>;
  killForF1(): Promise<{ exitCode: number; finishedAt: string }>;
  captureLogs(destination: string): Promise<void>;
  cleanup(): Promise<void>;
};

export type LazyFSInstrumentInterface = {
  clearCache(): Promise<string>;
  unmountAndVerify(durability: DurabilityId): Promise<Record<string, JsonValue>>;
  cleanup(durability: DurabilityId): Promise<Record<string, JsonValue>>;
  start(): Promise<{ mountDir: string;[key: string]: JsonValue }>;
};

export type ResourceServerControl = {
  setGate(open: boolean): void;
  gateOpen: boolean;
  listen(port?: number): Promise<{ port: number } | { address: string }>;
  close(): Promise<void>;
};

export type EventAppender = (
  eventType: string,
  details?: Record<string, unknown>,
) => Promise<LedgerRecord>;

export type TrialRequestContext = {
  address: { port: number } | string;
  token: string;
  proof: string;
  trial: ExperimentTrial;
  redis: RedisClient;
  resource: ResourceServerControl;
  replayKey: string;
  ledgerPath: string;
  event: EventAppender;
  requestProof(options: { address: { port: number } | string; token: string; proof: string; requestId: string }): Promise<HttpResponse>;
  inspectReplayState(redis: RedisClient, replayKey: string): Promise<ReplayStateSnapshot>;
  validateRestorationEvidence(restoration: RecoveryRestoration, state: ReplayStateSnapshot): RestorationEvidence;
};

export type RecoveryGateExecutionResult = {
  recoveryGateProbe: HttpResponse | null;
  gateProbeResults: ProbeResult[];
  restorationDurationMs: number;
  stateAfterRestoration: ReplayStateSnapshot;
  gateOpenedNs: bigint;
};

export type TrialFaultContext = {
  config: ExperimentConfig;
  trial: ExperimentTrial;
  runId: string;
  runDir: string;
  trialDir: string;
  event: EventAppender;
  firstAckNs: bigint;
  resource: ResourceServerControl;
  redisInfra: DockerContainerInstrument;
  redisInfras: DockerContainerInstrument[];
  redis: RedisClient & { reconnect(port: number): Promise<void> };
  serverRedis: RedisClient & { port: number; reconnect(port: number): Promise<void> };
  replicaRedis: (RedisClient & { port: number }) | null;
  replicaInfra: DockerContainerInstrument | null;
  lazyfs: LazyFSInstrumentInterface | null;
  treatment: RedisTreatment;
  replicationOffset(info: RedisReply): Record<string, string | number | null>;
  waitRedisRole(redis: RedisClient, role: string, timeoutMs: number): Promise<Record<string, string>>;
  waitRedis(redis: RedisClient, version: string, durability: DurabilityId, treatment: RedisTreatment): Promise<unknown>;
  failoverCommandTimeoutMs: number;
  executionStage: string;
  gateClosedNs: bigint | null;
  restartRequestedNs: bigint | null;
  failoverEvidence: JsonObject | null;
  lazyfsFaultPostconditions: Record<string, JsonValue> | null;
  faultRequestedNs?: bigint;
  faultCompletedNs?: bigint;
  faultResult?: { exitCode: number; finishedAt: string };
};

export type TrialCleanupContext = {
  resource: ResourceServerControl | null;
  redisInfras: DockerContainerInstrument[];
  redisClients: RedisClient[];
  trialDir: string;
  trial: ExperimentTrial;
  event: EventAppender;
  lazyfs: LazyFSInstrumentInterface | null;
  cleanupStatus: string;
  result: ResumeResult;
  ledger: { close(): Promise<void> };
  lazyfsFaultPostconditions: Record<string, JsonValue> | null;
};

export type LazyFSExitInfo = {
  code: number | null;
  signal: NodeJS.Signals | null;
  pid?: number | null;
  error?: string;
};

export type LazyFSCompletionWaiter = {
  expected: string;
  resolve: (value: string) => void;
  reject: (reason: Error) => void;
  timer: NodeJS.Timeout;
};

export type LazyFSOptions = {
  rootDir: string;
  trialId: string;
  role?: string;
  source?: string;
  binary?: string;
};

export type DockerInstrumentOptions = {
  experimentId: string;
  trialId: string;
  runId: string;
  rootDir: string;
  dataDirOverride?: string;
  containerSuffix?: string;
  durability?: string;
  image?: string;
  treatment?: RedisTreatment;
  networkNameOverride?: string | null;
  replicaOf?: { host: string; port: number } | null;
};



