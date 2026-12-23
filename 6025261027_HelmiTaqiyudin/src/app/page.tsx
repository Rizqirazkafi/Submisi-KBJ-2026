import { MAX_QUERIES } from "@/lib/chain";

export default function Home() {
  const ns = Array.from({ length: MAX_QUERIES + 1 }, (_, n) => n);
  return (
    <main>
      <h1>edge-breakeven</h1>
      <p>Non-streaming SSR with n sequential queries:</p>
      <ul>
        {ns.map((n) => (
          <li key={n}>
            <a href={`/q/${n}`}>/q/{n}</a> · <a href={`/s/${n}`}>/s/{n}</a> (streaming)
          </li>
        ))}
      </ul>
      <p>
        <a href="/meta">/meta</a>
      </p>
    </main>
  );
}
