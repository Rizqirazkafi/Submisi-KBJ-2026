import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const main = await readFile(new URL('../src/DPoPDurabilityExperiment.ts', import.meta.url), 'utf8');
const treatments = await readFile(new URL('../src/treatments/ExperimentTreatments.ts', import.meta.url), 'utf8');

test('main runs unit tests and real F2/F4 integration smoke before asking for confirmation', () => {
  assert.ok(main.indexOf('await this.runTests()') < main.indexOf('await this.runIntegrationSmokeTests()'));
  assert.ok(main.indexOf('await this.runIntegrationSmokeTests()') < main.indexOf('await this.confirm()'));
  assert.match(main, /\[Y\/n\]/);
});

test('run-all executes the five treatments in order after confirmation', () => {
  const names = ['redisProcessCrashOrRestart', 'lazyfsWriteLoss', 'primaryReplicaFailover', 'temporalReplayExposure', 'ledgerRecoveryGate'];
  let previous = -1;
  for (const name of names) {
    const index = main.indexOf(`treatment.${name}`);
    assert.ok(index > previous, `${name} should execute in treatment order`);
    previous = index;
  }
  assert.match(main, /plannedTrials: 1170/);
});

test('treatments own their trial loops and do not create authorization or treatment records', async () => {
  const files = [
    'RedisProcessCrashTreatment.ts',
    'LazyFSWriteLossTreatment.ts',
    'PrimaryReplicaFailoverTreatment.ts',
    'TemporalReplayExposureTreatment.ts',
    'LedgerRecoveryGateTreatment.ts',
  ];
  for (const file of files) {
    const source = await readFile(new URL(`../src/treatments/${file}`, import.meta.url), 'utf8');
    assert.match(source, /for \(const trial of .*matrix\.trials\)/, file);
    assert.match(source, /runTrial\(/, file);
    assert.match(source, /failureProcedure:/, file);
    assert.doesNotMatch(source, /writeTreatmentRecord/i, file);
  }
  assert.match(treatments, /class ExperimentTreatments/);
});
