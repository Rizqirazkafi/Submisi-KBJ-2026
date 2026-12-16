import type { JsonObject } from './common.ts';

export type ResumeResult = JsonObject & {
  trialId: string;
  status: string;
  rerunOf?: string;

};
