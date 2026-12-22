import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { loadConfig } from '@/utils/config.ts';

const root = path.resolve(import.meta.dirname, '..');
const configs = [
  't1-redis-process-crash.json',
  't2-lazyfs-window-refinement.json',
  't2-t3-failure-extension.json',
  't3-replica-lag.json',
  't4-temporal-replay-exposure.json',
  't5-ledger-factorial.json',
  't5-ledger-recovery.json',
];

test('treatment configs inherit the shared DPoP and Redis settings', async () => {
  for (const name of configs) {
    const { config, hash } = await loadConfig(path.join(root, 'configs', name));
    assert.equal(config.profile.algorithm, 'ES256', name);
    assert.equal(config.profile.proofValidityMs, 60_000, name);
    assert.equal(config.redis.version, '7.4.12', name);
    assert.match(config.redis.image, /^redis@sha256:/, name);
    assert.equal(typeof hash, 'string', name);
    assert.equal(hash.length, 64, name);
    assert.equal('extends' in config, false, name);
  }
});
