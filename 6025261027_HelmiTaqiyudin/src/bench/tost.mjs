#!/usr/bin/env node
// Equivalence test (TOST) of the measured break-even n* against the predicted h.
//
//   node bench/tost.mjs <run.jsonl> [--margin 0.5] [--resamples 2000] [--seed 1]
//
// Same data handling and the same seeded bootstrap as bench/analyse.mjs (all instances, all
// entries), so the 95% intervals match its output. For each comparison of Edge against another
// setup with the database in US East, the test asks whether n* lies within h +/- margin.
// TOST at the 5% level is the same as the 90% bootstrap interval lying inside [h - margin,
// h + margin]. The bootstrap p-value is the larger of the two one-sided shares
// P(n* <= h - margin) and P(n* >= h + margin).
// h on new connections: Edge near DB 1, Function 1, VPS 3. On reused connections: 1 for all.
import { readFileSync } from "node:fs";

const args = process.argv.slice(2);
const file = args.find((a, i) => !a.startsWith("--") && !(i > 0 && args[i - 1].startsWith("--") && !args[i - 1].includes("only")));
const opt = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : fallback;
};
if (!file) {
  console.error("usage: node bench/tost.mjs <run.jsonl> [--margin 0.5] [--resamples N] [--seed N]");
  process.exit(1);
}
const margin = Number(opt("margin", 0.5));
const resamples = Number(opt("resamples", 2000));
let seed = Number(opt("seed", 1)) >>> 0;
const reused = /-warm-/.test(file);

function random() {
  seed = (seed + 0x6d2b79f5) >>> 0;
  let t = seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const quantile = (values, p) => {
  const s = [...values].sort((a, b) => a - b);
  const i = (s.length - 1) * p;
  const lo = Math.floor(i);
  return s[lo] + (s[Math.ceil(i)] - s[lo]) * (i - lo);
};
const median = (v) => quantile(v, 0.5);

const lines = readFileSync(file, "utf8").trim().split("\n").map((l) => JSON.parse(l));
const ok = lines.filter((r) => !r.warmup && r.counted !== false && r.status === 200 && !r.error && r.ttfbMs != null);
const ns = [...new Set(ok.map((r) => r.n))].sort((a, b) => a - b);
const cells = {};
for (const r of ok) ((cells[r.label] ??= {})[r.n] ??= []).push(r.ttfbMs);
const curve = (l) => ns.map((n) => median(cells[l][n]));
const resample = (a) => a.map(() => a[Math.floor(random() * a.length)]);

function crossing(edge, other) {
  const gap = ns.map((_, i) => edge[i] - other[i]);
  if (gap.at(-1) < 0) return null;
  for (let i = gap.length - 1; i > 0; i--) {
    if (gap[i - 1] < 0) return ns[i - 1] + (-gap[i - 1] / (gap[i] - gap[i - 1])) * (ns[i] - ns[i - 1]);
  }
  return 0;
}
const H = { P: 1, R: 1, O: reused ? 1 : 3 };
const NAME = { P: "Edge near DB", R: "Function", O: "VPS" };
const f2 = (v) => v.toFixed(2);

console.log(`${file}`);
console.log(`${reused ? "reused" : "new"} connections, ${ok.length} measured rows, margin +/-${margin}, ${resamples} resamples, seed ${opt("seed", 1)}`);
console.log("vs            h  n*     95% CI           90% CI          equivalent (90% CI inside h+/-margin)   p_TOST");
for (const region of ["sg", "us"]) {
  const edge = `E-${region}`;
  if (!cells[edge]) continue;
  for (const p of ["P", "R", "O"]) {
    const other = `${p}-${region}`;
    if (!cells[other]) continue;
    const point = crossing(curve(edge), curve(other));
    const boots = [];
    for (let i = 0; i < resamples; i++) {
      const c = crossing(ns.map((n) => median(resample(cells[edge][n]))), ns.map((n) => median(resample(cells[other][n]))));
      if (c != null) boots.push(c);
    }
    if (region !== "us") continue; // the Singapore draws are consumed above to keep the random stream identical to analyse.mjs
    const h = H[p];
    const lo = h - margin;
    const hi = h + margin;
    const ci95 = [quantile(boots, 0.025), quantile(boots, 0.975)];
    const ci90 = [quantile(boots, 0.05), quantile(boots, 0.95)];
    const pLow = boots.filter((b) => b <= lo).length / boots.length;
    const pHigh = boots.filter((b) => b >= hi).length / boots.length;
    const pTost = Math.max(pLow, pHigh);
    const inside = ci90[0] > lo && ci90[1] < hi;
    console.log(`${NAME[p].padEnd(13)} ${h}  ${f2(point)}  [${f2(ci95[0])}, ${f2(ci95[1])}]  [${f2(ci90[0])}, ${f2(ci90[1])}]  ${inside ? "yes" : "NO "}  (bounds ${f2(lo)} to ${f2(hi)})   ${pTost.toFixed(4)}  (${boots.length}/${resamples} resamples with a crossing)`);
  }
}
