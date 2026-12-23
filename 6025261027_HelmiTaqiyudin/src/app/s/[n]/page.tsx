import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Suspense } from "react";
import { Result, ResultFallback } from "@/components/result";
import { parseN, pickStartId, runChain } from "@/lib/chain";
import { type DbMode, resolveDbMode } from "@/lib/db";

async function Data({ n, startId, mode }: { n: number; startId: number; mode: DbMode }) {
  const result = await runChain(n, startId, mode);
  return <Result n={n} result={result} />;
}

// Streaming: the shell flushes before the queries run, so TTFB no longer grows with n
// while LCP still does (hypothesis H7).
export default async function StreamingPage({
  params,
  searchParams,
}: {
  params: Promise<{ n: string }>;
  searchParams: Promise<{ u?: string; db?: string }>;
}) {
  await connection();
  const n = parseN((await params).n);
  if (n === null) notFound();

  const { u, db } = await searchParams;
  return (
    <Suspense fallback={<ResultFallback />}>
      <Data n={n} startId={pickStartId(u)} mode={resolveDbMode(db)} />
    </Suspense>
  );
}
