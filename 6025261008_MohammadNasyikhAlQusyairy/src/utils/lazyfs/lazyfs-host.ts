import { promisify } from 'node:util';
import { execFile as execFileCb } from 'node:child_process';
import { access, stat } from 'node:fs/promises';
import { constants as fsConstants } from 'node:fs';
import path from 'node:path';
import { LAZYFS_PATH } from '@/constants/lazyfs.ts';
const execFile = promisify(execFileCb);
export { execFile };

export function isCleanLazyfsExit(exit: any) {
  return Boolean(exit && exit.error == null && exit.code === 0 && exit.signal === null);
}

export function isMountpointAbsentExitCode(code: any) {
  return code === 32;
}

export function hasExited(exit: any) {
  return Boolean(exit && (exit.code !== null && exit.code !== undefined || exit.signal));
}

export function resolveLazyfsPaths() {
  const source = LAZYFS_PATH;
  return { source, binary: path.join(source, 'lazyfs', 'build', 'lazyfs') };
}

export function buildLazyfsMountArgs({ mountDir, configFile, backingDir }: any) {
  return [mountDir, '--config-path', configFile, '-o', 'modules=subdir', '-o', `subdir=${backingDir}`, '-o', 'allow_root', '-f', '-s'];
}

async function assertExecutable(file: any, label: any) {
  try {
    const metadata = await stat(file);
    if (!metadata.isFile()) throw new Error(`${label} is not a regular file: ${file}`);
    await access(file, fsConstants.X_OK);
  } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'EACCES') {
      throw new Error(`${label} is missing or not executable: ${file}. Build the pinned LazyFS checkout or set LAZYFS_SOURCE to its root directory.`, { cause: error });
    }
    throw error;
  }
}

export async function assertLazyfsHostPrerequisites(source: any, binary: any) {
  const sourceMetadata = await stat(source).catch((error: any) => {
    if (error.code === 'ENOENT' || error.code === 'EACCES') {
      throw new Error(`Pinned LazyFS source directory is unavailable: ${source}. Set LAZYFS_SOURCE to the checkout root.`, { cause: error });
    }
    throw error;
  });
  if (!sourceMetadata.isDirectory()) throw new Error(`LazyFS source path is not a directory: ${source}`);
  await assertExecutable(binary, 'LazyFS binary');
  await execFile('git', ['-C', source, 'rev-parse', '--show-toplevel']);
  await execFile('fusermount3', ['-V']);
  await execFile('mountpoint', ['--version']);
  await access('/dev/fuse', fsConstants.R_OK | fsConstants.W_OK).catch((error: any) => {
    throw new Error(`/dev/fuse is not accessible to the experiment user (${error.code ?? error.message}). Check the host FUSE device permissions.`, { cause: error });
  });
}
