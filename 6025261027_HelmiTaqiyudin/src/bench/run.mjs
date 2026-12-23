#!/usr/bin/env node
// TTFB measurement client. No dependencies beyond Node itself.
//
//   node bench/run.mjs --targets bench/targets.json --mode cold --samples 300 --network broadband
//
// Options
//   --targets  JSON file: [{ "label", "platform", "dbRegion", "url" }, ...]
//   --labels   comma list of target labels to include (default: all)
//   --mode     cold  new TCP + TLS 1.3 + HTTP/2 connection per sample, no session resumption
//              warm  one HTTP/2 connection per target, reused; its first request is a warm-up
//   --ns       query counts (default 0,1,2,3,4,6)
//   --samples  samples per (target, n) cell (default 300)
//   --page     q (non-streaming, default) or s (streaming)
//   --db       pass ?db=<mode> (only honoured by deployments with ALLOW_DB_OVERRIDE=1)
//   --network  free-text label stored with every row, e.g. broadband or mobile
//   --gap-ms   pause between requests (default 200)
//   --out      output directory (default results)
//   --family   4, 6 or auto (default auto). Pins the IP version for every target. The entry PoP
//              may depend on it: on the campus network, Cloudflare IPv4 entered at Singapore
//              53-71% of the time (Nov 4) and IPv6 about 90% (Nov 11). Vercel has no IPv6, so
//              only 4 is shared by all.
//   --warmup   requests per target on new connections before measuring, not saved (default 0).
//              Starts runtime instances after a deploy so fewer samples pay an instance start.
//   --quota    sin, warm or sin,warm. A sample counts toward --samples only if it entered near
//              (Cloudflare PoP SIN, Vercel edge sin1, always for a host with neither) and/or was
//              served by an instance that had already served a request. Every sample is still
//              saved, with counted: true or false, so nothing is dropped silently.
//   --max-attempts  per cell when --quota is on (default 4 x samples)
//
// Every block visits all (target, n) pairs that still need samples, in random order, so slow
// drifts in the network spread evenly over the cells. One JSON object per request goes to
// <out>/<run>.jsonl.

import { lookup } from "node:dns/promises";
import { mkdirSync, readFileSync, writeFileSync, appendFileSync } from "node:fs";
import http2 from "node:http2";
import path from "node:path";
import tls from "node:tls";

const args = parseArgs(process.argv.slice(2));
const mode = args.mode ?? "cold";
if (!["cold", "warm"].includes(mode)) fail(`--mode must be cold or warm, got ${mode}`);
const ns = (args.ns ?? "0,1,2,3,4,6").split(",").map(Number);
const samples = Number(args.samples ?? 300);
const page = args.page ?? "q";
const gapMs = Number(args["gap-ms"] ?? 200);
const outDir = args.out ?? "results";
const network = args.network ?? "unlabelled";
const family = args.family ?? "auto";
if (!["4", "6", "auto"].includes(family)) fail(`--family must be 4, 6 or auto, got ${family}`);
const warmupCount = Number(args.warmup ?? 0);
if (!Number.isInteger(warmupCount) || warmupCount < 0) fail("--warmup must be a whole number");
const quota = args.quota ? args.quota.split(",") : [];
if (!quota.every((q) => q === "sin" || q === "warm")) fail("--quota must be sin, warm or sin,warm");
const maxAttempts = Number(args["max-attempts"] ?? samples * 4);
const TIMEOUT_MS = 30_000;

if (!args.targets) fail("--targets is required");
let targets = JSON.parse(readFileSync(args.targets, "utf8"));
if (args.labels) {
  const wanted = new Set(args.labels.split(","));
  targets = targets.filter((t) => wanted.has(t.label));
}
if (targets.length === 0) fail("no targets selected");

const runId = `${new Date().toISOString().replace(/[:.]/g, "-")}-${mode}-${page}`;
mkdirSync(outDir, { recursive: true });
const outFile = path.join(outDir, `${runId}.jsonl`);

