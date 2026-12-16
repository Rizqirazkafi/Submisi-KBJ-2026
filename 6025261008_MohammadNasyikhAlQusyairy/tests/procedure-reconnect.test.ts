import test from 'node:test';
import assert from 'node:assert/strict';
import { DockerInstrument } from '@/instruments/DockerInstrument.ts';
import { LazyFSInstrument } from '@/instruments/LazyFSInstrument.ts';
import { LazyFSWriteLossProcedure } from '@/procedures/LazyFSWriteLossProcedure.ts';
import { PrimaryReplicaFailoverProcedure } from '@/procedures/PrimaryReplicaFailoverProcedure.ts';

function redisClient(initialPort: number) {
  return {
    port: initialPort,
    reconnectCalls: [] as number[],
    async reconnect(port: number) {
      this.reconnectCalls.push(port);
      this.port = port;
    },
    async info() { return '# Replication\r\nrole:master\r\n'; },
  };
}

test('F2 recovery reconnects both trial Redis clients to the newly created recovery Redis', async (t) => {
  const originalDockerStart = DockerInstrument.prototype.start;
  const originalDockerCaptureLogs = DockerInstrument.prototype.captureLogs;
  const originalDockerCleanup = DockerInstrument.prototype.cleanup;
  const originalLazyfsStart = LazyFSInstrument.prototype.start;

  t.after(() => {
    DockerInstrument.prototype.start = originalDockerStart;
    DockerInstrument.prototype.captureLogs = originalDockerCaptureLogs;
    DockerInstrument.prototype.cleanup = originalDockerCleanup;
    LazyFSInstrument.prototype.start = originalLazyfsStart;
  });

  DockerInstrument.prototype.start = async function () {
    this.port = 6380;
    return { containerId: 'fake-recovery-container', name: this.name, port: 6380 } as any;
  };
  DockerInstrument.prototype.captureLogs = async function () {};
  DockerInstrument.prototype.cleanup = async function () {};
  LazyFSInstrument.prototype.start = async function () {
    return { mountDir: '/tmp/dpop-f2-recovery-mount', backingDir: '/tmp/dpop-f2-recovery-backing' } as any;
  };

  const redis = redisClient(6379);
  const serverRedis = redisClient(6379);
  const events: string[] = [];
  const context: any = {
    config: { experimentId: 'dpop-test', redis: { image: 'redis@sha256:' + 'a'.repeat(64) } },
    trial: { trialId: 'trial-000001', durability: 'D2' },
    runId: 'run-20261215t000000-abcdef',
    runDir: '/tmp/dpop-f2-test',
    trialDir: '/tmp/dpop-f2-test/trials/trial-000001',
    event: async (type: string) => { events.push(type); },
    redisInfra: {
      killForF1: async () => ({ exitCode: 137, finishedAt: new Date().toISOString() }),
      captureLogs: async () => {},
      cleanup: async () => {},
    },
    redisInfras: [],
    redis,
    serverRedis,
    lazyfs: {
      clearCache: async () => 'finished::clear-cache',
      unmountAndVerify: async () => ({ clean: true }),
    },
    treatment: { save: [], appendonly: 'yes', appendfsync: 'everysec' },
  };

  await new LazyFSWriteLossProcedure().execute(context);

  assert.deepEqual(redis.reconnectCalls, [6380]);
  assert.deepEqual(serverRedis.reconnectCalls, [6380]);
  assert.equal(redis.port, 6380);
  assert.equal(serverRedis.port, 6380);
  assert.ok(events.includes('lazyfs_recovery_mount_ready'));
  assert.ok(events.includes('redis_recreated_for_recovery'));
  assert.ok(events.includes('redis_clients_reconnected'));
});

test('F4 promotion reconnects both trial Redis clients to the promoted replica port', async () => {
  const redis = redisClient(6379);
  const serverRedis = redisClient(6379);
  const events: string[] = [];
  const replicaRedis = {
    port: 6381,
    async command() { return 'OK'; },
    async info() { return '# Replication\\r\\nrole:master\\r\\n'; },
  };
  const context: any = {
    config: { redis: { version: '7.4.12' } },
    trial: { trialId: 'trial-000001', durability: 'D2', replicaLagMode: 'none' },
    runId: 'run-20261215t000000-abcdef',
    event: async (type: string) => { events.push(type); },
    redisInfra: {
      killForF1: async () => ({ exitCode: 137, finishedAt: new Date().toISOString() }),
    },
    replicaInfra: { port: 6381 },
    replicaRedis,
    redis,
    serverRedis,
    treatment: { save: [], appendonly: 'yes', appendfsync: 'everysec' },
    replicationOffset: () => ({ role: 'master', masterReplOffset: 100, slaveReplOffset: 100 }),
    waitRedisRole: async () => ({ role: 'master' }),
    waitRedis: async () => ({}),
    failoverCommandTimeoutMs: 10_000,
    executionStage: 'fault_execution',
  };

  await new PrimaryReplicaFailoverProcedure().execute(context);

  assert.deepEqual(redis.reconnectCalls, [6381]);
  assert.deepEqual(serverRedis.reconnectCalls, [6381]);
  assert.equal(redis.port, 6381);
  assert.equal(serverRedis.port, 6381);
  assert.ok(events.includes('redis_failover_promoted'));
  assert.ok(events.includes('redis_clients_reconnected'));
});

test('F4 refuses to continue if the promoted replica has no published host port', async () => {
  const redis = redisClient(6379);
  const serverRedis = redisClient(6379);
  const context: any = {
    config: { redis: { version: '7.4.12' } },
    trial: { trialId: 'trial-000001', durability: 'D2', replicaLagMode: 'none' },
    event: async () => {},
    redisInfra: { killForF1: async () => ({ exitCode: 137, finishedAt: new Date().toISOString() }) },
    replicaInfra: { port: null },
    replicaRedis: { command: async () => 'OK', info: async () => '# Replication\\r\\nrole:master\\r\\n' },
    redis,
    serverRedis,
    treatment: { save: [], appendonly: 'yes', appendfsync: 'everysec' },
    replicationOffset: () => ({ role: 'master' }),
    waitRedisRole: async () => ({ role: 'master' }),
    waitRedis: async () => ({}),
    failoverCommandTimeoutMs: 10_000,
  };

  await assert.rejects(
    new PrimaryReplicaFailoverProcedure().execute(context),
    /Promoted replica has no valid published port/,
  );
  assert.deepEqual(redis.reconnectCalls, []);
  assert.deepEqual(serverRedis.reconnectCalls, []);
});
