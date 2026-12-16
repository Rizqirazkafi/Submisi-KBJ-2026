import type { HttpResponse } from '@/types/index.ts';
import { monotonicNowNs } from '@/utils/trial/trial-clock.ts';

export async function requestProof({
  address, token, proof, requestId,
}: {
  address: { port: number };
  token: string;
  proof: string;
  requestId: string;
}): Promise<HttpResponse> {
  const requestStartedNs = monotonicNowNs();
  const response = await fetch(`http://127.0.0.1:${address.port}/resource`, {
    method: 'POST',
    headers: { authorization: `DPoP ${token}`, dpop: proof, 'x-experiment-request-id': requestId },
    signal: AbortSignal.timeout(5_000),
  });
  // The acknowledgement timestamp is captured as soon as response headers arrive.
  // JSON parsing is deliberately excluded from the acknowledgement-to-fault interval.
  const responseReceivedNs = monotonicNowNs();
  const body = await response.json();
  const requestCompletedNs = monotonicNowNs();
  return {
    status: response.status,
    body,
    redisAck: response.headers.get('x-experiment-redis-ack') === 'true',
    replayKeyHash: response.headers.get('x-experiment-replay-key-hash'),
    proofIat: Number(response.headers.get('x-experiment-proof-i-at')) || null,
    verificationLatencyNs: response.headers.get('x-experiment-verification-latency-ns'),
    redisWriteLatencyNs: response.headers.get('x-experiment-redis-write-latency-ns'),
    requestStartedNs: requestStartedNs.toString(),
    responseNs: responseReceivedNs.toString(),
    responseReceivedNs: responseReceivedNs.toString(),
    latencyNs: (requestCompletedNs - requestStartedNs).toString(),
    responseLatencyNs: (responseReceivedNs - requestStartedNs).toString(),
  };
}

