import { SLOTS, type ChainResult } from "@/lib/chain";

const HEADLINE_WIDTH = 24;

// The <h1> is the LCP element: text that only exists after the last query returns.
function headline(labels: string[], n: number): string {
  const text = n === 0 ? "no queries" : labels[n - 1];
  return text.slice(0, HEADLINE_WIDTH).padEnd(HEADLINE_WIDTH, ".");
}

export function Result({ n, result }: { n: number; result: ChainResult }) {
  return (
    <main>
      <h1 style={{ fontSize: 48, fontFamily: "monospace" }}>{headline(result.labels, n)}</h1>
      <ol style={{ fontFamily: "monospace" }}>
        {SLOTS.map((slot, i) => (
          <li key={slot.name}>
            {slot.name}: {result.labels[i]}
          </li>
        ))}
      </ol>
      {/* Server-side timing, read by bench/run.mjs. Pages cannot set response headers,
          so the Server-Timing values travel in the body instead. */}
      <script
        id="bench-timing"
        type="application/json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(result.timing) }}
      />
    </main>
  );
}

export function ResultFallback() {
  return (
    <main>
      <h1 style={{ fontSize: 48, fontFamily: "monospace" }}>{".".repeat(HEADLINE_WIDTH)}</h1>
    </main>
  );
}
