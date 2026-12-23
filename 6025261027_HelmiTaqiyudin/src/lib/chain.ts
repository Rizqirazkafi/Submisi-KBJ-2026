import { type DbMode, openConnection } from "./db";

// Rows per table in db/seed.sql. Start ids are drawn from 1..SEED_ROWS.
export const SEED_ROWS = 1000;
export const MAX_QUERIES = 6;

// Each query reads the id produced by the one before it, so the n queries cannot be
// batched or run in parallel. Every lookup is by primary key; labels are fixed width so
// the HTML has the same size for every n.
export const SLOTS = [
  { name: "user", width: 11, sql: "select last_order_id as next, name as label from users where id = $1" },
  { name: "order", width: 12, sql: "select last_item_id as next, label from orders where id = $1" },
  { name: "item", width: 11, sql: "select product_id as next, label from order_items where id = $1" },
  { name: "product", width: 14, sql: "select seller_id as next, name as label from products where id = $1" },
  { name: "seller", width: 13, sql: "select top_review_id as next, name as label from sellers where id = $1" },
  { name: "review", width: 200, sql: "select id as next, body as label from reviews where id = $1" },
] as const;

export interface Timing {
  platform: string;
  dbRegion: string;
  dbMode: string;
  n: number;
  startId: number;
  connectMs: number;
  queryMs: number[];
  dataMs: number;
  isolate: IsolateInfo;
}

// Which runtime instance (Workers isolate, Vercel instance, Node process) served the request.
// requests = 1 means this request paid the instance start, so analysis can separate cold-start
// samples from warm ones. Set lazily: Workers forbid random values at global scope and freeze
// the clock there.
export interface IsolateInfo {
  id: string;
  requests: number;
  ageMs: number;
}

export interface ChainResult {
  labels: string[];
  timing: Timing;
}

const round = (ms: number) => Math.round(ms * 100) / 100;

let isolateId: string | undefined;
let isolateStartedAt = 0;
let isolateRequests = 0;

function countRequest(): IsolateInfo {
  if (!isolateId) {
    isolateId = crypto.randomUUID().slice(0, 8);
    isolateStartedAt = Date.now();
  }
  isolateRequests += 1;
  return { id: isolateId, requests: isolateRequests, ageMs: Date.now() - isolateStartedAt };
}

export function parseN(raw: string): number | null {
  if (!/^\d+$/.test(raw)) return null;
  const n = Number(raw);
  return n <= MAX_QUERIES ? n : null;
}

export function pickStartId(raw: string | undefined): number {
  const id = Number(raw);
  if (Number.isInteger(id) && id >= 1 && id <= SEED_ROWS) return id;
  return 1 + Math.floor(Math.random() * SEED_ROWS);
}

export function placeholder(slot: number): string {
  return "-".repeat(SLOTS[slot].width);
}

export async function runChain(n: number, startId: number, mode: DbMode): Promise<ChainResult> {
  const started = performance.now();
  const isolate = countRequest();
  const labels = SLOTS.map((_, i) => placeholder(i));
  const queryMs: number[] = [];
  let connectMs = 0;

  // The model only charges the connection overhead C when n >= 1.
  if (n > 0) {
    const t0 = performance.now();
    const conn = await openConnection(mode);
    connectMs = performance.now() - t0;
    try {
      let id = startId;
      for (let i = 0; i < n; i++) {
        const tq = performance.now();
        const [row] = await conn.query(SLOTS[i].sql, [id]);
        queryMs.push(round(performance.now() - tq));
        if (!row) throw new Error(`No ${SLOTS[i].name} row with id ${id}`);
        labels[i] = String(row.label);
        id = Number(row.next);
      }
    } finally {
      conn.release();
    }
  }

  return {
    labels,
    timing: {
      platform: process.env.PLATFORM ?? "unknown",
      dbRegion: process.env.DB_REGION ?? "unknown",
      dbMode: mode,
      n,
      startId,
      connectMs: round(connectMs),
      queryMs,
      dataMs: round(performance.now() - started),
      isolate,
    },
  };
}
