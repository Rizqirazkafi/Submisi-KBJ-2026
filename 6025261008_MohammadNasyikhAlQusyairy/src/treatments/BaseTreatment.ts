import path from 'node:path';
import type { RunWorkspace } from '@/experiment/RunWorkspace.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { RedisProcessCrashProcedure } from '@/procedures/RedisProcessCrashProcedure.ts';
import { LazyFSWriteLossProcedure } from '@/procedures/LazyFSWriteLossProcedure.ts';
import { PrimaryReplicaFailoverProcedure } from '@/procedures/PrimaryReplicaFailoverProcedure.ts';
import type { ResumeResult } from '@/types/index.ts';

const FAILURE_PROCEDURES = {
  F1: RedisProcessCrashProcedure,
  F2: LazyFSWriteLossProcedure,
  F4: PrimaryReplicaFailoverProcedure,
};

/** Shared state and console output for experiment treatments. */
export class BaseTreatment {
  root: string;
  runWorkspace: RunWorkspace;
  stamp: string;

  constructor(dependencies: { root: string; runWorkspace: RunWorkspace; stamp: string }) {
    Object.assign(this, dependencies);
  }

  step(title: string) {
    console.log(`\n${'='.repeat(72)}\n${title}\n${'='.repeat(72)}`);
  }

  result(treatmentId: string, runs: unknown[], metadata: Record<string, unknown> = {}) {
    return { treatmentId, runs, ...metadata };
  }

  /** Runs exactly one configuration file, which produces exactly one results/run-* directory. */
  async runCohort({ configPath, profile, title }: { configPath: string; profile: string; title: string }) {
    this.step(title);
    const absolute = path.resolve(this.root, configPath);
    const { config, hash } = await loadConfig(absolute);
    const configCheck = validateConfig(config);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);
    const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const matrixCheck = validateMatrix(matrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);

    const run = await this.runWorkspace.create({ config, configHash: hash, configPath: absolute, matrix, profile });
    const results: ResumeResult[] = [];
    const total = run.matrix.trials.length;
    for (const [index, trial] of run.matrix.trials.entries()) {
      const result = await runTrial({
        config, trial, runId: run.runId, rootDir: this.root,
        failureProcedure: new FAILURE_PROCEDURES[trial.failureModel as keyof typeof FAILURE_PROCEDURES](),
        smoke: false,
      });
      results.push(result);
      console.log(`Trial ${index + 1}/${total} (${trial.trialId}): ${result.status} ${result.oracle}`);
    }
    return this.runWorkspace.finish(run, results, config);
  }
}
