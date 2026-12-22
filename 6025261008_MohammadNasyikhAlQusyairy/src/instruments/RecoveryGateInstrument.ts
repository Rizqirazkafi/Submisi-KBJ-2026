import { restoreFromLedger, remainingReplayTtlMs } from '@/utils/recovery-gate.ts';

export class RecoveryGateInstrument {
  static restore(options: any) { return restoreFromLedger(options); }
  static remainingTtl(expiresAtUnixMs: any, nowUnixMs: any) { return remainingReplayTtlMs(expiresAtUnixMs, nowUnixMs); }
}
