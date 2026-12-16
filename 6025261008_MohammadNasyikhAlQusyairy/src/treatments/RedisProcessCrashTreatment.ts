import path from 'node:path';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { RedisProcessCrashProcedure } from '@/procedures/RedisProcessCrashProcedure.ts';
import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import { ResumeResult } from '@/types/resume.ts';

export class RedisProcessCrashTreatment extends BaseTreatment {
  async execute({ configPath }: { configPath: string }) {
    // 1. Present the treatment and load its validated matrix.
    this.step('T1 — Redis process crash/restart');

    const { config: config, hash } = await loadConfig(path.resolve(this.root, configPath));

    const configCheck = validateConfig(config);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);

    const matrix = buildMatrix(config, { seed: config.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const matrixCheck = validateMatrix(matrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);

    // 2. Create an isolated run workspace for the matrix.
    const run = await this.runWorkspace.create({ config, configHash: hash, configPath: path.resolve(this.root, configPath), matrix, profile: 'full' });

    // 3. Execute every trial with the Redis process-crash procedure.
    const results: ResumeResult[] = [];
    const totalTrials = run.matrix.trials.length;
    let trialNumber = 0;
    for (const trial of run.matrix.trials) {
      trialNumber += 1;
      console.log(`[T1] Trial ${trialNumber}/${totalTrials} (${trial.trialId}) started`);
      const result = await runTrial({
        config, trial, runId: run.runId, rootDir: this.root,
        failureProcedure: new RedisProcessCrashProcedure(), smoke: false,
      });
      results.push(result);
      console.log(`[T1] Trial ${trialNumber}/${totalTrials} (${trial.trialId}) finished: ${result.status}`);
    }

    // 4. Finish the run and record the completed trial results.
    const completed = await this.runWorkspace.finish(run, results, config);
    const runs = [{ runId: run.runId, profile: 'full', expectedTrials: matrix.plannedTrials }];
    return this.result('T1', runs, { ...completed });
  }
}
