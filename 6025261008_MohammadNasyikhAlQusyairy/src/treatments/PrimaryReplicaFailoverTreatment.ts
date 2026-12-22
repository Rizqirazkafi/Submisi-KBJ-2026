import path from 'node:path';
import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import type { ExperimentMatrix } from '@/types/index.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { PrimaryReplicaFailoverProcedure } from '@/procedures/PrimaryReplicaFailoverProcedure.ts';

export class PrimaryReplicaFailoverTreatment extends BaseTreatment {
  async execute({ extensionRun, configPath }: { extensionRun: { runId: string; matrix: ExperimentMatrix }; configPath: string }) {
    // 1. Prepare the F4 source cohort and the replica-lag refinement run.
    this.step('T3 — Redis primary/replica failover');
    const source = {
      runId: extensionRun.runId,
      profile: 'failure-matrix',
      factorFilter: { failureModel: 'F4' },
      expectedTrials: 120
    };
    const { config, hash } = await loadConfig(path.resolve(this.root, configPath));
    const configCheck = validateConfig(config);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);
    const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const matrixCheck = validateMatrix(matrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);

    // 2. Execute every replica-failover trial.
    const run = await this.runWorkspace.create({ config, configHash: hash, configPath: path.resolve(this.root, configPath), matrix, profile: 'research-matrix' });

    const results = [];
    for (const trial of run.matrix.trials) {
      results.push(await runTrial({
        config, trial, runId: run.runId, rootDir: this.root,
        failureProcedure: new PrimaryReplicaFailoverProcedure(), smoke: false,
      }));
    }
    // 3. Finalize the run and retain its raw trial results.
    const completed = await this.runWorkspace.finish(run, results, config);

    const runs = [source, { runId: run.runId, profile: 'research-matrix', expectedTrials: 240 }];
    return this.result('T3', runs, { ...completed, totalExpectedTrials: 360, failureModelAlias: 'F3' });
  }
}
