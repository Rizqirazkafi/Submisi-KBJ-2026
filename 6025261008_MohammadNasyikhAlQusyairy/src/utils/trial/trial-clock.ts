/** Wall-clock timestamps are for human-readable records; monotonic time is for intervals. */
export const wallNow = (): string => new Date().toISOString();

export const monotonicNowNs = (): bigint => process.hrtime.bigint();

export async function sleepUntil(deadlineNs: bigint): Promise<void> {
  while (true) {
    const remainingNs = deadlineNs - monotonicNowNs();
    if (remainingNs <= 0n) return;
    const remainingMs = Number(remainingNs / 1_000_000n);
    await new Promise<void>((resolve) => setTimeout(resolve, Math.min(Math.max(remainingMs, 1), 20)));
  }
}
