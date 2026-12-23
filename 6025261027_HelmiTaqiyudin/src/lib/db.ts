import { neon } from "@neondatabase/serverless";
import { Client, Pool } from "pg";

// How the app reaches Postgres. Chosen per deployment through DB_MODE:
//   pool       long-lived pg Pool (VPS, Vercel)          -> C ~ 0 once warm
//   tcp        new pg connection per request              -> C = k_d round trips to the DB
//   neon-http  Neon serverless driver over HTTPS fetch    -> no separate connect step
//   hyperdrive pg through a Cloudflare Hyperdrive binding -> pool lives next to the DB
//   hyperdrive-cached  same, through a second binding with query caching on (case K3)
export const DB_MODES = ["pool", "tcp", "neon-http", "hyperdrive", "hyperdrive-cached"] as const;
export type DbMode = (typeof DB_MODES)[number];

const HYPERDRIVE_BINDINGS = { hyperdrive: "HYPERDRIVE", "hyperdrive-cached": "HYPERDRIVE_CACHED" } as const;

export type Row = Record<string, unknown>;

export interface Conn {
  query(text: string, params: unknown[]): Promise<Row[]>;
  release(): void;
}

function isDbMode(value: string): value is DbMode {
  return (DB_MODES as readonly string[]).includes(value);
}

// The deployment's DB_MODE, unless ALLOW_DB_OVERRIDE=1 lets ?db= pick another one.
// The override lets one edge deployment serve every connection mode of sub-experiment S1.
export function resolveDbMode(override?: string): DbMode {
  if (override && process.env.ALLOW_DB_OVERRIDE === "1") {
    if (isDbMode(override)) return override;
    throw new Error(`Unknown ?db="${override}", expected one of ${DB_MODES.join(", ")}`);
  }
  const mode = process.env.DB_MODE ?? "pool";
  if (isDbMode(mode)) return mode;
  throw new Error(`Unknown DB_MODE "${mode}", expected one of ${DB_MODES.join(", ")}`);
}

function databaseUrl(): string {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set");
  return url;
}

let pool: Pool | undefined;

function wrapClient(client: { query: Client["query"] }, release: () => void): Conn {
  return {
    async query(text, params) {
      const result = await client.query(text, params);
      return result.rows;
    },
    release,
  };
}

const onWorkers = typeof navigator !== "undefined" && navigator.userAgent === "Cloudflare-Workers";

// Closing never blocks the response, so the Terminate round trip stays out of the measured
// TTFB. On Workers the close must be handed to waitUntil, or the runtime tears the socket
// down mid-close once the response is sent.
// The 'error' listener matters on Workers: once a TLS socket closes, pg-cloudflare's read loop
// emits "This socket has been closed", which becomes an unhandled rejection without a listener.
function closeLater(client: Client): () => void {
  return () => {
    client.on("error", () => {});
    const closing = client.end().catch(() => {});
    if (!onWorkers) return;
    import("@opennextjs/cloudflare")
      .then(({ getCloudflareContext }) => getCloudflareContext().ctx.waitUntil(closing))
      .catch(() => {});
  };
}

async function hyperdriveConnectionString(binding: string): Promise<string> {
  const { getCloudflareContext } = await import("@opennextjs/cloudflare");
  const env = getCloudflareContext().env as unknown as Record<string, { connectionString: string } | undefined>;
  const hyperdrive = env[binding];
  if (!hyperdrive) throw new Error(`No ${binding} Hyperdrive binding is configured`);
  return hyperdrive.connectionString;
}

export async function openConnection(mode: DbMode): Promise<Conn> {
  switch (mode) {
    case "pool": {
      if (!pool) {
        pool = new Pool({ connectionString: databaseUrl(), max: 5 });
        // On Vercel Fluid compute, let the platform drain idle clients before an instance suspends.
        if (process.env.VERCEL) {
          const { attachDatabasePool } = await import("@vercel/functions");
          attachDatabasePool(pool);
        }
      }
      const client = await pool.connect();
      return wrapClient(client, () => client.release());
    }
    case "tcp": {
      const client = new Client({ connectionString: databaseUrl() });
      await client.connect();
      return wrapClient(client, closeLater(client));
    }
    case "hyperdrive":
    case "hyperdrive-cached": {
      const client = new Client({ connectionString: await hyperdriveConnectionString(HYPERDRIVE_BINDINGS[mode]) });
      await client.connect();
      return wrapClient(client, closeLater(client));
    }
    case "neon-http": {
      const sql = neon(databaseUrl());
      return {
        async query(text, params) {
          return (await sql.query(text, params)) as Row[];
        },
        release() {},
      };
    }
  }
}
