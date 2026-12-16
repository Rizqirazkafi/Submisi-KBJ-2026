import Docker from 'dockerode';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { PassThrough, Readable } from 'node:stream';
import { finished } from 'node:stream/promises';
import { REDIS_DIGEST_IMAGE, BLOCKED_DOCKER_NAMES } from '@/constants/docker.ts';
import type { DockerInstrumentOptions, RedisTreatment } from '@/types/index.ts';

const docker = new Docker();
const safeName = (value: string) => {
  if (!/^[a-z0-9][a-z0-9_.-]{2,50}$/.test(value) || BLOCKED_DOCKER_NAMES.has(value)) throw new Error(`Unsafe or protected Docker identity: ${value}`);
  return value;
};
const notFound = (error: any) => error?.statusCode === 404;

export class DockerInstrument {
  experimentId: string;
  trialId: string;
  durability: string;
  image: string;
  treatment: RedisTreatment;
  name: string;
  networkName: string | null;
  dataDir: string;
  configDir: string;
  configFile: string;
  replicaOf: { host: string; port: number } | null;
  ownsNetwork: boolean;
  containerId: string | null = null;
  port: number | null = null;

  constructor({ experimentId, trialId, runId, rootDir, dataDirOverride, containerSuffix = 'initial', durability = 'D0', image = REDIS_DIGEST_IMAGE, treatment = { save: [], appendonly: 'no' }, networkNameOverride = null, replicaOf = null }: DockerInstrumentOptions) {
    this.experimentId = experimentId;
    this.trialId = trialId;
    this.durability = durability;
    this.image = image;
    this.treatment = treatment;
    const stem = `dpop-${runId.slice(-12)}-${trialId}-${containerSuffix}`.toLowerCase();
    this.name = safeName(stem);
    this.networkName = networkNameOverride ? safeName(networkNameOverride) : safeName(stem.replace(/^dpop-/, 'dpop-net-'));
    this.dataDir = dataDirOverride ?? path.join(rootDir, 'trials', trialId, 'redis-data');
    this.configDir = path.join(rootDir, 'trials', trialId, 'infrastructure');
    this.configFile = path.join(this.configDir, `redis-${containerSuffix}.conf`);
    this.replicaOf = replicaOf;
    this.ownsNetwork = !networkNameOverride;
  }

  private async inspectNetwork() {
    if (!this.networkName) return null;
    try { return await docker.getNetwork(this.networkName).inspect(); }
    catch (error) { if (notFound(error)) return null; throw error; }
  }

