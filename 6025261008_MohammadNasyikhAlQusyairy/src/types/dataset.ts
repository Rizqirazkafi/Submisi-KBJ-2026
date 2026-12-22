export type TrialCsvRecord = Record<string, unknown> & {
  factors?: Record<string, unknown>;
  failoverEvidence?: { promotionReply?: unknown };
  serviceDowntimeMs?: unknown;
  acknowledgedReplayStateLost?: unknown;
  replicationLagBytes?: unknown;
};
