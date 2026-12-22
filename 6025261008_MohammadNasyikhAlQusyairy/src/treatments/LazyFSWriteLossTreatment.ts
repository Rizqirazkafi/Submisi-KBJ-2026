import path from 'node:path';
import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { LazyFSWriteLossProcedure } from '@/procedures/LazyFSWriteLossProcedure.ts';
import { PrimaryReplicaFailoverProcedure } from '@/procedures/PrimaryReplicaFailoverProcedure.ts';

export class LazyFSWriteLossTreatment extends BaseTreatment {
  async execute({ extensionConfigPath, configPath }: { extensionConfigPath: string; configPath: string }) {
    // 1. Present the treatment and load the 240-trial failure extension.
    this.step('T2 — LazyFS unsynced-write-loss proxy');

    const { config: extensionConfig, hash: extensionHash } = await loadConfig(path.resolve(this.root, extensionConfigPath));

    const configCheck = validateConfig(extensionConfig);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);

    const extensionMatrix = buildMatrix(extensionConfig, { seed: extensionConfig.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const matrixCheck = validateMatrix(extensionMatrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);

    // 2. Run F2 and F4 trials from the extension matrix.
    const extensionRun = await this.runWorkspace.create({ config: extensionConfig, configHash: extensionHash, configPath: path.resolve(this.root, extensionConfigPath), matrix: extensionMatrix, profile: 'failure-matrix' });
    const extensionResults = [];
    const procedures = { F2: new LazyFSWriteLossProcedure(), F4: new PrimaryReplicaFailoverProcedure() };
    for (const trial of extensionRun.matrix.trials) {
      extensionResults.push(await runTrial({
        config: extensionConfig, trial, runId: extensionRun.runId, rootDir: this.root,
        failureProcedure: trial.failureModel === 'F2' ? procedures.F2 : procedures.F4, smoke: false,
      }));
    }
    await this.runWorkspace.finish(extensionRun, extensionResults, extensionConfig);

    // 3. Run the LazyFS-only refinement matrix.
    const { config: refinementConfig, hash: refinementHash } = await loadConfig(path.resolve(this.root, configPath));
    const refinementConfigCheck = validateConfig(refinementConfig);
    if (!refinementConfigCheck.valid) throw new Error(`Invalid configuration: ${refinementConfigCheck.errors.join('; ')}`);
    const refinementMatrix = buildMatrix(refinementConfig, { seed: refinementConfig.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const refinementMatrixCheck = validateMatrix(refinementMatrix);

    if (!refinementMatrixCheck.valid) throw new Error(`Invalid experiment matrix: ${refinementMatrixCheck.errors.join('; ')}`);
    const refinementRun = await this.runWorkspace.create({ config: refinementConfig, configHash: refinementHash, configPath: path.resolve(this.root, configPath), matrix: refinementMatrix, profile: 'research-matrix' });
    const refinementResults = [];

    for (const trial of refinementRun.matrix.trials) {
      refinementResults.push(await runTrial({
        config: refinementConfig, trial, runId: refinementRun.runId, rootDir: this.root,
        failureProcedure: new LazyFSWriteLossProcedure(), smoke: false,
      }));
    }
    // 4. Finalize both runs and retain their raw trial results.
    await this.runWorkspace.finish(refinementRun, refinementResults, refinementConfig);

    const runs = [
      { runId: extensionRun.runId, profile: 'failure-matrix', factorFilter: { failureModel: 'F2' }, expectedTrials: 120 },
      { runId: refinementRun.runId, profile: 'research-matrix', expectedTrials: 120 },
    ];
    return this.result('T2', runs, { sharedExtensionRun: extensionRun, totalExpectedTrials: 240 });
  }

  /**
   * D2/F2 start-phase cohort: varies the delay between Redis readiness and the
   * first proof. Not part of the 1,170-trial workflow; run it from the menu.
   */
  executeStartPhase({ configPath }: { configPath: string }) {
    return this.runCohort({ configPath, profile: 'research-matrix', title: 'T2 — D2/F2 Redis start-phase control' });
  }
}
