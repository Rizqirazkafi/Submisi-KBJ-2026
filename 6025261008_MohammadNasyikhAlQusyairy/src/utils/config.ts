import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { DURABILITY_IDS, FAILURE_MODELS, MITIGATIONS, ORACLE_OUTCOMES } from '@/constants/configuration.ts';
import type { ExperimentConfig, JsonValue } from '@/types/index.ts';

export { DURABILITY_IDS, FAILURE_MODELS, MITIGATIONS, ORACLE_OUTCOMES };

export function canonicalJson(value: JsonValue | undefined): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).filter((key) => value[key] !== undefined).sort().map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`).join(',')}}`;
  }
  return JSON.stringify(value) ?? 'null';
}

export function sha256(value: string): string {
  return createHash('sha256').update(value).digest('hex');
}

export function configHash(config: ExperimentConfig): string {
  return sha256(canonicalJson(config));
}

function mergeConfig(base: Record<string, any>, override: Record<string, any>) {
  const merged = { ...base };
  for (const [key, value] of Object.entries(override)) {
    merged[key] = value && !Array.isArray(value) && typeof value === 'object'
      && base[key] && !Array.isArray(base[key]) && typeof base[key] === 'object'
      ? mergeConfig(base[key], value)
      : value;
  }
  return merged;
}

async function readConfig(file: string, stack = new Set<string>()): Promise<Record<string, any>> {
  const absolute = path.resolve(file);
  if (stack.has(absolute)) throw new Error(`Circular config inheritance: ${absolute}`);
  let current: Record<string, any>;
  try {
    current = JSON.parse(await readFile(absolute, 'utf8'));
  } catch (error) {
    throw new Error(`Cannot read config ${absolute}: ${error.message}`, { cause: error });
  }
  if (!current.extends) return current;
  const base = await readConfig(path.resolve(path.dirname(absolute), current.extends), new Set(stack).add(absolute));
  delete current.extends;
  return mergeConfig(base, current);
}

export async function loadConfig(file: string | URL): Promise<{ config: ExperimentConfig; hash: string }> {
  const config = await readConfig(file instanceof URL ? fileURLToPath(file) : file) as ExperimentConfig;
  return { config, hash: configHash(config) };
}

function validateProfile(config: ExperimentConfig, errors: string[]) {
  const profile = config.profile;
  if (!profile || typeof profile !== 'object') {
    errors.push('profile is required');
    return;
  }
  if (profile.algorithm !== 'ES256') errors.push('profile.algorithm must be ES256');
  if (!Number.isInteger(profile.proofValidityMs) || profile.proofValidityMs <= 0) errors.push('profile.proofValidityMs must be a positive integer');
  if (!Number.isFinite(profile.futureSkewSeconds) || profile.futureSkewSeconds < 0) errors.push('profile.futureSkewSeconds must be non-negative');
  if (!Number.isInteger(profile.replayTtlMs) || profile.replayTtlMs < profile.proofValidityMs + (profile.ttlMarginMs ?? 0)) errors.push('profile.replayTtlMs must cover proof validity plus ttlMarginMs');
  if (!Number.isInteger(profile.ttlMarginMs) || profile.ttlMarginMs < 0) errors.push('profile.ttlMarginMs must be a non-negative integer');
  if (profile.nonce !== false) errors.push('profile.nonce must be false for this experiment');
  if (profile.method !== 'POST' || profile.path !== '/resource') errors.push('profile resource route must be POST /resource');
}

function validateRedis(config: ExperimentConfig, errors: string[]) {
  const redis = config.redis;
  if (!redis || typeof redis !== 'object') {
    errors.push('redis is required');
    return;
  }
  if (!/^redis@sha256:[a-f0-9]{64}$/.test(redis.image)) errors.push('redis.image must be an immutable image digest');
  if (!redis.version) errors.push('redis.version is required');
  if (redis.networkMode !== 'loopback-published-port') errors.push('redis.networkMode must be loopback-published-port');
}

