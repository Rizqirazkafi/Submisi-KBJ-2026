import type { JsonObject, JsonValue } from './common.ts';

export type JsonWebKeyRecord = {
  kty: string;
  crv: string;
  x: string;
  y: string;
  d?: string;
  [key: string]: JsonValue | undefined;
};

export type KeyPair = {
  privateJwk: JsonWebKeyRecord;
  publicJwk: JsonWebKeyRecord;
};

export type IssueAccessTokenOptions = {
  issuerPrivateJwk: JsonWebKeyRecord;
  subject: string;
  audience: string;
  confirmationJkt: string;
  lifetimeSeconds?: number;
  nowSeconds?: number;
};

export type CreateDpopProofOptions = {
  proofPrivateJwk: JsonWebKeyRecord;
  proofPublicJwk: JsonWebKeyRecord;
  accessToken: string;
  method: string;
  htu: string;
  jti: string;
  nowSeconds?: number;
};

export type VerifyAccessTokenOptions = { audience: string; nowSeconds?: number };

export type VerifyDpopProofOptions = {
  proof: string;
  accessToken: string;
  issuerPublicJwk: JsonWebKeyRecord;
  audience: string;
  method: string;
  htu: string;
  proofValiditySeconds?: number;
  futureSkewSeconds?: number;
  nowSeconds?: number;
};


export type JwtPayload = JsonObject & {
  iss?: string;
  sub?: string;
  aud?: string | string[];
  iat?: number;
  exp?: number;
  cnf?: { jkt?: string };
  jti?: string;
  htm?: string;
  htu?: string;
  ath?: string;
};
