#!/usr/bin/env node
// Analysis behind Section V of the paper. No dependencies beyond Node itself.
//
//   node bench/analyse.mjs results/main/2026-11-17T16-16-44-737Z-cold-q.jsonl
//
// Options
//   --warm-only   leave out requests served by a newly started runtime instance
//                 (server.isolate.requests = 1)
//   --sin-only    keep only requests that entered at Singapore (Cloudflare SIN, Vercel sin1)
//   --resamples   bootstrap resamples (default 2000)
//   --seed        seed for the bootstrap, so a rerun gives the same intervals (default 1)
//
// Prints, per run: row counts, entry PoP and new-instance share per target, the handshake split
// at n = 0 (new connections only), the median TTFB of every cell, and for Edge against each
// other setup: n* where the median curves cross, its 95% bootstrap interval (requests resampled
// within each cell), n* and D_E - D_Y from a straight-line fit of the medians, and the crossing
// of the 95th percentiles.
import { readFileSync } from "node:fs";

const args = process.argv.slice(2);
const file = args.find((a) => !a.startsWith("--"));
const opt = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : fallback;
};
if (!file) {
  console.error("usage: node bench/analyse.mjs <run.jsonl> [--warm-only] [--sin-only] [--resamples N] [--seed N]");
  process.exit(1);
}
const warmOnly = args.includes("--warm-only");
const sinOnly = args.includes("--sin-only");
const resamples = Number(opt("resamples", 2000));
let seed = Number(opt("seed", 1)) >>> 0;

