import path from 'node:path';
import { readdir, writeFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import readline from 'node:readline/promises';
import { stdin, stdout } from 'node:process';
import { RunWorkspace } from '@/experiment/RunWorkspace.ts';
import { RQ2ProtocolMatrix } from '@/experiment/RQ2ProtocolMatrix.ts';
import { DURABILITY_PROFILES, TREATMENT_CONFIGS, TREATMENT_MENU } from '@/constants/experiment.ts';
import { ExperimentTreatments } from '@/treatments/ExperimentTreatments.ts';

export class DPoPDurabilityExperiment {
  root: string;
  stamp: string;
  runWorkspace: RunWorkspace;
  protocolMatrix: RQ2ProtocolMatrix;
  treatment: ExperimentTreatments;

  constructor({ root = path.resolve(import.meta.dirname, '..') }: any = {}) {
    this.root = root;
    this.stamp = process.env.RUN_ALL_STAMP || this.makeStamp();
    this.runWorkspace = new RunWorkspace(root);
    this.protocolMatrix = new RQ2ProtocolMatrix(root);
    this.treatment = new ExperimentTreatments({
      root: this.root,
      runWorkspace: this.runWorkspace,
      stamp: this.stamp,
    });
  }

  makeStamp() {
    return new Date().toISOString().replaceAll(/[-:.]/g, '');
  }

  async runTests() {
    console.log('\nMenjalankan unit/integration tests...');

    const testFiles = (await readdir(path.join(this.root, 'tests')))
      .filter((file) => file.endsWith('.test.ts'))
      .map((file) => path.join('tests', file));

    const result = spawnSync(process.execPath, ['--import', 'tsx', '--test', ...testFiles], {
      cwd: this.root,
      stdio: 'inherit',
      env: process.env,
    });

    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error('Testing gagal. Eksperimen tidak dijalankan.');
  }

  async runIntegrationSmokeTests() {
    console.log('\nMenjalankan integration smoke tests F2/F4 sebelum eksperimen utama...');
    const result = spawnSync(process.execPath, ['--import', 'tsx', 'scripts/smoke.ts'], {
      cwd: this.root,
      stdio: 'inherit',
      env: process.env,
    });

    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error('Integration smoke tests gagal. Eksperimen utama diblokir.');
  }

  async confirm() {
    if (!stdin.isTTY) throw new Error('Jalankan run-all dari terminal interaktif.');

    const readlineInterface = readline.createInterface({ input: stdin, output: stdout });

    const answer = (await readlineInterface.question(
      '\nJalankan seluruh eksperimen (1.170 trial)? [Y/n] ',
    )).trim().toLowerCase();

    readlineInterface.close();
    return answer === '' || answer === 'y' || answer === 'yes';
  }

  async executeTreatments() {
    const primary = await this.treatment.redisProcessCrashOrRestart({
      configPath: TREATMENT_CONFIGS.primary,
    });

    const lazyfsWriteLoss = await this.treatment.lazyfsWriteLoss({
      extensionConfigPath: TREATMENT_CONFIGS.failureExtension,
      configPath: TREATMENT_CONFIGS.f2Refinement,
    });

    const replicaFailover = await this.treatment.primaryReplicaFailover({
      extensionRun: lazyfsWriteLoss.sharedExtensionRun,
      configPath: TREATMENT_CONFIGS.f3ReplicaLag,
    });

    const temporalReplay = await this.treatment.temporalReplayExposure({
      configPath: TREATMENT_CONFIGS.temporal,
      protocolMatrix: this.protocolMatrix,
    });

    const ledgerRecovery = await this.treatment.ledgerRecoveryGate({
      mitigationConfigPath: TREATMENT_CONFIGS.rq3Mitigation,
      factorialConfigPath: TREATMENT_CONFIGS.rq3Factorial,
    });

    return { primary, lazyfsWriteLoss, replicaFailover, temporalReplay, ledgerRecovery };
  }

  buildExperimentSummary(executed: any) {
    const treatmentResults = [
      executed.primary,
      executed.lazyfsWriteLoss,
      executed.replicaFailover,
      executed.temporalReplay,
      executed.ledgerRecovery,
    ];
    return {
      workflow: 'DPoPDurabilityExperiment',
      stamp: this.stamp,
      plannedTrials: 1170,
      completedAtUtc: new Date().toISOString(),
      treatments: treatmentResults.map(({ sharedExtensionRun, ...result }: any) => result),
      durabilityProfiles: DURABILITY_PROFILES.map(({ id, sourceId }: any) => ({ id, sourceId })),
    };
  }

  async writeExperimentSummary(summary: any) {
    const summaryPath = path.join(
      this.root,
      'results',
      `experiment-summary-${this.stamp}.json`,
    );
    await writeFile(summaryPath, `${JSON.stringify(summary, null, 2)}\n`);
    return summaryPath;
  }

  async askTreatment() {
    if (!stdin.isTTY) throw new Error('Jalankan npm run treatment dari terminal interaktif.');

    console.log('\nPilih treatment:');
    TREATMENT_MENU.forEach((item, index) => console.log(`  ${index + 1}. ${item.title} (${item.trials} trial)`));
    console.log('  0. Batal');

    const readlineInterface = readline.createInterface({ input: stdin, output: stdout });
    try {
      for (;;) {
        const answer = (await readlineInterface.question('Nomor: ')).trim();
        const choice = /^\d+$/.test(answer) ? Number(answer) : -1;
        if (choice === 0) return null;
        if (TREATMENT_MENU[choice - 1]) return TREATMENT_MENU[choice - 1];
        console.log(`Masukkan angka 0-${TREATMENT_MENU.length}.`);
      }
    } finally {
      readlineInterface.close();
    }
  }

  /** Runs one menu entry only: one configuration, one run directory. */
  async runSelectedTreatment() {
    const selected = await this.askTreatment();
    if (!selected) {
      console.log('Dibatalkan.');
      return 0;
    }

    const configPath = TREATMENT_CONFIGS[selected.config];
    // Cohort temporal juga menghasilkan matriks protokol RQ2 (bukan run directory).
    if (selected.config === 'temporal') {
      await this.protocolMatrix.execute(`results/protocol-matrices/rq2-protocol-${this.stamp}`);
    }
    const completed = selected.config === 'f2StartPhase'
      ? await this.treatment.lazyfsStartPhase({ configPath })
      : await this.treatment.cohort({ configPath, profile: selected.profile, title: selected.title });

    const valid = completed.status === 'COMPLETE' && completed.datasetValidation.valid;
    console.log(`\nRun: results/${completed.runId}\nStatus: ${completed.status}, dataset: ${completed.datasetValidation.classification}`);
    return valid ? 0 : 1;
  }

  async main() {
    await this.runTests();
    await this.runIntegrationSmokeTests();
    if (!await this.confirm()) {
      console.log('Dibatalkan. Eksperimen belum dijalankan.');
      return 0;
    }

    const executed = await this.executeTreatments();
    const summary = this.buildExperimentSummary(executed);
    const summaryPath = await this.writeExperimentSummary(summary);

    console.log(`\nEKSPERIMEN SELESAI\nRingkasan: ${path.relative(this.root, summaryPath)}`);
    return 0;
  }
}
