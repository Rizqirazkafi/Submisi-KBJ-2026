import type { RunWorkspace } from '@/experiment/RunWorkspace.ts';

export type TreatmentDependencies = {
  root: string;
  runWorkspace: RunWorkspace;
  stamp: string;
};

export type TreatmentParameters = {
  [key: string]: string | object | undefined;
};

export type TreatmentClass = {
  new (dependencies: TreatmentDependencies): {
    execute(parameters: TreatmentParameters): Promise<import('./experiment.ts').TreatmentExecutionResult>;
  };
};

