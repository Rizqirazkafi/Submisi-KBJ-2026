/** F4 procedure: snapshot replication offsets, fault the primary, promote and verify the replica. */
import type { TrialFaultContext } from '@/types/index.ts';

export class PrimaryReplicaFailoverProcedure {
  failureModel = 'F4';
  async prepareFault(c: TrialFaultContext): Promise<void> {
    if (c.trial.replicaLagMode !== 'disconnect_before_ack') return;
    if (!c.replicaRedis) throw new Error('F4 requires an initialized replica Redis client');
    const reattached = await c.replicaRedis.command('REPLICAOF', c.redisInfra.name, '6379');
    if (reattached !== 'OK') throw new Error(`Replica reattach failed: ${reattached}`);
    await c.event('replica_lag_injection_ended', {
      mode: c.trial.replicaLagMode, command: `REPLICAOF ${c.redisInfra.name} 6379`,
      note: 'Replication reconnect requested immediately before primary fault; measured offset gap determines whether lag was actually present.',
    });
  }

  async execute(c: TrialFaultContext): Promise<TrialFaultContext> {
    if (!c.replicaRedis || !c.replicaInfra) {
      throw new Error('F4 requires an initialized replica Redis client and replica infrastructure');
    }

    // 1. Snapshot primary and replica replication offsets.
    const primaryReplication = c.replicationOffset(await c.redis.info('replication'));
    const replicaReplication = c.replicationOffset(await c.replicaRedis.info('replication'));
    await c.event('failover_replication_snapshot', { primary: primaryReplication, replica: replicaReplication });

    // 2. Stop the primary and record the fault completion.
    c.faultResult = await c.redisInfra.killForF1();
    c.faultCompletedNs = process.hrtime.bigint();
    await c.event('fault_completed', {
      faultModel: 'F4', failedRole: 'primary', redisExitCode: c.faultResult.exitCode,
      redisFinishedAt: c.faultResult.finishedAt, faultCompletedMonotonicNs: c.faultCompletedNs.toString(),
    });

    // 3. Promote the replica and verify that it becomes Redis master.
    c.restartRequestedNs = process.hrtime.bigint();
    c.executionStage = 'failover_promotion';
    await c.event('redis_failover_promotion_requested', {
      promotionMonotonicNs: c.restartRequestedNs.toString(), promotedRole: 'replica', commandTimeoutMs: c.failoverCommandTimeoutMs,
    });
    const promotion = await c.replicaRedis.command('REPLICAOF', 'NO', 'ONE');
    await c.event('redis_failover_promotion_response', { promotionReply: promotion });
    if (promotion !== 'OK') throw new Error(`Replica promotion failed: ${promotion}`);
    const promotedRole = await c.waitRedisRole(c.replicaRedis, 'master', c.failoverCommandTimeoutMs);
    await c.waitRedis(c.replicaRedis, c.config.redis.version, c.trial.durability, c.treatment);
    const promotedReplication = c.replicationOffset(await c.replicaRedis.info('replication'));
    if (promotedReplication.role !== 'master') throw new Error(`Redis promotion role verification failed: expected master, got ${promotedReplication.role ?? 'unknown'}`);

    // 4. Preserve failover evidence and redirect trial traffic to the promoted port.
    c.failoverEvidence = {
      primaryAtFault: primaryReplication, replicaAtFault: replicaReplication,
      promoted: promotedReplication, promotionReply: promotion, promotedRoleVerified: promotedRole.role === 'master',
    };
    const promotedPort = c.replicaInfra?.port;
    if (!Number.isInteger(promotedPort) || promotedPort! < 1) {
      throw new Error(`Promoted replica has no valid published port: ${promotedPort}`);
    }

    // The application-side and resource-server clients still target the failed
    // primary. Recreate both sockets against the promoted replica before the
    // trial proceeds to recovery inspection and replay evaluation.
    const previousPorts = { trialRedis: c.redis.port, resourceServerRedis: c.serverRedis.port };
    await Promise.all([
      c.redis.reconnect(promotedPort!),
      c.serverRedis.reconnect(promotedPort!),
    ]);
    await c.event('redis_clients_reconnected', {
      previousPorts, targetPort: promotedPort,
      clients: ['trial-redis', 'resource-server-redis'],
    });
    await c.event('redis_failover_promoted', { promotedPort, replication: promotedReplication });
    return c;
  }
}
