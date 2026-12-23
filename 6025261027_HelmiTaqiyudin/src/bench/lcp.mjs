#!/usr/bin/env node
// LCP measurement with a real browser (no simulated throttling).
// Needs Playwright, kept out of the app's dependencies:
//   npm install --no-save playwright && npx playwright install chromium
//
//   node bench/lcp.mjs --targets bench/targets.json --samples 100 --page q --network broadband
//
// Each sample uses a fresh browser context, so every page load opens a new connection.

import { mkdirSync, readFileSync, appendFileSync } from "node:fs";
import path from "node:path";

const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].slice(2)] = process.argv[i + 1];

let chromium;
try {
  ({ chromium } = await import("playwright"));
} catch {
  console.error("Playwright is not installed: npm install --no-save playwright && npx playwright install chromium");
  process.exit(1);
}

const ns = (args.ns ?? "0,1,2,3,4,6").split(",").map(Number);
const samples = Number(args.samples ?? 100);
const page = args.page ?? "q";
const outDir = args.out ?? "results";
let targets = JSON.parse(readFileSync(args.targets ?? "bench/targets.json", "utf8"));
if (args.labels) targets = targets.filter((t) => args.labels.split(",").includes(t.label));

const runId = `${new Date().toISOString().replace(/[:.]/g, "-")}-lcp-${page}`;
mkdirSync(outDir, { recursive: true });
const outFile = path.join(outDir, `${runId}.jsonl`);
const pairs = targets.flatMap((target) => ns.map((n) => ({ target, n })));

const browser = await chromium.launch();
for (let block = 1; block <= samples; block++) {
  for (const { target, n } of pairs.sort(() => Math.random() - 0.5)) {
    const context = await browser.newContext();
    const tab = await context.newPage();
    const row = { runId, block, network: args.network ?? "unlabelled", label: target.label, n, ts: new Date().toISOString() };
    try {
      await tab.goto(`${target.url}/${page}/${n}`, { waitUntil: "load" });
      Object.assign(
        row,
        await tab.evaluate(
          () =>
            new Promise((resolve) => {
              const nav = performance.getEntriesByType("navigation")[0];
              new PerformanceObserver((list) => {
                const last = list.getEntries().at(-1);
                resolve({ ttfbMs: nav.responseStart, lcpMs: last.startTime, lcpTag: last.element?.tagName ?? null });
              }).observe({ type: "largest-contentful-paint", buffered: true });
              setTimeout(() => resolve({ ttfbMs: nav.responseStart, lcpMs: null, lcpTag: null }), 5000);
            }),
        ),
      );
    } catch (error) {
      row.error = error.message;
    }
    appendFileSync(outFile, JSON.stringify(row) + "\n");
    await context.close();
  }
  console.log(`block ${block}/${samples}`);
}
await browser.close();