  private async inspectOwnedContainer() {
    if (!this.containerId) throw new Error('No owned Redis container');
    const info = await docker.getContainer(this.containerId).inspect();
    const mounts = info.Mounts ?? [];
    const labels = info.Config?.Labels ?? {};
    if (info.Name.replace(/^\//, '') !== this.name || labels['dpop.experiment'] !== this.experimentId || labels['dpop.trial'] !== this.trialId || labels['dpop.role'] !== 'redis') throw new Error(`Refusing to operate on container without exact experiment ownership: ${this.containerId}`);
    if (info.Config?.Image !== this.image) throw new Error(`Container image mismatch: ${info.Config?.Image}`);
    if (!mounts.some((m: any) => m.Type === 'bind' && path.resolve(m.Source) === path.resolve(this.dataDir) && m.Destination === '/data')) throw new Error('Container data mount does not match this trial directory');
    if (!mounts.some((m: any) => m.Type === 'bind' && path.resolve(m.Source) === path.resolve(this.configFile) && m.Destination === '/run/redis.conf' && m.RW === false)) throw new Error('Container config mount does not match the read-only trial config');
    if (mounts.some((m: any) => m.Type === 'volume')) throw new Error('Named volumes are prohibited for experiment containers');
    return info;
  }

  async start() {
    if (this.image !== REDIS_DIGEST_IMAGE) throw new Error('Only the reviewed immutable Redis image digest is accepted');
    await mkdir(this.dataDir, { recursive: true, mode: 0o700 });
    await mkdir(this.configDir, { recursive: true, mode: 0o700 });
    await writeFile(this.configFile, this.renderConfig(), { flag: 'wx', mode: 0o600 });

    if (this.ownsNetwork) {
      if (await this.inspectNetwork()) throw new Error(`Network identity already exists; refusing reuse: ${this.networkName}`);
      await docker.createNetwork({ Name: this.networkName!, Labels: { 'dpop.experiment': this.experimentId, 'dpop.trial': this.trialId } });
    } else {
      const shared = await this.inspectNetwork();
      if (!shared || shared.Labels?.['dpop.experiment'] !== this.experimentId || shared.Labels?.['dpop.trial'] !== this.trialId) throw new Error('Shared Redis network is missing or not owned by this trial');
    }

    try {
      const container = await docker.createContainer({
        Image: this.image,
        Cmd: ['redis-server', '/run/redis.conf'],
        name: this.name,
        User: `${process.getuid?.() ?? 1000}:${process.getgid?.() ?? 1000}`,
        Labels: { 'dpop.experiment': this.experimentId, 'dpop.trial': this.trialId, 'dpop.role': 'redis' },
        ExposedPorts: { '6379/tcp': {} },
        HostConfig: {
          NetworkMode: this.networkName!,
          PortBindings: { '6379/tcp': [{ HostIp: '127.0.0.1', HostPort: '' }] },
          Binds: [`${this.dataDir}:/data`, `${this.configFile}:/run/redis.conf:ro`],
        },
      });
      this.containerId = container.id;
      await container.start();
      const inspected = await this.inspectOwnedContainer();
      const port = inspected.NetworkSettings.Ports?.['6379/tcp']?.[0];
      if (!port || port.HostIp !== '127.0.0.1') throw new Error('Redis port is not restricted to loopback');
      this.port = Number(port.HostPort);
      if (!Number.isInteger(this.port) || this.port < 1) throw new Error('Invalid published Redis port');
      return { containerId: this.containerId, name: this.name, port: this.port, dataDir: this.dataDir, image: this.image, networkName: this.networkName };
    } catch (error) {
      await this.cleanup().catch(() => {});
      throw error;
    }
  }

  renderConfig() {
    const lines = ['port 6379', 'bind 0.0.0.0', 'protected-mode no', 'dir /data'];
    const allowed = new Set(['appendonly', 'appendfsync', 'no-appendfsync-on-rewrite', 'auto-aof-rewrite-percentage', 'auto-aof-rewrite-min-size', 'aof-use-rdb-preamble']);
    if (!Array.isArray(this.treatment.save)) throw new Error(`Redis ${this.durability} save must be an array of snapshot rules`);
    if (!this.treatment.save.length) lines.push('save ""');
    else for (const rule of this.treatment.save) {
      if (typeof rule !== 'string' || !/^\d+\s+\d+$/.test(rule.trim())) throw new Error(`Invalid RDB save rule: ${rule}`);
      lines.push(`save ${rule.trim()}`);
    }
    for (const [key, value] of Object.entries(this.treatment)) {
      if (key === 'save') continue;
      if (!allowed.has(key) || (typeof value !== 'string' && typeof value !== 'number')) throw new Error(`Invalid Redis setting: ${key}`);
      const text = String(value);
      if (/[\r\n"\\]/.test(text)) throw new Error(`Unsafe Redis config value: ${key}`);
      lines.push(`${key} ${text}`);
    }
    if (this.treatment.appendonly === 'yes' && !['everysec', 'always'].includes(String(this.treatment.appendfsync))) throw new Error('AOF treatment requires appendfsync everysec or always');
    if (this.treatment.appendonly === 'no' && this.treatment.appendfsync !== undefined) throw new Error('appendfsync must not be set for no-AOF treatment');
    if (this.replicaOf) {
      if (!/^[a-z0-9][a-z0-9_.-]{2,50}$/.test(this.replicaOf.host) || this.replicaOf.port !== 6379) throw new Error('Invalid Redis replica target');
      lines.push(`replicaof ${this.replicaOf.host} ${this.replicaOf.port}`);
    }
    return `${lines.join('\n')}\n`;
  }

  async inspect() { return this.inspectOwnedContainer(); }

  async captureLogs(destination: string) {
    await this.inspectOwnedContainer();
    const framedLogs = await docker.getContainer(this.containerId!).logs({ stdout: true, stderr: true, follow: false, timestamps: false });
    const stdout = new PassThrough();
    const stderr = new PassThrough();
    const out: Buffer[] = [];
    const err: Buffer[] = [];
    stdout.on('data', (chunk: Buffer) => out.push(chunk));
    stderr.on('data', (chunk: Buffer) => err.push(chunk));
    const source = Readable.from([Buffer.from(framedLogs as any)]);

    // docker-modem.demuxStream() writes frames to the destination streams but
    // deliberately does not end them. Close both destinations when the
    // finite, non-following Docker log source ends; otherwise finished() waits
    // forever and TrialRunner never completes cleanup or advances its loop.
    source.once('end', () => {
      stdout.end();
      stderr.end();
    });
    source.once('error', (error) => {
      stdout.destroy(error);
      stderr.destroy(error);
    });

    (docker as any).modem.demuxStream(source, stdout, stderr);
    await Promise.all([finished(stdout), finished(stderr)]);
    await writeFile(destination, Buffer.concat([...out, ...err]), { flag: 'wx', mode: 0o600 });
  }

  async killForF1() {
    const before = await this.inspectOwnedContainer();
    if (before.State.Status !== 'running') throw new Error(`F1 target is not running: ${before.State.Status}`);
    await docker.getContainer(this.containerId!).kill({ signal: 'KILL' });
    const after = await this.inspectOwnedContainer();
    if (after.State.Running) throw new Error('Redis container is still running after SIGKILL');
    return { exitCode: after.State.ExitCode, finishedAt: after.State.FinishedAt };
  }

  async restart() {
    const before = await this.inspectOwnedContainer();
    if (before.State.Running) throw new Error('Refusing to restart a running experiment container');
    const container = docker.getContainer(this.containerId!);
    await container.start();
    const after = await this.inspectOwnedContainer();
    const port = after.NetworkSettings.Ports?.['6379/tcp']?.[0];
    if (!port || port.HostIp !== '127.0.0.1') throw new Error('Redis restart lost its loopback-only port mapping');
    this.port = Number(port.HostPort);
    if (!Number.isInteger(this.port) || this.port < 1) throw new Error('Redis restart returned an invalid host port');
    return { port: this.port, containerId: this.containerId };
  }

  async cleanup() {
    if (this.containerId) {
      const container = docker.getContainer(this.containerId);
      const value = await this.inspectOwnedContainer();
      if (value.State.Running) await container.stop({ t: 2 });
      await this.inspectOwnedContainer();
      await container.remove();
      try { await container.inspect(); throw new Error('Container still exists after exact-identity removal'); }
      catch (error) { if (!notFound(error)) throw error; }
      this.containerId = null;
    }
    if (this.networkName && this.ownsNetwork) {
      const network = await this.inspectNetwork();
      if (!network) throw new Error('Owned network disappeared before cleanup');
      if (network.Labels?.['dpop.experiment'] !== this.experimentId || network.Labels?.['dpop.trial'] !== this.trialId) throw new Error('Refusing to remove unowned Docker network');
      if (Object.keys(network.Containers ?? {}).length) throw new Error('Owned Docker network still has attached containers');
      await docker.getNetwork(this.networkName).remove();
      if (await this.inspectNetwork()) throw new Error('Network still exists after exact-identity removal');
      this.networkName = null;
    }
  }
}
