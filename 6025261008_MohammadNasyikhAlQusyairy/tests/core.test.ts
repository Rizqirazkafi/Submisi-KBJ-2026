import test from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { generateP256KeyPair, jwkThumbprint, issueAccessToken, createDpopProof, verifyDpopProof } from '@/utils/dpop.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { validateConfig, loadConfig } from '@/utils/config.ts';
import { verifyLedgerText } from '@/utils/ledger.ts';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const htu = 'http://127.0.0.1:4000/resource';

async function proofFixture({ now = Math.floor(Date.now() / 1000), jti = '0123456789abcdef' }: any = {}) {
  const issuer = await generateP256KeyPair();
  const holder = await generateP256KeyPair();
  const token = await issueAccessToken({ issuerPrivateJwk: issuer.privateJwk, subject: 'unit-test', audience: 'resource', confirmationJkt: await jwkThumbprint(holder.publicJwk), nowSeconds: now });
  const proof = await createDpopProof({ proofPrivateJwk: holder.privateJwk, proofPublicJwk: holder.publicJwk, accessToken: token, method: 'POST', htu, jti, nowSeconds: now });
  return { issuer, holder, token, proof, now };
}

async function verifyFixture(fixture: any, overrides: any = {}) {
  return await verifyDpopProof({ proof: fixture.proof, accessToken: fixture.token, issuerPublicJwk: fixture.issuer.publicJwk, audience: 'resource', method: 'POST', htu, nowSeconds: fixture.now, ...overrides });
}

test('ES256 DPoP proof and access-token binding validate', async () => {
  const fixture = await proofFixture();
  const value = await verifyFixture(fixture);
  assert.equal(value.claims.jti, '0123456789abcdef');
  assert.match(value.replayKey, /^dpop:replay:[a-f0-9]{64}$/);
  assert.equal(value.thumbprint, await jwkThumbprint(fixture.holder.publicJwk));
});

test('proof expiration and zero future skew are enforced', async () => {
  const fixture = await proofFixture({ now: 1_700_000_000 });
  await assert.rejects(verifyFixture(fixture, { nowSeconds: fixture.now + 60 }), /proof_expired/);
  await assert.rejects(verifyFixture(fixture, { nowSeconds: fixture.now - 1 }), /future_iat/);
});

test('method, URI, access-token hash, and key binding are enforced', async () => {
  const fixture = await proofFixture();
  await assert.rejects(verifyFixture(fixture, { method: 'GET' }), /htm_mismatch/);
  await assert.rejects(verifyFixture(fixture, { htu: 'http://127.0.0.1:4000/other' }), /htu_mismatch/);
  await assert.rejects(verifyFixture(fixture, { accessToken: `${fixture.token}x` }), /ath_mismatch/);
  const otherIssuer = await generateP256KeyPair();
  await assert.rejects(verifyDpopProof({ proof: fixture.proof, accessToken: fixture.token, issuerPublicJwk: otherIssuer.publicJwk, audience: 'resource', method: 'POST', htu, nowSeconds: fixture.now }), /invalid_signature/);
});

test('mutated proof signature is rejected', async () => {
  const fixture = await proofFixture();
  const parts = fixture.proof.split('.');
  parts[1] = Buffer.from(JSON.stringify({ jti: 'abcdefghijklmnop', iat: fixture.now, htm: 'POST', htu, ath: 'bad' })).toString('base64url');
  await assert.rejects(verifyDpopProof({ proof: parts.join('.'), accessToken: fixture.token, issuerPublicJwk: fixture.issuer.publicJwk, audience: 'resource', method: 'POST', htu, nowSeconds: fixture.now }));
});

test('experiment configs validate from experimental parameters', async () => {
  const smoke = await loadConfig(path.join(ROOT, 'tests/fixtures/configs/smoke.json'));
  assert.equal(validateConfig(smoke.config).valid, true);
  const primary = await loadConfig(path.join(ROOT, 'tests/fixtures/configs/primary-matrix.template.json'));
  assert.equal(validateConfig(primary.config).valid, false);
  const matrix = buildMatrix(primary.config, { seed: 'unit-seed' });
  assert.equal(matrix.plannedTrials, 320);
  assert.equal(validateMatrix(matrix).valid, true);
  assert.equal(buildMatrix(primary.config, { seed: 'unit-seed' }).matrixHash, matrix.matrixHash);
  assert.notEqual(buildMatrix(primary.config, { seed: 'other-seed' }).matrixHash, matrix.matrixHash);
});

test('configuration validator rejects duplicate and unsupported matrix values', async () => {
  const loaded = await loadConfig(path.join(ROOT, 'tests/fixtures/configs/smoke.json'));
  const duplicate = structuredClone(loaded.config);
  duplicate.matrix.factors.failureModel = ['F1', 'F1'];
  assert.match(validateConfig(duplicate).errors.join(' '), /duplicate values/);
  const unsupported = structuredClone(loaded.config);
  unsupported.matrix.factors.durability = ['D4'];
  assert.match(validateConfig(unsupported).errors.join(' '), /unsupported durability/);
});

test('ledger verifier checks sequence, chain, and payload hash', async () => {
  const first: any = { eventId: 1, eventType: 'one', previousEventHash: '0'.repeat(64), wallTimestamp: '2026-01-01T00:00:00.000Z', monotonicTimestampNs: '1' };
  const { createHash } = await import('node:crypto');
  const { canonicalJson } = await import('../src/utils/config.ts');
  first.eventHash = createHash('sha256').update(canonicalJson(first)).digest('hex');
  const text = `${JSON.stringify(first)}\n`;
  assert.equal(verifyLedgerText(text).valid, true);
  assert.equal(verifyLedgerText(text.replace('"one"', '"two"')).valid, false);
});

test('configured future clock skew accepts only proofs within the declared tolerance', async () => {
  const { generateP256KeyPair, jwkThumbprint, issueAccessToken, createDpopProof, verifyDpopProof } = await import('../src/utils/dpop.ts');
  const issuer = await generateP256KeyPair();
  const holder = await generateP256KeyPair();
  const token = await issueAccessToken({ issuerPrivateJwk: issuer.privateJwk, subject: 'clock-skew-test', audience: 'dpop-resource', confirmationJkt: await jwkThumbprint(holder.publicJwk), nowSeconds: 1000 });
  const proof = await createDpopProof({ proofPrivateJwk: holder.privateJwk, proofPublicJwk: holder.publicJwk, accessToken: token, method: 'POST', htu: 'http://127.0.0.1:3000/resource', jti: 'clock-skew-test-jti-12345', nowSeconds: 1008 });
  const args = { proof, accessToken: token, issuerPublicJwk: issuer.publicJwk, audience: 'dpop-resource', method: 'POST', htu: 'http://127.0.0.1:3000/resource', nowSeconds: 1000 };
  await assert.rejects(verifyDpopProof({ ...args, futureSkewSeconds: 5 }), /future_iat/);
  await assert.doesNotReject(verifyDpopProof({ ...args, futureSkewSeconds: 8 }));
});


