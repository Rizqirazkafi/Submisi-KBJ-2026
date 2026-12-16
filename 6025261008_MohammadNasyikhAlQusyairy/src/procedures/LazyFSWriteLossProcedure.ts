import path from 'node:path';
import { DockerInstrument } from '@/instruments/DockerInstrument.ts';
import { LazyFSInstrument } from '@/instruments/LazyFSInstrument.ts';
import type { TrialFaultContext } from '@/types/index.ts';

/** F2 procedure: clear unsynced LazyFS cache, stop Redis, verify unmount, then recreate recovery mount/Redis. */
export class LazyFSWriteLossProcedure {
  failureModel = 'F2';
  async execute(c: TrialFaultContext): Promise<TrialFaultContext> {
    if (!c.lazyfs) throw new Error('F2 requires an active LazyFS fault mount');

    // 1. Clear LazyFS cache so unsynced pages are lost.
    const completion = await c.lazyfs.clearCache();
    const cacheClearedNs = process.hrtime.bigint();
    await c.event('lazyfs_cache_cleared', { command: 'lazyfs::clear-cache', completion, cacheClearedMonotonicNs: cacheClearedNs.toString() });

    // 2. Stop Redis and preserve the container's fault evidence.
    c.faultResult = await c.redisInfra.killForF1();
    c.faultCompletedNs = process.hrtime.bigint();
    await c.event('fault_completed', {
      faultModel: 'F2', command: 'lazyfs::clear-cache+redis-stop', completion,
      redisExitCode: c.faultResult.exitCode, redisFinishedAt: c.faultResult.finishedAt,
      faultCompletedMonotonicNs: c.faultCompletedNs.toString(),
    });
    await c.event('redis_stopped_after_lazyfs_fault', { redisExitCode: c.faultResult.exitCode, redisFinishedAt: c.faultResult.finishedAt });
    await c.redisInfra.captureLogs(path.join(c.trialDir, 'redis-initial-container.log'));
    await c.redisInfra.cleanup();

    // 3. Unmount LazyFS and verify the backing-directory postconditions.
    c.lazyfsFaultPostconditions = await c.lazyfs.unmountAndVerify(c.trial.durability);
    await c.event('lazyfs_shutdown_postconditions', c.lazyfsFaultPostconditions);
    c.lazyfs = null;

    // 4. Start a fresh LazyFS recovery mount.
    c.restartRequestedNs = process.hrtime.bigint();
    await c.event('redis_restart_requested', { restartMonotonicNs: c.restartRequestedNs.toString(), recoveryMode: 'fresh_lazyfs_mount_and_redis_container' });
    const recoveryLazyfs = new LazyFSInstrument({ rootDir: c.runDir, trialId: c.trial.trialId, role: 'recovery' });
    const recoveryMount = await recoveryLazyfs.start();
    c.lazyfs = recoveryLazyfs;
    await c.event('lazyfs_recovery_mount_ready', { lazyfs: recoveryMount });

    // 5. Recreate Redis on the recovery mount and redirect all clients.
    c.redisInfra = new DockerInstrument({
      experimentId: c.config.experimentId, trialId: c.trial.trialId, runId: c.runId,
      rootDir: c.runDir, dataDirOverride: recoveryMount.mountDir, containerSuffix: 'recovery',
      durability: c.trial.durability, image: c.config.redis.image, treatment: c.treatment,
    });
    c.redisInfras.push(c.redisInfra);
    const recoveredIdentity = await c.redisInfra.start();
    await c.event('redis_recreated_for_recovery', { infrastructure: recoveredIdentity });
    // Both clients were connected to the destroyed primary. Updating only the
    // public port field leaves node-redis sockets bound to the old endpoint.
    // Replace both clients' sockets before recovery inspection or HTTP traffic.
    const previousPorts = { trialRedis: c.redis.port, resourceServerRedis: c.serverRedis.port };
    await Promise.all([
      c.redis.reconnect(recoveredIdentity.port),
      c.serverRedis.reconnect(recoveredIdentity.port),
    ]);
    await c.event('redis_clients_reconnected', {
      previousPorts, targetPort: recoveredIdentity.port,
      clients: ['trial-redis', 'resource-server-redis'],
    });
    return c;
  }
}
