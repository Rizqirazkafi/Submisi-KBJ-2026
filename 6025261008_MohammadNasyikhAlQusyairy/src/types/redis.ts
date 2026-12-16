export type RedisReply =
  | string
  | number
  | null
  | RedisReply[]
  | { [key: string]: RedisReply };

export type RedisReplyOptions = {
  host?: string;
  port: number;
  timeoutMs?: number;
};

export type RedisClient = {
  port: number;
  ping(): Promise<RedisReply>;
  get(key: string): Promise<RedisReply>;
  pttl(key: string): Promise<RedisReply>;
  pexpire(key: string, ttlMs: number): Promise<RedisReply>;
  pexpireAt(key: string, expiresAtMs: number): Promise<RedisReply>;
  pexpireTime(key: string): Promise<RedisReply>;
  setNxPx(key: string, value: string, ttlMs: number): Promise<RedisReply>;
  setNxPxAt(key: string, value: string, expiresAtMs: number): Promise<RedisReply>;
  del(key: string): Promise<RedisReply>;
  command(...args: (string | number)[]): Promise<RedisReply>;
  configGet(...keys: string[]): Promise<RedisReply>;
  info(section?: string): Promise<RedisReply>;
  close?(): void;
};

export type RedisReadClient = {
  ping?(): Promise<RedisReply>;
  get?(key: string): Promise<RedisReply>;
  pttl?(key: string): Promise<RedisReply>;
  info?(section?: string): Promise<RedisReply>;
  configGet?(...keys: string[]): Promise<RedisReply>;
  port?: number;
};

