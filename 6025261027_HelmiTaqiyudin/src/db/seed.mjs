// Creates the schema and loads the deterministic seed.
// Usage: npm run db:seed   (reads .env.local, as written by `neon env pull` / `neon deploy`)
//    or: DATABASE_URL=postgres://... node db/seed.mjs
// Schema changes use Neon's direct (unpooled) connection when it is available; the pooled
// one goes through PgBouncer in transaction mode.
// db/seed.sql stays runnable with psql too (psql -f db/schema.sql -f db/seed.sql).
import { readFileSync } from "node:fs";
import pg from "pg";

const ROWS = 1000; // must match SEED_ROWS in lib/chain.ts
const url = process.env.DATABASE_URL_UNPOOLED ?? process.env.DATABASE_URL;
if (!url) {
  console.error("Neither DATABASE_URL_UNPOOLED nor DATABASE_URL is set");
  process.exit(1);
}
console.log(`Seeding ${new URL(url).hostname}`);

const read = (name) => readFileSync(new URL(name, import.meta.url), "utf8");
const seed = read("./seed.sql")
  .replace(/^\\set .*$/m, "")
  .replaceAll(":rows", String(ROWS));

const client = new pg.Client({ connectionString: url });
await client.connect();
try {
  await client.query("begin");
  await client.query(read("./schema.sql"));
  await client.query(seed);
  await client.query("commit");

  const tables = ["users", "orders", "order_items", "products", "sellers", "reviews"];
  for (const table of tables) {
    const { rows } = await client.query(`select count(*)::int as count from ${table}`);
    console.log(`${table.padEnd(12)} ${rows[0].count} rows`);
  }
} catch (error) {
  await client.query("rollback").catch(() => {});
  throw error;
} finally {
  await client.end();
}
