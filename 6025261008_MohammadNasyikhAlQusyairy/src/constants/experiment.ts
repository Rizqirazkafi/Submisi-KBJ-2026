export const DURABILITY_PROFILES = Object.freeze([
  { id: 'D1', sourceId: 'D0', name: 'No persistence', appendonly: 'no', save: [] },
  { id: 'D2', sourceId: 'D2', name: 'AOF everysec', appendonly: 'yes', appendfsync: 'everysec' },
  { id: 'D3', sourceId: 'D3', name: 'AOF always', appendonly: 'yes', appendfsync: 'always' },
]);

export const EXPERIMENT_FAILURE_MODELS = Object.freeze([
  { id: 'F1', sourceId: 'F1', name: 'Redis process crash/restart' },
  { id: 'F2', sourceId: 'F2', name: 'LazyFS unsynced-write-loss proxy' },
  { id: 'F3', sourceId: 'F4', name: 'Redis primary/replica failover' },
]);

export const TREATMENT_CONFIGS = Object.freeze({
  primary: 'configs/t1-redis-process-crash.json',
  failureExtension: 'configs/t2-t3-failure-extension.json',
  f2Refinement: 'configs/t2-lazyfs-window-refinement.json',
  f3ReplicaLag: 'configs/t3-replica-lag.json',
  temporal: 'configs/t4-temporal-replay-exposure.json',
  rq3Mitigation: 'configs/t5-ledger-recovery.json',
  rq3Factorial: 'configs/t5-ledger-factorial.json',
  f2StartPhase: 'configs/t2-lazyfs-start-phase.json',
});

export const TREATMENT_PLAN = Object.freeze([
  { id: 'T1', name: 'Redis process crash/restart', datasets: [{ config: 'primary', trials: 120 }] },
  { id: 'T2', name: 'LazyFS write-loss proxy', datasets: [{ config: 'failureExtension', factor: 'F2' }, { config: 'f2Refinement', trials: 120 }] },
  { id: 'T3', name: 'Primary/replica failover', datasets: [{ config: 'failureExtension', factor: 'F4' }, { config: 'f3ReplicaLag', trials: 240 }] },
  { id: 'T4', name: 'Temporal replay exposure', datasets: [{ config: 'temporal', trials: 210 }] },
  { id: 'T5', name: 'Ledger-backed recovery gate', datasets: [{ config: 'rq3Mitigation', trials: 80 }, { config: 'rq3Factorial', trials: 160 }] },
]);

/** Entries of `npm run treatment`. Each entry produces exactly one run directory. */
export const TREATMENT_MENU = Object.freeze([
  { config: 'primary', profile: 'full', trials: 120, title: 'T1 — F1 process crash' },
  { config: 'failureExtension', profile: 'failure-matrix', trials: 240, title: 'T2/T3 — F2 + F3 extension (shared run)' },
  { config: 'f2Refinement', profile: 'research-matrix', trials: 120, title: 'T2 — F2 interval refinement' },
  { config: 'f3ReplicaLag', profile: 'research-matrix', trials: 240, title: 'T3 — F3 controlled replica lag' },
  { config: 'temporal', profile: 'research-matrix', trials: 210, title: 'T4 — Temporal replay exposure' },
  { config: 'rq3Mitigation', profile: 'rq3', trials: 80, title: 'T5 — Ledger A' },
  { config: 'rq3Factorial', profile: 'research-matrix', trials: 160, title: 'T5 — Ledger B' },
  { config: 'f2StartPhase', profile: 'research-matrix', trials: 60, title: 'T2 — D2/F2 start-phase control (baru)' },
] as const);
