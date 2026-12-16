import { BaseTreatment } from '@/treatments/BaseTreatment.ts';
import { RedisProcessCrashTreatment } from '@/treatments/RedisProcessCrashTreatment.ts';
import { LazyFSWriteLossTreatment } from '@/treatments/LazyFSWriteLossTreatment.ts';
import { PrimaryReplicaFailoverTreatment } from '@/treatments/PrimaryReplicaFailoverTreatment.ts';
import { TemporalReplayExposureTreatment } from '@/treatments/TemporalReplayExposureTreatment.ts';
import { LedgerRecoveryGateTreatment } from '@/treatments/LedgerRecoveryGateTreatment.ts';
import type { TreatmentClass, TreatmentDependencies, TreatmentExecutionResult, TreatmentParameters } from '@/types/index.ts';

/** Facade whose method names follow the experiment design diagram. */
export class ExperimentTreatments {
  dependencies: TreatmentDependencies;

  constructor(dependencies: TreatmentDependencies) {
    this.dependencies = dependencies;
  }

  execute(Treatment: TreatmentClass, parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    const treatment = new Treatment(this.dependencies);
    return treatment.execute(parameters);
  }

  redisProcessCrashOrRestart(parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    return this.execute(RedisProcessCrashTreatment, parameters);
  }

  lazyfsWriteLoss(parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    return this.execute(LazyFSWriteLossTreatment, parameters);
  }

  primaryReplicaFailover(parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    return this.execute(PrimaryReplicaFailoverTreatment, parameters);
  }

  temporalReplayExposure(parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    return this.execute(TemporalReplayExposureTreatment, parameters);
  }

  ledgerRecoveryGate(parameters: TreatmentParameters): Promise<TreatmentExecutionResult> {
    return this.execute(LedgerRecoveryGateTreatment, parameters);
  }

  cohort(parameters: { configPath: string; profile: string; title: string }) {
    return new BaseTreatment(this.dependencies).runCohort(parameters);
  }

  lazyfsStartPhase(parameters: { configPath: string }) {
    return new LazyFSWriteLossTreatment(this.dependencies).executeStartPhase(parameters);
  }
}
