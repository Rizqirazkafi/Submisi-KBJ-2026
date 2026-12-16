import { mkdir, writeFile } from 'node:fs/promises';
import { randomBytes, createHash } from 'node:crypto';
import path from 'node:path';
import { stringify } from 'csv-stringify/sync';
import { generateP256KeyPair, jwkThumbprint, issueAccessToken, createDpopProof, verifyDpopProof } from '@/utils/dpop.ts';
import { PROOF_LIFETIMES_SECONDS, CLOCK_SKEWS_SECONDS, BINDING_CONDITIONS, REPETITIONS } from '@/constants/rq2.ts';
import type { ProtocolRow, VerifyDpopProofOptions } from '@/types/index.ts';

async function verifyProof(options: VerifyDpopProofOptions & { nowSeconds: number }) {
  try {
    await verifyDpopProof(options);
    return { accepted: true, reason: null };
  } catch (error) {
    return { accepted: false, reason: error.message };
  }
}

async function evaluateProtocolRow({ proofLifetimeSeconds, clockSkewSeconds, bindingCondition, repetition }: {
  proofLifetimeSeconds: number; clockSkewSeconds: number; bindingCondition: string; repetition: number;
}): Promise<ProtocolRow> {
  const issuer = await generateP256KeyPair();
  const holder = await generateP256KeyPair();
  const jkt = await jwkThumbprint(holder.publicJwk);
  const subject = `rq2-${proofLifetimeSeconds}-${clockSkewSeconds}-${bindingCondition}-${repetition}`;
  const accessToken = await issueAccessToken({
    issuerPrivateJwk: issuer.privateJwk,
    subject,
    audience: 'dpop-resource',
    confirmationJkt: jkt,
    nowSeconds: 1000,
    lifetimeSeconds: 600,
  });
  const htu = 'http://127.0.0.1:3000/resource';
  const futureOffset = 8;
  const proofIat = 1000 + futureOffset;
  const proof = await createDpopProof({
    proofPrivateJwk: holder.privateJwk,
    proofPublicJwk: holder.publicJwk,
    accessToken,
    method: 'POST',
    htu,
    jti: randomBytes(16).toString('base64url'),
    nowSeconds: proofIat,
  });
  const expectedMethod = bindingCondition === 'method_mismatch' ? 'PUT' : 'POST';
  const expectedHtu = bindingCondition === 'uri_mismatch' ? 'http://127.0.0.1:3000/other' : htu;
  const verifyOptions = {
    proof,
    accessToken,
    issuerPublicJwk: issuer.publicJwk,
    audience: 'dpop-resource',
    method: expectedMethod,
    htu: expectedHtu,
    proofValiditySeconds: proofLifetimeSeconds,
    futureSkewSeconds: clockSkewSeconds,
  };

  const first = await verifyProof({ ...verifyOptions, nowSeconds: 1000 });
  const replayKey = createHash('sha256').update(`${jkt}:${proof.split('.')[1]}`).digest('hex');
  const replayState = new Set();
  let exactReplayAcceptedAfterStateLoss = false;
  let replayRejectionReason = null;
  if (first.accepted) {
    replayState.clear();
    const replay = await verifyProof({ ...verifyOptions, nowSeconds: Math.min(1000 + proofLifetimeSeconds - 1, 1000 + futureOffset) });
    if (replay.accepted && !replayState.has(replayKey)) {
      exactReplayAcceptedAfterStateLoss = true;
      replayState.add(replayKey);
    } else replayRejectionReason = replay.reason ?? 'replay_detected';
  } else replayRejectionReason = first.reason;

  const beforeExpiry = await verifyProof({
    ...verifyOptions,
    method: 'POST',
    htu,
    nowSeconds: 1000 + futureOffset + proofLifetimeSeconds - 1,
  });
  const atExpiry = await verifyProof({
    ...verifyOptions,
    method: 'POST',
    htu,
    nowSeconds: 1000 + futureOffset + proofLifetimeSeconds,
  });

  return {
    proofLifetimeSeconds,
    clockSkewSeconds,
    futureIatOffsetSeconds: futureOffset,
    bindingCondition,
    repetition,
    firstAccepted: first.accepted,
    exactReplayAcceptedAfterStateLoss,
    remainingReplayWindowMs: first.accepted ? Math.max(0, (proofIat + proofLifetimeSeconds - 1000) * 1000) : 0,
    replayRejectionReason,
    validImmediatelyBeforeExpiry: beforeExpiry.accepted,
    rejectedAtExpiry: !atExpiry.accepted && atExpiry.reason === 'proof_expired',
  };
}

function buildProtocolCsv(rows: ProtocolRow[]) {
  return stringify(rows, { header: true, quoted: true, record_delimiter: '\n' });
}


export class RQ2ProtocolMatrix {
  root: string;

  constructor(root: string) { this.root = root; }

  async execute(outputRelativePath: string) {
    const outDir = path.resolve(this.root, outputRelativePath);
    const rows = [];
    for (const proofLifetimeSeconds of PROOF_LIFETIMES_SECONDS) {
      for (const clockSkewSeconds of CLOCK_SKEWS_SECONDS) {
        for (const bindingCondition of BINDING_CONDITIONS) {
          for (let repetition = 1; repetition <= REPETITIONS; repetition += 1) {
            rows.push(await evaluateProtocolRow({ proofLifetimeSeconds, clockSkewSeconds, bindingCondition, repetition }));
          }
        }
      }
    }
    await mkdir(outDir, { recursive: true, mode: 0o700 });
    await writeFile(path.join(outDir, 'rq2-protocol-matrix.csv'), buildProtocolCsv(rows), { flag: 'wx', mode: 0o600 });
    return { outputDirectory: path.relative(this.root, outDir), trialCount: rows.length };
  }
}
