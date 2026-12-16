import path from 'node:path';
import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { RedisProcessCrashProcedure } from '@/procedures/RedisProcessCrashProcedure.ts';

export class TemporalReplayExposureTreatment extends BaseTreatment {
  async execute({ configPath, protocolMatrix }: { configPath: string; protocolMatrix: { execute(outputRelativePath: string): Promise<unknown> } }) {
    // 1. Record the deterministic RQ2 protocol-factor observations.
    this.step('T4 — Temporal replay exposure');
    await protocolMatrix.execute(`results/protocol-matrices/rq2-protocol-${this.stamp}`);

    // 2. Load the temporal exposure matrix and create its run workspace.
    const { config, hash } = await loadConfig(path.resolve(this.root, configPath));
    const configCheck = validateConfig(config);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);
    const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const matrixCheck = validateMatrix(matrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);
    const run = await this.runWorkspace.create({ config, configHash: hash, configPath: path.resolve(this.root, configPath), matrix, profile: 'research-matrix' });

    // 3. Execute every delayed-replay trial with a Redis process crash/restart.
    const results = [];
    for (const trial of run.matrix.trials) {
      results.push(await runTrial({
        config, trial, runId: run.runId, rootDir: this.root,
        failureProcedure: new RedisProcessCrashProcedure(), smoke: false,
      }));
    }
    // 4. Finalize the run and record the temporal exposure results.
    const completed = await this.runWorkspace.finish(run, results, config);
    const runs = [{ runId: run.runId, profile: 'research-matrix', expectedTrials: 210 }];
    return this.result('T4', runs, { ...completed });
  }
}
