import path from 'node:path';
import { writeFile } from 'node:fs/promises';
import type { ResumeResult, TrialCleanupContext } from '@/types/index.ts';
import { safeErrorCode } from '@/utils/trial/trial-errors.ts';
import { wallNow } from '@/utils/trial/trial-clock.ts';

/** Owns reverse-order infrastructure teardown and durable trial-result persistence. */
export class TrialCleanupProcedure {
  async execute(c: TrialCleanupContext): Promise<ResumeResult> {
    // 1. Close the resource server before infrastructure teardown.
    if (c.resource) await c.resource.close().catch(() => { });

    // 2. Close persistent Redis client connections before removing containers.
    for (const client of c.redisClients) client.close?.();

    // 3. Remove Redis containers and networks in reverse allocation order.
    let cleanupError = null;
    for (const [index, infra] of [...c.redisInfras].reverse().entries()) {
      if (infra.containerId) {
        try {
          await infra.captureLogs(path.join(c.trialDir, `redis-container-${index}.log`));
        } catch (error) {
          // Log collection is evidence preservation, not a prerequisite for
          // teardown. Record the failure but always attempt owned-resource cleanup.
          cleanupError ??= error;
        }
      }
      if (infra.containerId || infra.networkName) {
        try {
          await infra.cleanup();
        } catch (error) {
          cleanupError ??= error;
        }
      }
    }
    try {
      if (c.lazyfs) {
        const postconditions = await c.lazyfs.cleanup(c.trial.durability);
        await c.event('lazyfs_final_cleanup', postconditions);
        c.lazyfs = null;
      }
    } catch (error) { cleanupError ??= error; }

    // 4. Clean LazyFS and verify it was removed.
    try {
      if (cleanupError) throw cleanupError;
      c.cleanupStatus = 'VERIFIED_CONTAINER_NETWORK_AND_MOUNT_REMOVED';
    } catch (error) {
      c.cleanupStatus = 'CLEANUP_FAILURE';
      c.result = { ...c.result, status: 'CLEANUP_FAILURE', cleanupErrorCode: safeErrorCode(error) };
    }
    c.result = { ...c.result, cleanupStatus: c.cleanupStatus, finishedAt: wallNow() };
    await writeFile(path.join(c.trialDir, 'result.json'), `${JSON.stringify(c.result, null, 2)}\n`, { flag: 'wx', mode: 0o600 }).catch(() => { });
    await c.event('cleanup_completed', { cleanupStatus: c.cleanupStatus, lazyfsFaultPostconditions: c.lazyfsFaultPostconditions }).catch(() => { });
    await c.ledger.close().catch(() => { });
    return c.result;
  }
}
