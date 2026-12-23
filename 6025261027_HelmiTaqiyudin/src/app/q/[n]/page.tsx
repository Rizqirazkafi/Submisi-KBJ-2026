import { notFound } from "next/navigation";
import { connection } from "next/server";
import { Result } from "@/components/result";
import { parseN, pickStartId, runChain } from "@/lib/chain";
import { resolveDbMode } from "@/lib/db";

// Non-streaming: there is no Suspense boundary, so the first byte waits for all n queries.
export default async function QueryPage({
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
  const result = await runChain(n, pickStartId(u), resolveDbMode(db));
  return <Result n={n} result={result} />;
}
