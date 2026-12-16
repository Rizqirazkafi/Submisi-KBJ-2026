import { canonicalJson, sha256 } from '@/utils/config.ts';

export function verifyLedgerText(text: any) {
  const events = [];
  const errors = [];
  let previous = '0'.repeat(64);
  const lines = text.split('\n');
  if (lines.at(-1) === '') lines.pop();
  for (let i = 0; i < lines.length; i += 1) {
    let event;
    try {
      event = JSON.parse(lines[i]);
    } catch (error) {
      errors.push(`line ${i + 1}: invalid JSON (${error.message})`);
      continue;
    }
    const hash = event.eventHash;
    const unsigned = { ...event };
    delete unsigned.eventHash;
    if (event.eventId !== i + 1) errors.push(`line ${i + 1}: non-contiguous eventId`);
    if (event.previousEventHash !== previous) errors.push(`line ${i + 1}: previous hash mismatch`);
    if (hash !== sha256(canonicalJson(unsigned))) errors.push(`line ${i + 1}: event hash mismatch`);
    previous = hash ?? previous;
    events.push(event);
  }
  return { valid: errors.length === 0, errors, events, terminalHash: previous };
}