// mulberry32: small seeded generator, enough for resampling.
function random() {
  seed = (seed + 0x6d2b79f5) >>> 0;
  let t = seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

const SETUPS = { E: "Edge", P: "Edge near DB", R: "Function", O: "VPS" };
const REGIONS = { sg: "Singapore", us: "US East" };
const name = (label) => `${SETUPS[label[0]] ?? label} (${REGIONS[label.slice(2)] ?? label.slice(2)})`;

const quantile = (values, p) => {
  const s = [...values].sort((a, b) => a - b);
  const i = (s.length - 1) * p;
  const lo = Math.floor(i);
  return s[lo] + (s[Math.ceil(i)] - s[lo]) * (i - lo);
};
const median = (values) => quantile(values, 0.5);
const fmt = (v, digits = 0) => (v == null || Number.isNaN(v) ? "-" : v.toFixed(digits));

const lines = readFileSync(file, "utf8").trim().split("\n").map((l) => JSON.parse(l));
const warmups = lines.filter((r) => r.warmup);
const measured = lines.filter((r) => !r.warmup);
const ok = measured.filter((r) => r.counted !== false && r.status === 200 && !r.error && r.ttfbMs != null);
const entry = (r) => (r.cfRay ? r.cfRay.split("-").pop() : r.vercelId ? r.vercelId.split("::")[0] : "direct");
const enteredNear = (r) => (r.cfRay ? r.cfRay.endsWith("-SIN") : r.vercelId ? r.vercelId.startsWith("sin1") : true);
const newInstance = (r) => r.server?.isolate?.requests === 1;

console.log(`${file}`);
console.log(`rows ${lines.length}: ${ok.length} measured, ${measured.length - ok.length} failed, ${warmups.length} warm-ups`);

const labels = [...new Set(ok.map((r) => r.label))].sort();
const ns = [...new Set(ok.map((r) => r.n))].sort((a, b) => a - b);

console.log("\nEntry PoP, new runtime instances, spread at n = 0 (IQR / median)");
for (const l of labels) {
  const rs = ok.filter((r) => r.label === l);
  const counts = {};
  for (const r of rs) counts[entry(r)] = (counts[entry(r)] ?? 0) + 1;
  const pops = Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${Math.round((100 * v) / rs.length)}%`).join(", ");
  const n0 = rs.filter((r) => r.n === 0).map((r) => r.ttfbMs);
  const spread = (quantile(n0, 0.75) - quantile(n0, 0.25)) / median(n0);
  const fresh = (100 * rs.filter(newInstance).length) / rs.length;
  console.log(`  ${name(l).padEnd(26)} ${pops.padEnd(22)} new instance ${fmt(fresh).padStart(3)}%   spread ${fmt(spread, 2)}`);
}

const rows = ok.filter((r) => (!warmOnly || !newInstance(r)) && (!sinOnly || enteredNear(r)));
console.log(`\nFilters: ${warmOnly ? "warm instances only" : "all instances"}, ${sinOnly ? "Singapore entry only" : "all entries"} -> ${rows.length} rows`);

if (rows.some((r) => r.tcpMs != null)) {
  console.log("\nHandshake steps, median ms: TCP, TLS alone, request (first byte after TLS) at n = 0");
  console.log("  request is shown for all instances and for warm instances only");
  for (const l of labels) {
    const rs = rows.filter((r) => r.label === l && r.tcpMs != null);
    if (!rs.length) continue;
    const n0 = rs.filter((r) => r.n === 0);
    const req = (set) => (set.length ? median(set.map((r) => r.ttfbMs - r.tlsMs)) : null);
    console.log(`  ${name(l).padEnd(26)} TCP ${fmt(median(rs.map((r) => r.tcpMs))).padStart(4)}  TLS ${fmt(median(rs.map((r) => r.tlsMs - r.tcpMs))).padStart(4)}  request ${fmt(req(n0)).padStart(4)} / ${fmt(req(n0.filter((r) => !newInstance(r)))).padStart(4)}`);
  }
}

const cells = {};
for (const r of rows) ((cells[r.label] ??= {})[r.n] ??= []).push(r.ttfbMs);

console.log(`\nMedian TTFB (ms), n = ${ns.join(", ")}`);
for (const l of labels) console.log(`  ${name(l).padEnd(26)} ${ns.map((n) => fmt(cells[l]?.[n] ? median(cells[l][n]) : null).padStart(5)).join(" ")}`);

// Where Edge stops being faster: the last change from faster to slower, interpolated linearly
// between neighbouring query counts. 0 if Edge is slower already at n = 0, null if never.
function crossing(edge, other) {
  const gap = ns.map((_, i) => edge[i] - other[i]);
  if (gap.at(-1) < 0) return null;
  for (let i = gap.length - 1; i > 0; i--) {
    if (gap[i - 1] < 0) return ns[i - 1] + (-gap[i - 1] / (gap[i] - gap[i - 1])) * (ns[i] - ns[i - 1]);
  }
  return 0;
}
function lineFit(ys) {
  const mx = ns.reduce((a, b) => a + b, 0) / ns.length;
  const my = ys.reduce((a, b) => a + b, 0) / ys.length;
  let sxy = 0;
  let sxx = 0;
  ns.forEach((x, i) => {
    sxy += (x - mx) * (ys[i] - my);
    sxx += (x - mx) ** 2;
  });
  const slope = sxy / sxx;
  return { intercept: my - slope * mx, slope };
}
const resample = (a) => a.map(() => a[Math.floor(random() * a.length)]);
const curve = (l, stat = median) => ns.map((n) => stat(cells[l][n]));

console.log(`\nBreak-even of Edge against each setup, 95% bootstrap interval from ${resamples} resamples`);
console.log("  n*: median curves cross; fit: straight lines through the medians cross; slope: D_E - D_Y (ms per query); p95: 95th percentiles cross");
for (const region of ["sg", "us"]) {
  const edge = `E-${region}`;
  if (!cells[edge]) continue;
  for (const other of ["P", "R", "O"].map((p) => `${p}-${region}`)) {
    if (!cells[other]) continue;
    const point = crossing(curve(edge), curve(other));
    const boots = [];
    for (let i = 0; i < resamples; i++) {
      const c = crossing(ns.map((n) => median(resample(cells[edge][n]))), ns.map((n) => median(resample(cells[other][n]))));
      if (c != null) boots.push(c);
    }
    const ci = boots.length >= resamples * 0.95 ? `[${fmt(quantile(boots, 0.025), 2)}, ${fmt(quantile(boots, 0.975), 2)}]` : `- (${resamples - boots.length} resamples without a crossing)`;
    const fe = lineFit(curve(edge));
    const fo = lineFit(curve(other));
    const fit = (fo.intercept - fe.intercept) / (fe.slope - fo.slope);
    const p95 = crossing(curve(edge, (v) => quantile(v, 0.95)), curve(other, (v) => quantile(v, 0.95)));
    console.log(`  Edge vs ${name(other).padEnd(26)} n* ${point == null ? " none" : fmt(point, 2).padStart(5)} ${ci.padEnd(16)} fit ${fmt(fit, 2).padStart(5)}  slope ${fmt(fe.slope - fo.slope).padStart(4)}  p95 ${p95 == null ? "none" : fmt(p95, 2)}`);
  }
}