// Resolve each hostname once so DNS time never enters a sample.
for (const t of targets) {
  const url = new URL(t.url);
  t.host = url.hostname;
  t.port = Number(url.port || 443);
  t.origin = url.origin;
  try {
    const found = await lookup(t.host, family === "auto" ? {} : { family: Number(family) });
    t.ip = found.address;
    t.family = found.family;
  } catch {
    fail(`${t.label} (${t.host}) has no IPv${family} address. Use --family 4 or leave it out.`);
  }
}

writeFileSync(
  path.join(outDir, `${runId}.meta.json`),
  JSON.stringify(
    {
      runId,
      mode,
      page,
      ns,
      samples,
      network,
      db: args.db ?? null,
      family,
      warmup: warmupCount,
      quota,
      maxAttempts: quota.length ? maxAttempts : null,
      node: process.version,
      startedAt: new Date().toISOString(),
      targets: await Promise.all(targets.map(async (t) => ({ ...t, meta: await fetchMeta(t) }))),
    },
    null,
    2,
  ),
);

const warmSessions = new Map();
const pairs = targets.flatMap((target) => ns.map((n) => ({ target, n, counted: 0, attempts: 0 })));

console.log(`${runId}: ${pairs.length} cells x ${samples} samples -> ${outFile}`);
if (warmupCount > 0) {
  for (const target of targets) {
    for (let i = 0; i < warmupCount; i++) {
      await measureCold(target, 0);
      await sleep(gapMs);
    }
  }
  console.log(`warm-up: ${warmupCount} requests per target`);
}

const open = () => pairs.filter((p) => p.counted < samples && (quota.length === 0 || p.attempts < maxAttempts));
for (let block = 1; open().length > 0; block++) {
  for (const pair of shuffle(open())) {
    const { target, n } = pair;
    const row = mode === "cold" ? await measureCold(target, n) : await measureWarm(target, n);
    const counted = row.warmup ? false : passesQuota(row);
    pair.attempts++;
    if (counted || quota.length === 0) pair.counted++;
    appendFileSync(
      outFile,
      JSON.stringify({ runId, block, network, label: target.label, platform: target.platform, dbRegion: target.dbRegion, ipFamily: target.family, counted, ...row }) + "\n",
    );
    await sleep(gapMs);
  }
  const least = Math.min(...pairs.map((p) => p.counted));
  if (block % 10 === 0 || open().length === 0) console.log(`block ${block}: every cell has at least ${least}/${samples} counted samples`);
}
for (const p of pairs.filter((p) => p.counted < samples)) {
  console.log(`${p.target.label} n=${p.n}: only ${p.counted}/${samples} counted after ${p.attempts} attempts`);
}
for (const session of warmSessions.values()) session.close();

// ---------------------------------------------------------------------------

// Entered near: Cloudflare PoP SIN, Vercel edge sin1. A host with neither header (the VPS) has no
// separate entry point, so it always passes.
function enteredNear(row) {
  if (row.cfRay) return row.cfRay.endsWith("-SIN");
  if (row.vercelId) return row.vercelId.startsWith("sin1::");
  return true;
}

function passesQuota(row) {
  if (row.status !== 200 || row.error) return false;
  if (quota.includes("sin") && !enteredNear(row)) return false;
  if (quota.includes("warm") && !(row.server?.isolate?.requests > 1)) return false;
  return true;
}

function requestPath(n) {
  const query = args.db ? `?db=${encodeURIComponent(args.db)}` : "";
  return `/${page}/${n}${query}`;
}

function openTlsSocket(target) {
  return tls.connect({
    host: target.ip,
    port: target.port,
    servername: target.host,
    ALPNProtocols: ["h2"],
    minVersion: "TLSv1.3",
    maxVersion: "TLSv1.3",
  });
}

