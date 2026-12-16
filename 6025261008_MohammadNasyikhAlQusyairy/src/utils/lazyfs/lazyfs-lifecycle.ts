import { stat } from 'node:fs/promises';
import { execFile, isCleanLazyfsExit, isMountpointAbsentExitCode, hasExited } from '@/utils/lazyfs/lazyfs-host.ts';
import { inventoryTree, isAllowedRedisPath } from '@/utils/lazyfs/lazyfs-inventory.ts';

export async function isMountAbsent(instrument: any) {
  try { await stat(instrument.mountDir); }
  catch (error) {
    if (error.code === 'ENOENT') return true;
    throw new Error(`Could not inspect LazyFS mount path: ${error.message}`, { cause: error });
  }
  try { await execFile('mountpoint', ['-q', instrument.mountDir]); return false; }
  catch (error) {
    if (isMountpointAbsentExitCode(error.code)) return true;
    throw new Error(`Could not verify LazyFS mount state: ${error.message}`, { cause: error });
  }
}

export async function waitForChildExit(instrument: any, timeoutMs: any, description: any) {
  if (!instrument.child) return null;
  const timeout = new Promise((resolve: any) => setTimeout(() => resolve(null), timeoutMs));
  const exit = await Promise.race([instrument.childExit, timeout]);
  if (!exit) throw new Error(`LazyFS process did not exit ${description} within ${timeoutMs} ms`);
  return exit;
}

export async function stopReader(instrument: any) {
  if (!instrument.reader || instrument.reader.exitCode !== null || instrument.reader.signalCode !== null) return;
  instrument.reader.kill('SIGTERM');
  let readerExit = await Promise.race([instrument.readerExit, new Promise((resolve: any) => setTimeout(() => resolve(null), 2_000))]);
  if (!readerExit) {
    instrument.reader.kill('SIGKILL');
    readerExit = await Promise.race([instrument.readerExit, new Promise((resolve: any) => setTimeout(() => resolve(null), 2_000))]);
    if (!readerExit) throw new Error('LazyFS completion FIFO reader could not be stopped');
  }
}

export async function unmountAndVerify(instrument: any, durability: any) {
  if (instrument.mounted) {
    await execFile('fusermount3', ['-u', instrument.mountDir]);
    instrument.mounted = false;
  }
  const exit = await waitForChildExit(instrument, 5_000, 'after unmount');
  await stopReader(instrument);
  const mountAbsent = await isMountAbsent(instrument);
  const processGone = !instrument.child || isCleanLazyfsExit(exit);
  const inventory = await inventoryTree(instrument.backingDir);
  const unexpected = inventory.filter((entry) => !isAllowedRedisPath(entry.path, durability));
  const backingMatches = durability === 'D0' ? inventory.length === 0 : true;
  const noUnexpectedFiles = unexpected.length === 0;
  if (!mountAbsent || !processGone || !backingMatches || !noUnexpectedFiles) {
    throw new Error(`LazyFS postconditions failed: ${JSON.stringify({ mountAbsent, processGone, processExitedCleanly: !instrument.child || isCleanLazyfsExit(exit), backingMatches, noUnexpectedFiles, unexpected, inventory, exit })}`);
  }
  return { mountAbsent, processGone, processExitedCleanly: !instrument.child || isCleanLazyfsExit(exit), backingMatches, noUnexpectedFiles, inventory, lazyfsExit: exit, shellStatus: exit?.signal === 'SIGABRT' ? 134 : exit?.code ?? null };
}

export async function cleanupLazyfs(instrument: any, durability: any) {
  if (instrument.mounted) return unmountAndVerify(instrument, durability);
  let terminationRequested = false;
  let forcedKill = false;
  let exit = instrument.exitInfo;
  if (instrument.child?.pid && !hasExited(exit) && instrument.child.exitCode === null && instrument.child.signalCode === null) {
    terminationRequested = true;
    instrument.child.kill('SIGTERM');
    exit = await Promise.race([instrument.childExit, new Promise((resolve: any) => setTimeout(() => resolve(null), 2_000))]);
    if (!exit) {
      forcedKill = true;
      instrument.child.kill('SIGKILL');
      exit = await Promise.race([instrument.childExit, new Promise((resolve: any) => setTimeout(() => resolve(null), 2_000))]);
    }
  }
  await stopReader(instrument);
  const mountAbsent = await isMountAbsent(instrument);
  const processGone = !instrument.child?.pid || hasExited(exit);
  const processExitedCleanly = !instrument.child?.pid || isCleanLazyfsExit(exit);
  const abnormalPriorExit = Boolean(instrument.child?.pid && !terminationRequested && !processExitedCleanly);
  if (!mountAbsent || !processGone || abnormalPriorExit) {
    throw new Error(`LazyFS emergency cleanup postconditions failed: ${JSON.stringify({ mountAbsent, processGone, processExitedCleanly, terminationRequested, forcedKill, lazyfsExit: exit })}`);
  }
  return { mountAbsent, processGone, processExitedCleanly, terminationRequested, forcedKill, lazyfsExit: exit };
}
