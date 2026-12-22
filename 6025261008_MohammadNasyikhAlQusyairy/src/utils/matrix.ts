import { createHash } from 'node:crypto';
import { canonicalJson, configHash } from '@/utils/config.ts';

export function matrixCombinations(config: any) {
  const { factors, repetitions } = config.matrix;
  const names = Object.keys(factors).sort();
  const combinations: any[] = [];
  function visit(index: any, row: any) {
    if (index === names.length) {
      for (let repetition = 1; repetition <= repetitions; repetition += 1) {
        combinations.push({ ...row, repetition });
      }
      return;
    }
    const name = names[index];
    for (const value of factors[name]) visit(index + 1, { ...row, [name]: value });
  }
  visit(0, {});
  return combinations;
}

export function buildMatrix(config: any, { seed = 'dpop-experiment-default' }: any = {}) {
  const rows = matrixCombinations(config);
  const signatures = new Set();
  for (const row of rows) {
    const signature = canonicalJson(row);
    if (signatures.has(signature)) throw new Error(`Duplicate matrix combination: ${signature}`);
    signatures.add(signature);
  }
  let counter = 0;
  let pool = Buffer.alloc(0);
  function randomUint32() {
    if (pool.length < 4) {
      pool = Buffer.concat([pool, createHash('sha256').update(`${seed}:${counter++}`).digest()]);
    }
    const value = pool.readUInt32BE(0);
    pool = pool.subarray(4);
    return value;
  }
  for (let i = rows.length - 1; i > 0; i -= 1) {
    const j = randomUint32() % (i + 1);
    [rows[i], rows[j]] = [rows[j], rows[i]];
  }
  const trials = rows.map((factors, index: any) => ({
    trialId: `trial-${String(index + 1).padStart(6, '0')}`,
    ...factors,
  }));
  const manifest: any = {
    experimentId: config.experimentId,
    title: config.title,
    matrixSpec: config.matrix,
    plannedTrials: trials.length,
    randomizationSeed: seed,
    configHash: configHash(config),
    trials,
  };
  manifest.matrixHash = createHash('sha256').update(canonicalJson(manifest)).digest('hex');
  return manifest;
}

export function validateMatrix(manifest: any) {
  const errors = [];
  const ids = new Set();
  const combinations = new Set();
  for (const trial of manifest.trials ?? []) {
    if (!/^trial-\d{6}$/.test(trial.trialId ?? '')) errors.push(`invalid trial ID: ${trial.trialId}`);
    if (ids.has(trial.trialId)) errors.push(`duplicate trial ID: ${trial.trialId}`);
    ids.add(trial.trialId);
    const { trialId, ...combination } = trial;
    const key = canonicalJson(combination);
    if (combinations.has(key)) errors.push(`duplicate trial combination: ${key}`);
    combinations.add(key);
  }
  if (manifest.plannedTrials !== manifest.trials?.length) errors.push('plannedTrials does not match generated trial count');
  return { valid: errors.length === 0, errors };
}