// Sends one GET on an open session. Times are performance.now() values.
function sendRequest(session, n) {
  return new Promise((resolve) => {
    const result = { sent: performance.now(), headersAt: null, firstByteAt: null, endAt: null, status: null, headers: {}, body: "", error: null };
    const req = session.request({
      ":method": "GET",
      ":path": requestPath(n),
      accept: "text/html",
      "cache-control": "no-cache",
      "user-agent": "edge-breakeven-bench/0.1",
    });
    const timer = setTimeout(() => req.close(http2.constants.NGHTTP2_CANCEL), TIMEOUT_MS);
    const chunks = [];
    req.on("response", (headers) => {
      result.headersAt = performance.now();
      result.status = headers[":status"];
      result.headers = headers;
    });
    req.on("data", (chunk) => {
      result.firstByteAt ??= performance.now();
      chunks.push(chunk);
    });
    req.on("end", () => {
      clearTimeout(timer);
      result.endAt = performance.now();
      result.body = Buffer.concat(chunks).toString("utf8");
      resolve(result);
    });
    req.on("error", (error) => {
      clearTimeout(timer);
      result.error = error.message;
      resolve(result);
    });
    req.end();
  });
}

async function measureCold(target, n) {
  const t0 = performance.now();
  let tcpAt = null;
  let tlsAt = null;
  const socket = openTlsSocket(target);
  socket.once("connect", () => (tcpAt = performance.now()));
  socket.once("secureConnect", () => (tlsAt = performance.now()));
  const session = http2.connect(target.origin, { createConnection: () => socket });
  session.on("error", () => {});
  const res = await sendRequest(session, n);
  const tlsInfo = { alpn: socket.alpnProtocol || null, tlsVersion: socket.getProtocol?.() ?? null, resumed: socket.isSessionReused() };
  session.destroy();
  return summarize(target, n, res, {
    connection: "new",
    tcpMs: rel(t0, tcpAt),
    tlsMs: rel(t0, tlsAt),
    // Measured from the start of the TCP handshake: includes k_c = 2 handshake round trips.
    ttfbHeadersMs: rel(t0, res.headersAt),
    ttfbMs: rel(t0, res.firstByteAt),
    totalMs: rel(t0, res.endAt),
    ...tlsInfo,
  });
}

async function measureWarm(target, n) {
  let session = warmSessions.get(target.label);
  let warmup = false;
  if (!session || session.closed || session.destroyed) {
    session = http2.connect(target.origin, { createConnection: () => openTlsSocket(target) });
    session.on("error", () => warmSessions.delete(target.label));
    session.on("close", () => warmSessions.delete(target.label));
    warmSessions.set(target.label, session);
    warmup = true;
  }
  const res = await sendRequest(session, n);
  return summarize(target, n, res, {
    connection: "reused",
    warmup,
    // Measured from sending the request: only the request round trip and server work remain.
    ttfbHeadersMs: rel(res.sent, res.headersAt),
    ttfbMs: rel(res.sent, res.firstByteAt),
    totalMs: rel(res.sent, res.endAt),
  });
}

function summarize(target, n, res, timings) {
  const h = res.headers;
  return {
    ts: new Date().toISOString(),
    n,
    ip: target.ip,
    status: res.status,
    error: res.error,
    bytes: Buffer.byteLength(res.body),
    ...timings,
    cfRay: h["cf-ray"] ?? null,
    cfPlacement: h["cf-placement"] ?? null,
    cfCacheStatus: h["cf-cache-status"] ?? null,
    vercelId: h["x-vercel-id"] ?? null,
    vercelCache: h["x-vercel-cache"] ?? null,
    servedBy: h["x-served-by"] ?? null,
    cacheControl: h["cache-control"] ?? null,
    server: parseServerTiming(res.body),
  };
}

function parseServerTiming(body) {
  const match = body.match(/id="bench-timing"[^>]*>([^<]*)<\/script>/);
  if (!match) return null;
  try {
    return JSON.parse(match[1]);
  } catch {
    return null;
  }
}

async function fetchMeta(target) {
  try {
    const res = await fetch(new URL("/meta", target.origin), { headers: { "cache-control": "no-cache" } });
    return { status: res.status, body: await res.json(), headers: Object.fromEntries(res.headers) };
  } catch (error) {
    return { error: error.message };
  }
}

function rel(from, to) {
  return to == null ? null : Math.round((to - from) * 100) / 100;
}

function shuffle(items) {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    if (!argv[i].startsWith("--")) fail(`unexpected argument ${argv[i]}`);
    out[argv[i].slice(2)] = argv[i + 1];
    i++;
  }
  return out;
}

function fail(message) {
  console.error(message);
  process.exit(1);
}