function validateMatrix(config: ExperimentConfig, errors: string[]) {
  const matrix = config.matrix;
  if (!matrix || typeof matrix !== 'object') {
    errors.push('matrix is required');
    return;
  }
  if (!Number.isInteger(matrix.repetitions) || matrix.repetitions < 1) errors.push('matrix.repetitions must be a positive integer');
  const factors = matrix.factors;
  const required = ['durability', 'failureModel', 'ackToFaultMs', 'replayStateTtlMs', 'mitigation'];
  if (!factors || typeof factors !== 'object') {
    errors.push('matrix.factors is required');
    return;
  }
  for (const name of required) {
    const values = factors[name];
    if (!Array.isArray(values) || values.length === 0) errors.push(`matrix.factors.${name} must be a non-empty array`);
    else if (new Set(values.map(canonicalJson)).size !== values.length) errors.push(`matrix.factors.${name} contains duplicate values`);
  }
  for (const id of factors.durability ?? []) {
    if (typeof id !== 'string' || !DURABILITY_IDS.has(id)) errors.push(`unsupported durability treatment: ${id}`);
    else if (!config.redisTreatments?.[id]) errors.push(`redisTreatments.${id} is required by the matrix`);
  }
  for (const id of factors.failureModel ?? []) if (typeof id !== 'string' || !FAILURE_MODELS.has(id)) errors.push(`unsupported failure model: ${id}`);
  for (const id of factors.mitigation ?? []) if (typeof id !== 'string' || !MITIGATIONS.has(id)) errors.push(`unsupported mitigation: ${id}`);
  for (const ms of factors.ackToFaultMs ?? []) if (typeof ms !== 'number' || !Number.isFinite(ms) || ms <= 0) errors.push(`invalid ACK-to-fault interval: ${ms}`);
  for (const ttl of factors.replayStateTtlMs ?? []) if (typeof ttl !== 'number' || !Number.isInteger(ttl) || ttl < (config.profile?.proofValidityMs ?? 0)) errors.push(`replay TTL ${ttl} must be an integer at least as long as proof validity`);
  for (const ms of factors.proofValidityMs ?? []) if (typeof ms !== 'number' || !Number.isInteger(ms) || ms < 1000) errors.push(`proofValidityMs ${ms} must be an integer of at least 1000 ms`);
  for (const ms of factors.replayDelayMs ?? []) if (typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0 || ms > 120000) errors.push(`replayDelayMs ${ms} must be between 0 and 120000 ms`);
  for (const ms of factors.preProofDelayMs ?? []) if (typeof ms !== 'number' || !Number.isInteger(ms) || ms < 0 || ms > 10000) errors.push(`preProofDelayMs ${ms} must be an integer between 0 and 10000 ms`);
  for (const count of factors.gateProbeCount ?? []) if (typeof count !== 'number' || !Number.isInteger(count) || count < 1 || count > 100) errors.push(`gateProbeCount ${count} must be an integer from 1 through 100`);
  for (const mode of factors.replicaLagMode ?? []) {
    if (typeof mode !== 'string' || !['none', 'disconnect_before_ack'].includes(mode)) errors.push(`unsupported replicaLagMode: ${mode}`);
    if (mode !== 'none' && !(factors.failureModel ?? []).includes('F4')) errors.push('replicaLagMode injection is only valid for F4 trials');
  }
}

export function validateConfig(config: ExperimentConfig) {
  const errors: string[] = [];
  if (!config || typeof config !== 'object' || Array.isArray(config)) return { valid: false, errors: ['Configuration must be a JSON object'] };
  if (config.schemaVersion !== 1) errors.push('schemaVersion must be 1');
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$/.test(config.experimentId ?? '')) errors.push('experimentId must be 3-64 safe characters');
  validateProfile(config, errors);
  validateRedis(config, errors);
  validateMatrix(config, errors);
  return { valid: errors.length === 0, errors };
}
