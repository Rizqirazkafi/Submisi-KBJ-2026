import { createClient, type RedisClientType } from 'redis';
import type { RedisReply, RedisReplyOptions } from '@/types/index.ts';

/** Thin node-redis adapter. A single connection is reused for each trial. */
export class RedisInstrument {
  host: string;
  port: number;
  timeoutMs: number;
  private client: RedisClientType;
  private connecting: Promise<void> | null = null;

  constructor({ host = '127.0.0.1', port, timeoutMs = 2_000 }: RedisReplyOptions) {
    this.host = host;
    this.port = port;
    this.timeoutMs = timeoutMs;
    this.client = this.createClient() as RedisClientType;
  }

  private createClient() {
    const client = createClient({
      RESP: 2,
      socket: {
        host: this.host,
        port: this.port,
        connectTimeout: this.timeoutMs,
        reconnectStrategy: false,
      },
      disableOfflineQueue: true,
    });
    // A Redis process crash is an expected experimental fault; command-level
    // failures are handled by the caller, while this listener prevents an
    // unhandled EventEmitter error from terminating the experiment process.
    client.on('error', (_error: Error) => {});
    return client;
  }

  /** Replace the socket client after Docker republishes Redis on a new host port. */
  async reconnect(port: number): Promise<void> {
    if (!Number.isInteger(port) || port < 1 || port > 65_535) {
      throw new Error(`Invalid Redis reconnect port: ${port}`);
    }

    // Do not leave an in-flight connect attempt attached to the old endpoint.
    if (this.connecting) await this.connecting.catch((_error: unknown): void => {});
    if (this.client.isOpen) this.client.destroy();

    this.port = port;
    this.connecting = null;
    this.client = this.createClient() as RedisClientType;
  }

  private async ensureConnected() {
    if (this.client.isReady) return;
    if (!this.connecting) {
      this.connecting = this.client.connect().then((): void => undefined).finally(() => {
        this.connecting = null;
      });
    }
    await this.connecting;
  }

  async command(...args: (string | number)[]): Promise<RedisReply> {
    await this.ensureConnected();
    return await this.client.sendCommand(args.map(String), { signal: AbortSignal.timeout(this.timeoutMs) } as any) as RedisReply;
  }

  async ping() { return this.command('PING'); }
  async setNxPx(key: string, value: string, ttlMs: number) { return this.command('SET', key, value, 'NX', 'PX', ttlMs); }
  async setNxPxAt(key: string, value: string, expiresAtMs: number) { return this.command('SET', key, value, 'NX', 'PXAT', expiresAtMs); }
  async get(key: string) { return this.command('GET', key); }
  async pttl(key: string) { return this.command('PTTL', key); }
  async pexpire(key: string, ttlMs: number) { return this.command('PEXPIRE', key, ttlMs); }
  async pexpireAt(key: string, expiresAtMs: number) { return this.command('PEXPIREAT', key, expiresAtMs); }
  async pexpireTime(key: string) { return this.command('PEXPIRETIME', key); }

  async timeMs() {
    const time = await this.command('TIME');
    if (!Array.isArray(time) || time.length < 2) throw new Error('Redis TIME returned invalid data');
    const [seconds, microseconds] = time;
    return Number(seconds) * 1_000 + Math.floor(Number(microseconds) / 1_000);
  }

  async pttlAndTime(key: string) {
    const reply = await this.command('EVAL', "local t=redis.call('TIME'); local p=redis.call('PTTL',KEYS[1]); return {t[1],t[2],p}", 1, key);
    if (!Array.isArray(reply) || reply.length < 3) throw new Error('Redis PTTL/TIME returned invalid data');
    const [seconds, microseconds, ttlMs] = reply;
    const sampledAtMs = Number(seconds) * 1_000 + Math.floor(Number(microseconds) / 1_000);
    return { sampledAtMs, ttlMs: Number(ttlMs), expiresAtMs: sampledAtMs + Number(ttlMs) };
  }

  async del(key: string) { return this.command('DEL', key); }
  async info(section = 'server') { return this.command('INFO', section); }
  async configGet(...keys: string[]) { return this.command('CONFIG', 'GET', ...keys); }

  close() {
    if (this.client.isOpen) this.client.destroy();
  }
}
