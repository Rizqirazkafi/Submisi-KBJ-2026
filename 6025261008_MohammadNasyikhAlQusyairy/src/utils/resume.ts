import { TERMINAL_TRIAL_STATUSES, RQ2_TEMPORAL_EXPERIMENT_ID } from '@/constants/resume.ts';
import type { ResumeMatrix, ResumeResult } from '@/types/index.ts';

function trialOrdinal(trialId: any) {
  const match = /^trial-(\d{6})$/.exec(trialId ?? '');
  return match ? Number(match[1]) : -1;
}

function baseTrialId(result: any) {
  return result?.factors?.rerunOf ?? result?.trialId;
}

function latestAttempt(candidates: any) {
  return [...candidates].sort((a, b: any) => {
    const ordinalDifference = trialOrdinal(a.trialId) - trialOrdinal(b.trialId);
    if (ordinalDifference !== 0) return ordinalDifference;
    return String(a.finishedAt ?? '').localeCompare(String(b.finishedAt ?? ''));
  }).at(-1);
}


export function planResume(originalMatrix: ResumeMatrix, results: ResumeResult[], { existingTrialIds = [], terminalStatuses = TERMINAL_TRIAL_STATUSES }: { existingTrialIds?: string[]; terminalStatuses?: Set<string> } = {}) {
  if (!Array.isArray(originalMatrix?.trials)) throw new Error('Resume requires a matrix with trials');
  const plannedById = new Map(originalMatrix.trials.map((trial) => [trial.trialId, trial]));
  if (plannedById.size !== originalMatrix.trials.length) throw new Error('Resume matrix contains duplicate trial IDs');

  const attemptsByBase = new Map();
  for (const result of results) {
    const base = baseTrialId(result);
    if (!plannedById.has(base)) continue;
    const list = attemptsByBase.get(base) ?? [];
    list.push(result);
    attemptsByBase.set(base, list);
  }

  let nextOrdinal = Math.max(0, ...results.map((item) => trialOrdinal(item.trialId)), ...originalMatrix.trials.map((item) => trialOrdinal(item.trialId)), ...existingTrialIds.map(trialOrdinal)) + 1;
  const reruns = [];
  const initialTrialIds = new Set();
  const resolved = new Map();

  for (const planned of originalMatrix.trials) {
    const attempts = attemptsByBase.get(planned.trialId) ?? [];
    const latest = latestAttempt(attempts);
    if (latest && terminalStatuses.has(latest.status)) {
      resolved.set(planned.trialId, latest);
      continue;
    }

    if (!latest) {
      reruns.push({ ...planned });
      initialTrialIds.add(planned.trialId);
      continue;
    }

    const rerunTrial = {
      ...planned,
      trialId: `trial-${String(nextOrdinal++).padStart(6, '0')}`,
      rerunOf: planned.trialId,
    };
    reruns.push(rerunTrial);
  }

  return { reruns, initialTrialIds, resolved, nextOrdinal };
}

export function terminalStatusesForExperiment(experimentId: string) {
  return experimentId === RQ2_TEMPORAL_EXPERIMENT_ID
    ? new Set([...TERMINAL_TRIAL_STATUSES, 'INVALID_TRIAL'])
    : TERMINAL_TRIAL_STATUSES;
}

export function deriveRunStatus(originalMatrix: ResumeMatrix, results: ResumeResult[], terminalStatuses: Set<string> = TERMINAL_TRIAL_STATUSES) {

  const plannedIds = new Set(originalMatrix.trials.map((trial) => trial.trialId));

  const latestByBase = new Map();

  for (const result of results) {
    const base = baseTrialId(result);
    if (!plannedIds.has(base)) continue;

    const existing = latestByBase.get(base);
    if (!existing || trialOrdinal(result.trialId) > trialOrdinal(existing.trialId)) latestByBase.set(base, result);
  }

  const allResolved = originalMatrix.trials.every((trial) => terminalStatuses.has(latestByBase.get(trial.trialId)?.status));
  return allResolved ? 'COMPLETE' : 'INCOMPLETE';
}
