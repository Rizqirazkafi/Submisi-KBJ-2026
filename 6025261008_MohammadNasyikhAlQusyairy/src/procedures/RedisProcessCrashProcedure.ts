/** F1 procedure: stop the Redis process; recovery later restarts the same Redis container. */
import type { TrialFaultContext } from '@/types/index.ts';

export class RedisProcessCrashProcedure {
  failureModel = 'F1';
  async execute(c: TrialFaultContext): Promise<TrialFaultContext> {
    // 1. Send SIGKILL to the Redis container.
    c.faultResult = await c.redisInfra.killForF1();

    // 2. Record the exact fault completion time and evidence.
    c.faultCompletedNs = process.hrtime.bigint();
    await c.event('fault_completed', {
      faultModel: 'F1', faultCompletedMonotonicNs: c.faultCompletedNs.toString(),
      redisExitCode: c.faultResult.exitCode, redisFinishedAt: c.faultResult.finishedAt,
    });
    return c;
  }
}
