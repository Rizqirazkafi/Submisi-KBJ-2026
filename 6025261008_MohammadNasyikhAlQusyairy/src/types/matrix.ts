import type { JsonValue } from './common.ts';

export type ProtocolRow = Record<string, JsonValue> & {
  proofLifetimeSeconds: number;
  clockSkewSeconds: number;
  futureIatOffsetSeconds: number;
  bindingCondition: string;
  repetition: number;
  firstAccepted: boolean;
  exactReplayAcceptedAfterStateLoss: boolean;
  remainingReplayWindowMs: number;
  replayRejectionReason: string | null;
  validImmediatelyBeforeExpiry: boolean;
  rejectedAtExpiry: boolean;
};
