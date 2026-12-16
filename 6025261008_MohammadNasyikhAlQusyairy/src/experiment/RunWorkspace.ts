import os from 'node:os';
import path from 'node:path';
import { randomBytes } from 'node:crypto';
import Docker from 'dockerode';
import { mkdir, writeFile } from 'node:fs/promises';
import { LedgerInstrument } from '@/instruments/LedgerInstrument.ts';
import { exportRun, validateRunDataset } from '@/utils/dataset.ts';
import { deriveRunStatus, terminalStatusesForExperiment } from '@/utils/resume.ts';
import type { ExperimentConfig, ExperimentMatrix, ResumeResult, RunWorkspaceHandle } from '@/types/index.ts';

type ManifestOptions = {
  config: ExperimentConfig;
  profile: string;
  matrix: ExperimentMatrix;
  configHash: string;
  configPath: string;
}

type ManifestBuildOptions = ManifestOptions & {
  runId: string;
}

type WorkspaceOptions = ManifestOptions & {
  configHash?: string | null;
  configPath?: string | null;
}

const docker = new Docker();

const makeRunId = () => `run-${new Date().toISOString().replaceAll(/[-:.]/g, '').replace('Z', '')}-${randomBytes(3).toString('hex')}`.toLowerCase();

async function exclusive(file: string, value: unknown) {
  await mkdir(path.dirname(file), { recursive: true, mode: 0o700 });
  await writeFile(file, `${JSON.stringify(value, null, 2)}\n`, { flag: 'wx', mode: 0o600 });
}

async function readDockerVersion() {
  try {
    const version = await docker.version();
    return `${version.Version} (API ${version.ApiVersion})`;
  } catch {
    return 'unavailable';
  }
}

function buildRunManifest({ config, configHash, configPath, profile, matrix, runId }: ManifestBuildOptions) {
  return {
    schemaVersion: 1,
    experimentId: config.experimentId,
    runId,
    title: config.title,
    configHash,
    configPath,
    matrixHash: matrix.matrixHash,
    plannedTrials: matrix.plannedTrials,
    profile,
    purpose: config.purpose ?? 'research',
    redis: config.redis,
    environment: {},
    startedAt: new Date().toISOString(),
    status: 'RUNNING',
  };
}

async function initializeLedger(
  directory: string,
  runId: string,
  config: ExperimentConfig,
  configHash: string,
  matrix: ExperimentMatrix
) {
  const ledger = await new LedgerInstrument(path.join(directory, 'ledger.jsonl')).open();
  await ledger.append({
    experimentId: config.experimentId,
    runId,
    eventType: 'experiment_initialized',
    configHash,
    matrixHash: matrix.matrixHash,
    plannedTrials: matrix.plannedTrials,
  });
  await ledger.append({
    experimentId: config.experimentId,
    runId,
    eventType: 'matrix_initialized',
    matrixHash: matrix.matrixHash,
    plannedTrials: matrix.plannedTrials,
    randomizationSeed: matrix.randomizationSeed,
  });
  await ledger.close();
}

export class RunWorkspace {
  root: string;

  constructor(root: string) { this.root = root; }

  async create({ config, configHash = null, configPath = null, profile, matrix }: WorkspaceOptions): Promise<RunWorkspaceHandle> {
    const runId = makeRunId();
    await mkdir(path.join(this.root, 'results'), { recursive: true, mode: 0o700 });

    const directory = path.join(this.root, 'results', runId);
    await mkdir(directory, { recursive: false, mode: 0o700 });

    const manifest = buildRunManifest({ config, configHash, configPath, profile, matrix, runId });

    manifest.environment = {
      node: process.version,
      docker: await readDockerVersion(),
      platform: `${os.platform()}-${os.arch()}`,
      kernel: os.release(),
      cpus: os.cpus().length,
      totalMemoryBytes: os.totalmem(),
    };

    await exclusive(path.join(directory, 'manifest.json'), manifest);
    await exclusive(path.join(directory, 'config.json'), config);
    await exclusive(path.join(directory, 'matrix.json'), matrix);

    await initializeLedger(directory, runId, config, configHash, matrix);

    return { runId, directory, manifest, matrix };
  }

  async finish(run: RunWorkspaceHandle, results: ResumeResult[], config: ExperimentConfig) {
    run.manifest.finishedAt = new Date().toISOString();

    run.manifest.status = deriveRunStatus(
      run.matrix,
      results,
      terminalStatusesForExperiment(config.experimentId),
    );

    await writeFile(path.join(run.directory, 'manifest.json'), `${JSON.stringify(run.manifest, null, 2)}\n`, { flag: 'w', mode: 0o600 });

    const exported = await exportRun(run.directory);
    const datasetValidation = await validateRunDataset(run.directory);

    await exclusive(path.join(run.directory, 'validation', 'dataset-validation.json'), datasetValidation);

    return { runId: run.runId, status: run.manifest.status, plannedTrials: run.matrix.plannedTrials, exported, datasetValidation, directory: run.directory };
  }
}
