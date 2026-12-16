import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { requestProof } from '@/utils/trial/trial-http.ts';

test('proof request records request start and response receipt separately from body completion', async () => {
  const server = createServer((_request, response) => {
    response.writeHead(200, {
      'content-type': 'application/json',
      'x-experiment-redis-ack': 'true',
      'x-experiment-replay-key-hash': 'replay-key-hash',
    });
    response.write('{"reason":"proof_accepted"');
    setTimeout(() => response.end('}'), 30);
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  try {
    const result = await requestProof({
      address: { port: address.port }, token: 'token', proof: 'proof', requestId: 'timing-test',
    });
    assert.equal(result.status, 200);
    assert.equal(result.body.reason, 'proof_accepted');
    assert.ok(BigInt(result.requestStartedNs!) <= BigInt(result.responseReceivedNs!));
    assert.equal(result.responseNs, result.responseReceivedNs);
    assert.ok(BigInt(result.latencyNs!) >= BigInt(result.responseLatencyNs!));
    assert.ok(BigInt(result.latencyNs!) - BigInt(result.responseLatencyNs!) >= 20_000_000n);
  } finally {
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  }
});
