import path from 'node:path';
import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import { loadConfig, validateConfig } from '@/utils/config.ts';
import { buildMatrix, validateMatrix } from '@/utils/matrix.ts';
import { runTrial } from '@/utils/trial/run-trial.ts';
import { RedisProcessCrashProcedure } from '@/procedures/RedisProcessCrashProcedure.ts';

export class LedgerRecoveryGateTreatment extends BaseTreatment {
  async execute({ mitigationConfigPath, factorialConfigPath }: { mitigationConfigPath: string; factorialConfigPath: string }) {
    // 1. Run the mitigation cohort that enables recovery gate behavior.
    this.step('T5 — Ledger-backed recovery gate');

    const { config: mitigationConfig, hash: mitigationHash } = await loadConfig(path.resolve(this.root, mitigationConfigPath));

    const configCheck = validateConfig(mitigationConfig);
    if (!configCheck.valid) throw new Error(`Invalid configuration: ${configCheck.errors.join('; ')}`);
    const mitigationMatrix = buildMatrix(mitigationConfig, { seed: mitigationConfig.matrix.randomizationSeed ?? 'dpop-smoke-default' });

    const matrixCheck = validateMatrix(mitigationMatrix);
    if (!matrixCheck.valid) throw new Error(`Invalid experiment matrix: ${matrixCheck.errors.join('; ')}`);

    const mitigationRun = await this.runWorkspace.create({ config: mitigationConfig, configHash: mitigationHash, configPath: path.resolve(this.root, mitigationConfigPath), matrix: mitigationMatrix, profile: 'rq3' });
    const mitigationResults = [];
    for (const trial of mitigationRun.matrix.trials) {
      mitigationResults.push(await runTrial({
        config: mitigationConfig, trial, runId: mitigationRun.runId, rootDir: this.root,
        failureProcedure: new RedisProcessCrashProcedure(), smoke: false,
      }));
    }
    await this.runWorkspace.finish(mitigationRun, mitigationResults, mitigationConfig);

    // 2. Run the factorial cohort that measures the gate under the matrix factors.
    const { config: factorialConfig, hash: factorialHash } = await loadConfig(path.resolve(this.root, factorialConfigPath));
    const factorialConfigCheck = validateConfig(factorialConfig);
    if (!factorialConfigCheck.valid) throw new Error(`Invalid configuration: ${factorialConfigCheck.errors.join('; ')}`);

    const factorialMatrix = buildMatrix(factorialConfig, { seed: factorialConfig.matrix.randomizationSeed ?? 'dpop-smoke-default' });
    const factorialMatrixCheck = validateMatrix(factorialMatrix);
    if (!factorialMatrixCheck.valid) throw new Error(`Invalid experiment matrix: ${factorialMatrixCheck.errors.join('; ')}`);

    const factorialRun = await this.runWorkspace.create({ config: factorialConfig, configHash: factorialHash, configPath: path.resolve(this.root, factorialConfigPath), matrix: factorialMatrix, profile: 'research-matrix' });
    const factorialResults = [];
    for (const trial of factorialRun.matrix.trials) {
      factorialResults.push(await runTrial({
        config: factorialConfig, trial, runId: factorialRun.runId, rootDir: this.root,
        failureProcedure: new RedisProcessCrashProcedure(), smoke: false,
      }));
    }
    // 3. Finalize both runs and retain their raw trial results.
    await this.runWorkspace.finish(factorialRun, factorialResults, factorialConfig);

    const runs = [
      { runId: mitigationRun.runId, profile: 'rq3', expectedTrials: 80 },
      { runId: factorialRun.runId, profile: 'research-matrix', expectedTrials: 160 },
    ];
    return this.result('T5', runs, { totalExpectedTrials: 240 });
  }
}
