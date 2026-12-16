#!/usr/bin/env node
import path from 'node:path';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { RunWorkspace } from '@/experiment/RunWorkspace.ts';
import { LazyFSWriteLossProcedure } from '@/procedures/LazyFSWriteLossProcedure.ts';
import { PrimaryReplicaFailoverProcedure } from '@/procedures/PrimaryReplicaFailoverProcedure.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { TERMINAL_TRIAL_STATUSES } from '@/constants/resume.ts';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workspace = new RunWorkspace(ROOT);

type SmokeCase = {
  label: string;
  configPath: string;
  failureProcedure: LazyFSWriteLossProcedure | PrimaryReplicaFailoverProcedure;
  requiredEvents: string[];
};

const cases: SmokeCase[] = [
  {
    label: 'F2 LazyFS write-loss recovery',
    configPath: 'tests/fixtures/configs/f2-smoke.json',
    failureProcedure: new LazyFSWriteLossProcedure(),
    requiredEvents: [
      'lazyfs_cache_cleared',
      'lazyfs_shutdown_postconditions',
      'lazyfs_recovery_mount_ready',
      'redis_recreated_for_recovery',
      'redis_clients_reconnected',
      'recovery_ready',
      'trial_classified',
    ],
  },
  {
    label: 'F4 primary/replica failover',
    configPath: 'tests/fixtures/configs/f4-smoke.json',
    failureProcedure: new PrimaryReplicaFailoverProcedure(),
    requiredEvents: [
      'failover_replication_snapshot',
      'redis_failover_promotion_response',
      'redis_failover_promoted',
      'redis_clients_reconnected',
      'recovery_ready',
      'trial_classified',
    ],
  },
];

async function runCase(smokeCase: SmokeCase) {
  console.log(`\n[SMOKE] ${smokeCase.label}: preparing isolated one-trial run`);
  const configPath = path.resolve(ROOT, smokeCase.configPath);
  const { config, hash } = await loadConfig(configPath);
  const configCheck = validateConfig(config);
  if (!configCheck.valid) throw new Error(`${smokeCase.label}: invalid smoke config: ${configCheck.errors.join('; ')}`);

  const matrix = buildMatrix(config, { seed: `${config.experimentId}-preflight` });
  const matrixCheck = validateMatrix(matrix);
  if (!matrixCheck.valid) throw new Error(`${smokeCase.label}: invalid smoke matrix: ${matrixCheck.errors.join('; ')}`);
  if (matrix.plannedTrials !== 1) throw new Error(`${smokeCase.label}: expected exactly one smoke trial, got ${matrix.plannedTrials}`);
  const trial = matrix.trials[0];
  if (trial.failureModel !== smokeCase.failureProcedure.failureModel) {
    throw new Error(`${smokeCase.label}: fixture failure model ${trial.failureModel} does not match procedure ${smokeCase.failureProcedure.failureModel}`);
  }

  const run = await workspace.create({
    config,
    configHash: hash,
    configPath,
    matrix,
    profile: 'integration-smoke',
  });

  console.log(`[SMOKE] ${smokeCase.label}: run ${run.runId}; trial ${trial.trialId}`);
  const result = await runTrial({
    config,
    trial,
    runId: run.runId,
    rootDir: ROOT,
    failureProcedure: smokeCase.failureProcedure,
    smoke: true,
  });

  const finalized = await workspace.finish(run, [result], config);
  const ledgerPath = path.join(run.directory, 'ledger.jsonl');
  const ledgerLines = (await readFile(ledgerPath, 'utf8')).split(/\r?\n/).filter(Boolean);
  const eventTypes = new Set(ledgerLines.map((line) => JSON.parse(line).eventType));
  const missingEvents = smokeCase.requiredEvents.filter((eventType) => !eventTypes.has(eventType));

  if (!TERMINAL_TRIAL_STATUSES.has(result.status)) {
    throw new Error(
      `${smokeCase.label}: smoke trial did not reach a terminal classification ` +
      `(status=${result.status}, stage=${result.errorStage ?? 'unknown'}, code=${result.errorCode ?? 'unknown'}). ` +
      `Evidence retained at results/${run.runId}`,
    );
  }
  if ((result as any).freshLegitimateControl?.passed !== true) {
    throw new Error(`${smokeCase.label}: fresh legitimate control did not pass after Redis client reconnection. Evidence retained at results/${run.runId}`);
  }
  if (missingEvents.length) {
    throw new Error(`${smokeCase.label}: required lifecycle events missing: ${missingEvents.join(', ')}. Evidence retained at results/${run.runId}`);
  }
  if (finalized.status !== 'COMPLETE') {
    throw new Error(`${smokeCase.label}: smoke run manifest is ${finalized.status}; expected COMPLETE. Evidence retained at results/${run.runId}`);
  }

  console.log(`[SMOKE PASS] ${smokeCase.label}: ${result.status}; lifecycle evidence complete; ${run.runId}`);
  return { label: smokeCase.label, runId: run.runId, trialStatus: result.status };
}

async function main() {
  console.log('\nMenjalankan integration smoke tests untuk jalur F2 dan F4.');
  console.log('Smoke ini menjalankan satu trial nyata per failure model menggunakan Docker/Redis dan LazyFS untuk F2.');
  const results = [];
  for (const smokeCase of cases) results.push(await runCase(smokeCase));
  console.log('\n[SMOKE PASS] Seluruh integration smoke tests berhasil. Full experiment boleh dilanjutkan.');
  for (const result of results) console.log(`  - ${result.label}: ${result.trialStatus} (${result.runId})`);
}

main().catch((error) => {
  console.error(`\n[SMOKE FAIL] ${error.stack || error.message}`);
  console.error('Full experiment diblokir. Perbaiki penyebabnya dan jalankan kembali melalui main.');
  process.exitCode = 1;
});
