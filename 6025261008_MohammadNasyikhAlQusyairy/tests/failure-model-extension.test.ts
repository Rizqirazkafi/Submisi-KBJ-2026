import test from 'node:test';
import assert from 'node:assert/strict';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { FAILURE_MODELS } from '@/constants/configuration.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { DockerInstrument } from '@/instruments/DockerInstrument.ts';
import { LAZYFS_EXPECTED_COMMIT as LAZYFS_COMMIT } from '@/constants/lazyfs.ts';
import { FAILOVER_REDIS_COMMAND_TIMEOUT_MS } from '@/constants/trial.ts';
import { waitRedisRole } from '@/utils/trial/trial-readiness.ts';

test('extended failure matrix contains 240 D0/D2/D3 × F2/F4 trials', async () => {
  const { config } = await loadConfig(new URL('../configs/t2-t3-failure-extension.json', import.meta.url));
  const checked = validateConfig(config);
  assert.equal(checked.valid, true, checked.errors.join('; '));
  assert.equal(config.lazyfs.commit, LAZYFS_COMMIT, 'extension config must pin the LazyFS source used by the runner');
  const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed });
  assert.equal(matrix.plannedTrials, 240);
  assert.equal(validateMatrix(matrix).valid, true);
  assert.deepEqual(FAILURE_MODELS, new Set(['F1', 'F2', 'F4']));
  assert.equal(matrix.trials.filter((trial: any) => trial.failureModel === 'F2').length, 120);
  assert.equal(matrix.trials.filter((trial: any) => trial.failureModel === 'F4').length, 120);
});

test('F4 smoke config contains one trial with explicit failover parameters', async () => {
  const { config } = await loadConfig(new URL('../tests/fixtures/configs/f4-smoke.json', import.meta.url));
  const checked = validateConfig(config);
  assert.equal(checked.valid, true, checked.errors.join('; '));
  assert.equal(buildMatrix(config).plannedTrials, 1);
  assert.ok(config.redisFailover.topology);
});

test('Redis replica config adds only the validated replicaof directive', () => {
  const redis = new DockerInstrument({
    experimentId: 'dpop-test', trialId: 'trial-000001', runId: 'run-20261130t000000-abcdef', rootDir: '/tmp/dpop-test',
    containerSuffix: 'replica', networkNameOverride: 'dpop-net-test', replicaOf: { host: 'dpop-primary', port: 6379 },
    durability: 'D2', treatment: { save: [], appendonly: 'yes', appendfsync: 'everysec' },
  });
  const config = redis.renderConfig();
  assert.match(config, /^replicaof dpop-primary 6379$/m);
  assert.match(config, /^appendfsync everysec$/m);
  assert.equal(redis.ownsNetwork, false);
});


test('F4 promotion uses a bounded 10-second Redis command timeout', () => {
  assert.equal(FAILOVER_REDIS_COMMAND_TIMEOUT_MS, 10_000);
});

test('F4 promotion verification waits for Redis to report master role', async () => {
  const replies = [
    '# Replication\r\nrole:slave\r\nmaster_link_status:down\r\n',
    '# Replication\r\nrole:master\r\nconnected_slaves:0\r\n',
  ];
  const fakeRedis = { info: async () => replies.shift() };
  const role = await waitRedisRole(fakeRedis, 'master', 500);
  assert.equal(role.role, 'master');
});

test('F4 promotion verification fails if Redis never reaches master role', async () => {
  const fakeRedis = { info: async () => '# Replication\r\nrole:slave\r\n' };
  await assert.rejects(() => waitRedisRole(fakeRedis, 'master', 150), /did not become master/);
});


test('F2 and F4 integration smoke fixtures each contain exactly one D2 trial', async () => {
  for (const [file, failureModel] of [
    ['f2-smoke.json', 'F2'],
    ['f4-smoke.json', 'F4'],
  ] as const) {
    const { config } = await loadConfig(new URL(`../tests/fixtures/configs/${file}`, import.meta.url));
    const checked = validateConfig(config);
    assert.equal(checked.valid, true, checked.errors.join('; '));
    const matrix = buildMatrix(config, { seed: `${config.experimentId}-test` });
    assert.equal(matrix.plannedTrials, 1);
    assert.equal(matrix.trials[0].failureModel, failureModel);
    assert.equal(matrix.trials[0].durability, 'D2');
    assert.equal(config.purpose, 'integration-smoke');
  }
});
