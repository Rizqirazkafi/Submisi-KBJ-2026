import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { TREATMENT_CONFIGS, TREATMENT_MENU } from '@/constants/experiment.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';

const ROOT = path.resolve(import.meta.dirname, '..');

async function load(key: keyof typeof TREATMENT_CONFIGS) {
  return (await loadConfig(path.join(ROOT, TREATMENT_CONFIGS[key]))).config;
}

test('every menu entry is a valid configuration with the advertised trial count', async () => {
  for (const item of TREATMENT_MENU) {
    const config = await load(item.config);
    assert.deepEqual(validateConfig(config).errors, [], item.title);
    const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed });
    assert.equal(validateMatrix(matrix).valid, true, item.title);
    assert.equal(matrix.plannedTrials, item.trials, item.title);
  }
});

test('start-phase matrix has 10 trials in each delay and interval cell', async () => {
  const config = await load('f2StartPhase');
  const { trials } = buildMatrix(config, { seed: config.matrix.randomizationSeed });
  for (const delay of [0, 1100]) {
    for (const interval of [100, 500, 750]) {
      assert.equal(trials.filter((t: any) => t.preProofDelayMs === delay && t.ackToFaultMs === interval).length, 10);
    }
  }
});

test('invalid preProofDelayMs is rejected', async () => {
  const config = await load('f2StartPhase');
  config.matrix.factors.preProofDelayMs = [-1];
  assert.equal(validateConfig(config).valid, false);
});
