import { createHash } from 'node:crypto';
import {
  calculateJwkThumbprint,
  decodeProtectedHeader,
  exportJWK,
  generateKeyPair,
  importJWK,
  jwtVerify,
  SignJWT,
} from 'jose';
import type {
  JsonWebKeyRecord, KeyPair, IssueAccessTokenOptions,
  CreateDpopProofOptions, VerifyAccessTokenOptions, VerifyDpopProofOptions,
  JwtPayload,
} from '@/types/index.ts';

const algorithm = 'ES256';

export async function generateP256KeyPair(): Promise<KeyPair> {
  const { privateKey, publicKey } = await generateKeyPair(algorithm, { extractable: true });
  const [privateJwk, publicJwk] = await Promise.all([exportJWK(privateKey), exportJWK(publicKey)]);
  return { privateJwk: privateJwk as JsonWebKeyRecord, publicJwk: publicJwk as JsonWebKeyRecord };
}

export function publicOnlyJwk(jwk: JsonWebKeyRecord): Pick<JsonWebKeyRecord, 'kty' | 'crv' | 'x' | 'y'> {
  return { kty: jwk.kty, crv: jwk.crv, x: jwk.x, y: jwk.y };
}

export async function jwkThumbprint(jwk: JsonWebKeyRecord): Promise<string> {
  return calculateJwkThumbprint(publicOnlyJwk(jwk) as any, 'sha256');
}

export function sha256b64(value: string | Buffer): string {
  return createHash('sha256').update(value).digest('base64url');
}

async function signJwt(header: { typ: string; alg: string; jwk?: JsonWebKeyRecord }, payload: Record<string, unknown>, privateJwk: JsonWebKeyRecord): Promise<string> {
  const key = await importJWK(privateJwk as any, algorithm);
  return new SignJWT(payload).setProtectedHeader(header).sign(key);
}

async function verifyJwt(compact: string, publicJwk: JsonWebKeyRecord) {
  try {
    const key = await importJWK(publicJwk as any, algorithm);
    const { protectedHeader, payload } = await jwtVerify(compact, key, { algorithms: [algorithm], currentDate: new Date(0) });
    return { header: protectedHeader, payload: payload as JwtPayload };
  } catch (error) {
    if (error instanceof Error && error.message === 'invalid_signature') throw error;
    throw new Error('invalid_signature', { cause: error });
  }
}

export async function issueAccessToken({ issuerPrivateJwk, subject, audience, confirmationJkt, lifetimeSeconds = 600, nowSeconds = Math.floor(Date.now() / 1000) }: IssueAccessTokenOptions): Promise<string> {
  return signJwt(
    { typ: 'JWT', alg: algorithm },
    { iss: 'dpop-experiment', sub: subject, aud: audience, iat: nowSeconds, exp: nowSeconds + lifetimeSeconds, cnf: { jkt: confirmationJkt } },
    issuerPrivateJwk,
  );
}

export async function createDpopProof({ proofPrivateJwk, proofPublicJwk, accessToken, method, htu, jti, nowSeconds = Math.floor(Date.now() / 1000) }: CreateDpopProofOptions): Promise<string> {
  return signJwt(
    { typ: 'dpop+jwt', alg: algorithm, jwk: publicOnlyJwk(proofPublicJwk) },
    { jti, iat: nowSeconds, htm: method.toUpperCase(), htu: normalizeHtu(htu), ath: sha256b64(accessToken) },
    proofPrivateJwk,
  );
}

export function normalizeHtu(value: string): string {
  const url = new URL(value);
  url.search = '';
  url.hash = '';
  return url.toString();
}

export function replayKey(jti: string, thumbprint: string): string {
  const digest = createHash('sha256').update(`dpop-replay\0${thumbprint}\0${jti}`, 'utf8').digest('hex');
  return `dpop:replay:${digest}`;
}

export async function verifyAccessToken(token: string, issuerPublicJwk: JsonWebKeyRecord, { audience, nowSeconds = Math.floor(Date.now() / 1000) }: VerifyAccessTokenOptions): Promise<JwtPayload> {
  const { header, payload } = await verifyJwt(token, issuerPublicJwk);
  if (header.alg !== algorithm || header.typ !== 'JWT') throw new Error('invalid_access_token_header');
  if (payload.iss !== 'dpop-experiment' || payload.aud !== audience) throw new Error('invalid_access_token_claims');
  if (!Number.isInteger(payload.exp) || nowSeconds >= Number(payload.exp)) throw new Error('access_token_expired');
  if (!Number.isInteger(payload.iat) || Number(payload.iat) > nowSeconds) throw new Error('invalid_access_token_iat');
  if (typeof payload.cnf?.jkt !== 'string') throw new Error('access_token_missing_cnf');
  return payload;
}

export async function verifyDpopProof({ proof, accessToken, issuerPublicJwk, audience, method, htu, proofValiditySeconds = 60, futureSkewSeconds = 0, nowSeconds = Math.floor(Date.now() / 1000) }: VerifyDpopProofOptions) {
  let header: ReturnType<typeof decodeProtectedHeader>;
  try { header = decodeProtectedHeader(proof); }
  catch (error) { throw new Error(`invalid_dpop_header:${error instanceof Error ? error.message : String(error)}`); }
  const jwk = header.jwk as JsonWebKeyRecord | undefined;
  if (header.typ !== 'dpop+jwt' || header.alg !== algorithm) throw new Error('invalid_dpop_header');
  if (header.crit !== undefined || header.b64 === false) throw new Error('unsupported_critical_header');
  if (!jwk || jwk.kty !== 'EC' || jwk.crv !== 'P-256' || !jwk.x || !jwk.y) throw new Error('invalid_public_jwk');
  for (const member of ['d', 'p', 'q', 'dp', 'dq', 'qi', 'oth', 'k']) {
    if (Object.hasOwn(jwk, member)) throw new Error('private_jwk_parameter');
  }
  const { payload } = await verifyJwt(proof, jwk);
  if (typeof payload.jti !== 'string' || payload.jti.length < 16 || payload.jti.length > 256) throw new Error('invalid_jti');
  if (!Number.isInteger(payload.iat)) throw new Error('invalid_iat');
  if (Number(payload.iat) > nowSeconds + futureSkewSeconds) throw new Error('future_iat');
  if (nowSeconds >= Number(payload.iat) + proofValiditySeconds) throw new Error('proof_expired');
  if (payload.htm !== method.toUpperCase()) throw new Error('htm_mismatch');
  if (payload.htu !== normalizeHtu(htu)) throw new Error('htu_mismatch');
  if (payload.ath !== sha256b64(accessToken)) throw new Error('ath_mismatch');
  const thumbprint = await jwkThumbprint(jwk);
  const tokenClaims = await verifyAccessToken(accessToken, issuerPublicJwk, { audience, nowSeconds });
  if (tokenClaims.cnf?.jkt !== thumbprint) throw new Error('key_binding_mismatch');
  return { claims: payload, publicJwk: publicOnlyJwk(jwk), thumbprint, replayKey: replayKey(String(payload.jti), thumbprint) };
}
