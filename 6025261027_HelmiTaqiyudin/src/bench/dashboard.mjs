#!/usr/bin/env node
// Local dashboard for the TTFB client. No dependencies beyond Node itself.
//
//   npm run dashboard        then open http://127.0.0.1:4173
//
// It starts bench/run.mjs and charts the files in results/. It stays on this machine on purpose:
// a browser cannot force a new TCP + TLS connection per sample or lock HTTP/2 and TLS 1.3, and a
// page added to the test app would change the bundle being measured.

import { spawn } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const PORT = Number(process.env.PORT ?? 4173);
const benchDir = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.dirname(benchDir);
const resultsDir = path.join(rootDir, "results");
const targetsFile = path.join(benchDir, "targets.json");
const MAX_LOG_LINES = 40;

let job = null;
let lastJob = null;

function readTargets() {
  if (!existsSync(targetsFile)) return [];
  return JSON.parse(readFileSync(targetsFile, "utf8"));
}

function listRuns() {
  if (!existsSync(resultsDir)) return [];
  return readdirSync(resultsDir)
    .filter((name) => name.endsWith(".meta.json"))
    .map((name) => JSON.parse(readFileSync(path.join(resultsDir, name), "utf8")))
    .map(({ runId, mode, page, ns, samples, network, db, startedAt, family, warmup, quota }) => ({ runId, mode, page, ns, samples, network, db, startedAt, family: family ?? "auto", warmup: warmup ?? 0, quota: quota ?? [] }))
    .sort((a, b) => b.startedAt.localeCompare(a.startedAt));
}

function readRows(runId) {
  const file = path.join(resultsDir, `${runId}.jsonl`);
  if (!existsSync(file)) return [];
  const rows = [];
  for (const line of readFileSync(file, "utf8").split("\n")) {
    // The last line can be half written while a run is going.
    try {
      if (line) rows.push(JSON.parse(line));
    } catch {}
  }
  return rows.map((r) => ({
    label: r.label,
    platform: r.platform,
    dbRegion: r.dbRegion,
    n: r.n,
    status: r.status,
    error: r.error,
    warmup: r.warmup ?? false,
    ipFamily: r.ipFamily ?? (r.ip ? (r.ip.includes(":") ? 6 : 4) : null),
    counted: r.counted ?? null,
    ttfbMs: r.ttfbMs,
    tcpMs: r.tcpMs ?? null,
    tlsMs: r.tlsMs ?? null,
    pop: r.cfRay ? r.cfRay.split("-").pop() : null,
    // x-vercel-id reads "<edge>::<function region>::<id>"; the first part is where the request entered.
    vercelEdge: r.vercelId ? r.vercelId.split("::")[0] : null,
    dataMs: r.server?.dataMs ?? null,
    isolateRequests: r.server?.isolate?.requests ?? null,
  }));
}

// Everything here ends up as an argument to bench/run.mjs, so only known shapes pass.
function runArgs(body) {
  const known = new Set(readTargets().map((t) => t.label));
  const labels = Array.isArray(body.labels) ? body.labels : [];
  if (labels.length === 0 || !labels.every((l) => known.has(l))) throw new Error("Pick at least one target");
  if (!["cold", "warm"].includes(body.mode)) throw new Error("Mode must be cold or warm");
  if (!/^[0-6](,[0-6])*$/.test(body.ns ?? "")) throw new Error("Query counts must look like 0,1,2,3");
  const samples = Number(body.samples);
  if (!Number.isInteger(samples) || samples < 1 || samples > 1000) throw new Error("Samples must be 1 to 1000");
  if (!/^[\w-]{1,32}$/.test(body.network ?? "")) throw new Error("Network label must be one word, like broadband");
  if (!["auto", "4", "6"].includes(body.family)) throw new Error("IP version must be auto, 4 or 6");
  const warmup = Number(body.warmup);
  if (!Number.isInteger(warmup) || warmup < 0 || warmup > 50) throw new Error("Warm-up must be 0 to 50 requests");
  const quota = Array.isArray(body.quota) ? body.quota : [];
  if (!quota.every((q) => q === "sin" || q === "warm")) throw new Error("Quota must be sin and/or warm");
  return [
    path.join(benchDir, "run.mjs"),
    "--targets", targetsFile,
    "--labels", labels.join(","),
    "--mode", body.mode,
    "--ns", body.ns,
    "--samples", String(samples),
    "--network", body.network,
    "--family", body.family,
    "--warmup", String(warmup),
    ...(quota.length ? ["--quota", quota.join(",")] : []),
    "--out", resultsDir,
  ];
}

function startRun(body) {
  if (job) throw new Error("A run is already going");
  const child = spawn(process.execPath, runArgs(body), { cwd: rootDir });
  const current = { child, runId: null, log: [], exitCode: null };
  const onOutput = (chunk) => {
    for (const line of chunk.toString().split("\n").filter(Boolean)) {
      current.runId ??= line.match(/^(\S+): \d+ cells/)?.[1] ?? null;
      current.log.push(line);
    }
    current.log.splice(0, Math.max(0, current.log.length - MAX_LOG_LINES));
  };
  child.stdout.on("data", onOutput);
  child.stderr.on("data", onOutput);
  child.on("close", (code) => {
    current.exitCode = code;
    lastJob = current;
    job = null;
  });
  job = current;
}

function status() {
  const current = job ?? lastJob;
  return { running: Boolean(job), runId: current?.runId ?? null, log: current?.log ?? [], exitCode: current?.exitCode ?? null };
}

function send(res, code, body, type = "application/json") {
  res.writeHead(code, { "content-type": type, "cache-control": "no-store" });
  res.end(type === "application/json" ? JSON.stringify(body) : body);
}

async function readJson(req) {
  let raw = "";
  for await (const chunk of req) raw += chunk;
  return JSON.parse(raw);
}

const server = http.createServer(async (req, res) => {
  // Other sites can reach 127.0.0.1 from a browser; these two checks keep them from starting runs.
  const allowedHosts = [`127.0.0.1:${PORT}`, `localhost:${PORT}`];
  if (!allowedHosts.includes(req.headers.host)) return send(res, 403, { error: "Forbidden" });
  if (req.method === "POST" && req.headers["content-type"] !== "application/json") return send(res, 415, { error: "JSON only" });

  const { pathname } = new URL(req.url, "http://localhost");
  try {
    if (req.method === "GET" && pathname === "/") {
      return send(res, 200, readFileSync(path.join(benchDir, "dashboard.html")), "text/html; charset=utf-8");
    }
    if (req.method === "GET" && pathname === "/api/targets") return send(res, 200, readTargets());
    if (req.method === "GET" && pathname === "/api/runs") return send(res, 200, listRuns());
    if (req.method === "GET" && pathname === "/api/status") return send(res, 200, status());
    const rowsMatch = pathname.match(/^\/api\/runs\/([\w-]+)$/);
    if (req.method === "GET" && rowsMatch) return send(res, 200, readRows(rowsMatch[1]));
    if (req.method === "POST" && pathname === "/api/run") {
      startRun(await readJson(req));
      return send(res, 202, status());
    }
    if (req.method === "POST" && pathname === "/api/stop") {
      job?.child.kill();
      return send(res, 202, status());
    }
    send(res, 404, { error: "Not found" });
  } catch (error) {
    send(res, 400, { error: error.message });
  }
});

server.listen(PORT, "127.0.0.1", () => console.log(`Dashboard: http://127.0.0.1:${PORT}`));
