import path from 'node:path';
import { randomBytes, createHash } from 'node:crypto';
import { DockerInstrument } from '@/instruments/DockerInstrument.ts';
import { LazyFSInstrument } from '@/instruments/LazyFSInstrument.ts';
import { RedisInstrument } from '@/instruments/RedisInstrument.ts';
import { generateP256KeyPair, jwkThumbprint, issueAccessToken, createDpopProof } from '@/utils/dpop.ts';
import { ResourceServerInstrument } from '@/instruments/ResourceServerInstrument.ts';
import { waitRedis, waitReplicaReady, FAILOVER_REDIS_COMMAND_TIMEOUT_MS } from '@/utils/trial/trial-readiness.ts';
import { getFreePort } from '@/utils/trial/trial-network.ts';
import type { ExperimentConfig, ExperimentTrial, EventAppender, DockerContainerInstrument } from '@/types/index.ts';

type InfrastructureSetupOptions = {
  config: ExperimentConfig;
  trial: ExperimentTrial;
  runId: string;
  runDir: string;
  redisInfras: DockerContainerInstrument[];
  event: EventAppender;
};

type ProofSetupOptions = {
  config: ExperimentConfig;
  trial: ExperimentTrial;
  event: EventAppender;
  identity: Awaited<ReturnType<DockerInstrument['start']>>;
};

export async function setupTrialInfrastructure({ config, trial, runId, runDir, redisInfras, event }: InfrastructureSetupOptions) {
  let lazyfs = null;
  let dataDirOverride;
  if (trial.failureModel === 'F2') {
    lazyfs = new LazyFSInstrument({ rootDir: runDir, trialId: trial.trialId, role: 'fault' });
    const lazyfsIdentity = await lazyfs.start();
    dataDirOverride = lazyfsIdentity.mountDir;
    await event('lazyfs_mounted', { lazyfs: lazyfsIdentity });
  }
  const treatment = config.redisTreatments[trial.durability];
  const redisInfra = new DockerInstrument({
    experimentId: config.experimentId, trialId: trial.trialId, runId, rootDir: runDir,
    dataDirOverride, durability: trial.durability, image: config.redis.image,
    treatment,
  });
  redisInfras.push(redisInfra);
  const identity = await redisInfra.start();
  await event('infrastructure_created', { infrastructure: identity });
  const redis = new RedisInstrument({ port: identity.port });
  const preFaultRedisState = await waitRedis(redis, config.redis.version, trial.durability, treatment);
  await event('redis_ready', { redisVersion: preFaultRedisState.version, redisImage: config.redis.image, redisSettings: preFaultRedisState.settings, port: identity.port });

  let replicaInfra = null;
  let replicaRedis = null;
  if (trial.failureModel === 'F4') {
    replicaInfra = new DockerInstrument({
      experimentId: config.experimentId, trialId: trial.trialId, runId, rootDir: runDir,
      dataDirOverride: path.join(runDir, 'trials', trial.trialId, 'redis-replica-data'),
      containerSuffix: 'replica', durability: trial.durability, image: config.redis.image,
      treatment,
      networkNameOverride: redisInfra.networkName,
      replicaOf: { host: redisInfra.name, port: 6379 },
    });
    redisInfras.push(replicaInfra);
    const replicaIdentity = await replicaInfra.start();
    replicaRedis = new RedisInstrument({ port: replicaIdentity.port, timeoutMs: FAILOVER_REDIS_COMMAND_TIMEOUT_MS });
    const replicaReady = await waitReplicaReady(replicaRedis);
    await event('redis_replica_ready', { infrastructure: replicaIdentity, replication: replicaReady });
    if (trial.replicaLagMode === 'disconnect_before_ack') {
      const detached = await replicaRedis.command('REPLICAOF', 'NO', 'ONE');
      if (detached !== 'OK') throw new Error(`Replica detach failed: ${detached}`);
      await event('replica_lag_injection_started', { mode: trial.replicaLagMode, command: 'REPLICAOF NO ONE', interpretation: 'controlled replication disconnection before acknowledged primary write' });
    }
  }
  return { lazyfs, redisInfra, replicaInfra, replicaRedis, redis, treatment, identity };
}

export async function createTrialProofAndResourceServer({ config, trial, event, identity }: ProofSetupOptions) {
  const issuer = await generateP256KeyPair();
  const holder = await generateP256KeyPair();
  const thumbprint = await jwkThumbprint(holder.publicJwk);
  const token = await issueAccessToken({ issuerPrivateJwk: issuer.privateJwk, subject: trial.trialId, audience: 'dpop-resource', confirmationJkt: thumbprint });
  const jti = randomBytes(16).toString('base64url');
  const initialPort = await getFreePort();
  const expectedHtu = `http://127.0.0.1:${initialPort}/resource`;
  const proofIatSeconds = Math.floor(Date.now() / 1000);
  const proofValidityMs = trial.proofValidityMs ?? config.profile.proofValidityMs;
  const futureSkewSeconds = trial.futureSkewSeconds ?? config.profile.futureSkewSeconds ?? 0;
  const proof = await createDpopProof({ proofPrivateJwk: holder.privateJwk, proofPublicJwk: holder.publicJwk, accessToken: token, method: 'POST', htu: expectedHtu, jti, nowSeconds: proofIatSeconds });
  const proofHash = createHash('sha256').update(proof, 'ascii').digest('hex');
  const serverRedis = new RedisInstrument({ port: identity.port });
  const resource = ResourceServerInstrument.create({ redis: serverRedis, issuerPublicJwk: issuer.publicJwk, proofValiditySeconds: Number(proofValidityMs) / 1000, futureSkewSeconds, replayTtlMs: trial.replayStateTtlMs, gateInitiallyOpen: true });
  const address: any = await resource.listen(initialPort);
  await event('proof_created', { proofIdHash: proofHash, proofIat: proofIatSeconds, accessTokenExpSeconds: 600, algorithm: 'ES256' });
  return { holder, proof, proofHash, proofIatSeconds, proofValidityMs, futureSkewSeconds, token, expectedHtu, resource, serverRedis, address };
}
