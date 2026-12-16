import type { DurabilityId, FailureModel, Mitigation, JsonObject, JsonValue } from './common.ts';

export type RedisTreatment = {
  save: string[];
  appendonly: string;
  appendfsync?: string;
  'no-appendfsync-on-rewrite'?: string;
  'auto-aof-rewrite-percentage'?: number;
  'auto-aof-rewrite-min-size'?: string;
  'aof-use-rdb-preamble'?: string;
  [key: string]: JsonValue | undefined;
};

export type ExperimentTrial = {
  trialId: string;
  durability: DurabilityId;
  failureModel: FailureModel;
  mitigation: Mitigation;
  ackToFaultMs: number;
  replayStateTtlMs: number;
  replayDelayMs?: number;
  preProofDelayMs?: number;
  proofValidityMs?: number;
  futureSkewSeconds?: number;
  gateProbeCount?: number;
  replicaLagMode?: 'none' | 'disconnect_before_ack';
  repetition: number;
  rerunOf?: string;
  [key: string]: JsonValue | undefined;
};

export type ExperimentMatrixFactors = {
  durability: JsonValue[];
  failureModel: JsonValue[];
  ackToFaultMs: JsonValue[];
  replayStateTtlMs: JsonValue[];
  mitigation: JsonValue[];
  proofValidityMs?: JsonValue[];
  replayDelayMs?: JsonValue[];
  preProofDelayMs?: JsonValue[];
  gateProbeCount?: JsonValue[];
  replicaLagMode?: JsonValue[];
  [key: string]: JsonValue[] | undefined;
};

export type ExperimentMatrix = {
  experimentId: string;
  title: string;
  matrixSpec: JsonObject;
  plannedTrials: number;
  randomizationSeed: string;
  configHash: string;
  matrixHash: string;
  trials: ExperimentTrial[];
  [key: string]: JsonValue | ExperimentTrial[] | undefined;
};

export type ExperimentConfig = {
  experimentId: string;
  title: string;
  purpose: string;
  profile: JsonObject & {
    proofValidityMs: number;
    futureSkewSeconds?: number;
    replayTtlMs?: number;
    replayDelayMs?: number;
    timingToleranceMs?: number;
    ttlMarginMs?: number;
    algorithm?: string;
    nonce?: boolean;
    method?: string;
    path?: string;
  };
  redis: JsonObject & { image: string; version: string };
  redisTreatments: Record<string, RedisTreatment>;
  matrix: JsonObject & {
    randomizationSeed?: string;
    repetitions?: number;
    factors?: ExperimentMatrixFactors;
  };
  timingToleranceMs?: number;
  lazyfs?: JsonObject & { commit?: string };
  redisFailover?: JsonObject;
  recoveryGate?: JsonObject;
  [key: string]: JsonValue | undefined;
};

export type RunManifest = {
  runId: string;
  profile: string;
  status: string;
  plannedTrials: number;
  matrixHash?: string;
  [key: string]: JsonValue | undefined;
};

export type ResumeMatrix = {
  plannedTrials: number;
  trials: Array<{ trialId: string; [key: string]: unknown }>;
};

export type RunWorkspaceHandle = {
  runId: string;
  directory: string;
  manifest: RunManifest;
  matrix: ExperimentMatrix;
};

export type TreatmentExecutionResult = {
  treatmentId: string;
  runId?: string;
  sharedExtensionRun?: { runId: string };
  [key: string]: unknown;
};
