import { spawn, type ChildProcess, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { promisify } from 'node:util';
import { execFile as execFileCb } from 'node:child_process';
import { mkdir, writeFile, open, readFile, symlink, unlink } from 'node:fs/promises';
import { createWriteStream } from 'node:fs';
import path from 'node:path';
import { tmpdir } from 'node:os';
import { LAZYFS_EXPECTED_COMMIT } from '@/constants/lazyfs.ts';
import {
  isMountpointAbsentExitCode,
  resolveLazyfsPaths, buildLazyfsMountArgs, assertLazyfsHostPrerequisites,
} from '@/utils/lazyfs/lazyfs-host.ts';
import { isMountAbsent, waitForChildExit, stopReader, unmountAndVerify, cleanupLazyfs } from '@/utils/lazyfs/lazyfs-lifecycle.ts';
import type { LazyFSCompletionWaiter, LazyFSExitInfo, LazyFSOptions } from '@/types/index.ts';

const execFile = promisify(execFileCb);
function tomlString(value: string) { return JSON.stringify(value); }

export class LazyFSInstrument {
  rootDir: string;
  source: string;
  binary: string;
  trialId: string;
  role: string;
  baseDir: string;
  backingDir: string;
  mountDir: string;
  infraDir: string;
  faultFifo: string;
  completedFifo: string;
  configFile: string;
  configAlias: string;
  logFile: string;
  stderrLog?: string;
  child: ChildProcessWithoutNullStreams | null;
  reader: ChildProcess | null;
  readerExit?: Promise<LazyFSExitInfo>;
  childExit?: Promise<LazyFSExitInfo>;
  mounted: boolean;
  completedBuffer: string;
  completionWaiter: LazyFSCompletionWaiter | null;
  exitInfo: LazyFSExitInfo | null;

  constructor({ rootDir, trialId, role = 'fault', source = resolveLazyfsPaths().source, binary = resolveLazyfsPaths().binary }: LazyFSOptions) {
    this.rootDir = rootDir;
    this.source = path.resolve(source);
    this.binary = path.resolve(binary);
    this.trialId = trialId;
    this.role = role;
    this.baseDir = path.join(rootDir, 'trials', trialId, 'lazyfs');
    this.backingDir = path.join(this.baseDir, 'backing');
    this.mountDir = path.join(this.baseDir, 'mnt');
    this.infraDir = path.join(rootDir, 'trials', trialId, 'infrastructure');
    this.faultFifo = path.join(this.infraDir, `lazyfs-${role}.faults.fifo`);
    this.completedFifo = path.join(this.infraDir, `lazyfs-${role}.completed.fifo`);
    this.configFile = path.join(this.infraDir, `lazyfs-${role}.toml`);
    this.configAlias = path.join(tmpdir(), `lazyfs-config-${process.pid}-${trialId}-${role}.toml`);
    this.logFile = path.join(rootDir, 'trials', trialId, `lazyfs-${role}.log`);
    this.child = null;
    this.reader = null;
    this.mounted = false;
    this.completedBuffer = '';
    this.completionWaiter = null;
    this.exitInfo = null;
  }

  async start() {
    await assertLazyfsHostPrerequisites(this.source, this.binary);
    const commit = (await execFile('git', ['-C', this.source, 'rev-parse', 'HEAD'])).stdout.trim();
    const changes = (await execFile('git', ['-C', this.source, 'status', '--porcelain=v1'])).stdout.trim();
    if (commit !== LAZYFS_EXPECTED_COMMIT || changes) throw new Error(`Pinned LazyFS checkout identity/cleanliness check failed (expected ${LAZYFS_EXPECTED_COMMIT}, got ${commit || 'unknown'}; working tree ${changes ? 'dirty' : 'clean'})`);
    await mkdir(this.backingDir, { recursive: true, mode: 0o700 });
    await mkdir(this.mountDir, { recursive: true, mode: 0o700 });
    await mkdir(this.infraDir, { recursive: true, mode: 0o700 });
    await execFile('mkfifo', ['-m', '600', this.faultFifo]);
    await execFile('mkfifo', ['-m', '600', this.completedFifo]);
    const config = [
      '[faults]',
      `fifo_path = ${tomlString(this.faultFifo)}`,
      `fifo_path_completed = ${tomlString(this.completedFifo)}`,
      '',
      '[cache]',
      'apply_eviction = false',
      '',
      '[cache.simple]',
      'custom_size = "4mb"',
      'blocks_per_page = 1',
      '',
      '[filesystem]',
      'log_all_operations = true',
      `logfile = ${tomlString(this.logFile)}`,
      '',
    ].join('\n');
    await writeFile(this.configFile, config, { flag: 'wx', mode: 0o600 });
    await symlink(this.configFile, this.configAlias);

    this.reader = spawn('cat', [this.completedFifo], { stdio: ['ignore', 'pipe', 'ignore'] });
    this.reader.stdout.setEncoding('utf8');
    this.reader.stdout?.on('data', (chunk: Buffer) => this.onCompletionData(chunk.toString('utf8')));
    this.readerExit = new Promise<LazyFSExitInfo>((resolve) => this.reader?.once('exit', (code, signal) => resolve({ code, signal })));
    const stdout = createWriteStream(path.join(this.infraDir, `lazyfs-${this.role}.stdout.log`), { flags: 'wx', mode: 0o600 });
    const stderr = createWriteStream(path.join(this.infraDir, `lazyfs-${this.role}.stderr.log`), { flags: 'wx', mode: 0o600 });
    this.stderrLog = path.join(this.infraDir, `lazyfs-${this.role}.stderr.log`);
    this.child = spawn(this.binary, buildLazyfsMountArgs({
      mountDir: this.mountDir,
      configFile: this.configAlias,
      backingDir: this.backingDir,
    }), { cwd: path.join(this.source, 'lazyfs'), stdio: ['ignore', 'pipe', 'pipe'] });
    this.child.stdout.pipe(stdout);
    this.child.stderr.pipe(stderr);
    this.childExit = new Promise<LazyFSExitInfo>((resolve) => {
      this.child?.once('error', (error) => {
        this.exitInfo = { code: null, signal: null, pid: this.child.pid ?? null, error: error.message };
        resolve(this.exitInfo);
      });
      this.child?.once('exit', (code, signal) => {
        this.exitInfo = { code, signal, pid: this.child.pid };
        resolve(this.exitInfo);
      });
    });
    try {
      await this.waitMounted(10_000);
      this.mounted = true;
    } catch (error) {
      await unlink(this.configAlias).catch(() => {});
      this.mounted = !(await this.isMountAbsent());
      const stderr = await readFile(this.stderrLog, 'utf8').catch(() => '');
      const detail = stderr.trim() ? `\nLazyFS stderr:\n${stderr.trim().slice(-6000)}` : '';
      throw new Error(`${error.message}${detail}`, { cause: error });
    }
    await unlink(this.configAlias).catch(() => {});
    return { source: this.source, binary: this.binary, commit, mountDir: this.mountDir, backingDir: this.backingDir, configFile: this.configFile, faultFifo: this.faultFifo, completedFifo: this.completedFifo, pid: this.child.pid, cache: { schema: 'simple', size: '4mb', eviction: false } };
  }

  onCompletionData(chunk: string) {
    this.completedBuffer += chunk;
    const lines = this.completedBuffer.split('\n');
    this.completedBuffer = lines.pop() ?? '';
    for (const line of lines) {
      if (this.completionWaiter && line.trim() === this.completionWaiter.expected) {
        const waiter = this.completionWaiter;
        this.completionWaiter = null;
        clearTimeout(waiter.timer);
        waiter.resolve(line.trim());
      }
    }
  }

  async waitMounted(timeoutMs: number) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (this.exitInfo || this.child.exitCode !== null || this.child.signalCode) throw new Error(`LazyFS exited before mount: ${JSON.stringify(this.exitInfo)}`);
      try {
        await execFile('mountpoint', ['-q', this.mountDir]);
        return;
      } catch (error) {
        if (!isMountpointAbsentExitCode(error.code)) {
          throw new Error(`Could not verify LazyFS mount readiness: ${error.message}`, { cause: error });
        }
      }
      await new Promise<void>((resolve) => setTimeout(resolve, 40));
    }
    throw new Error('LazyFS mount readiness timed out');
  }

  async clearCache(timeoutMs: number = 10_000): Promise<string> {
    if (!this.mounted || !this.child || this.child.exitCode !== null) throw new Error('LazyFS is not mounted and running');
    const completed = new Promise<string>((resolve, reject) => {
      const timer = setTimeout(() => {
        if (this.completionWaiter?.timer === timer) this.completionWaiter = null;
        reject(new Error('LazyFS clear-cache completion timed out'));
      }, timeoutMs);
      this.completionWaiter = { expected: 'finished::clear-cache', resolve, reject, timer };
    });
    const fifo = await open(this.faultFifo, 'w');
    try { await fifo.writeFile('lazyfs::clear-cache\n'); } finally { await fifo.close(); }
    return completed;
  }

  async waitForChildExit(timeoutMs: number, description: string) {
    return waitForChildExit(this, timeoutMs, description);
  }

  async stopReader() {
    return stopReader(this);
  }

  async unmountAndVerify(durability: string) {
    return unmountAndVerify(this, durability);
  }

  async isMountAbsent() {
    return isMountAbsent(this);
  }

  async cleanup(durability: string) {
    return cleanupLazyfs(this, durability);
  }
}
