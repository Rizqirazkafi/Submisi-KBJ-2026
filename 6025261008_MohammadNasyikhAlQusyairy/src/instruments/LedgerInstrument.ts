import { open, readFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { canonicalJson, sha256 } from '@/utils/config.ts';
import { verifyLedgerText } from '@/utils/ledger.ts';
import type { LedgerEvent, LedgerRecord } from '@/types/index.ts';

export class LedgerInstrument {
  filePath: string;
  handle: any;
  sequence: number;
  previousHash: string;

  static verify(text: string) { return verifyLedgerText(text); }

  constructor(filePath: string) {
    this.filePath = filePath;
    this.handle = null;
    this.sequence = 0;
    this.previousHash = '0'.repeat(64);
  }

  async open({ create = true }: any = {}) {
    await mkdir(path.dirname(this.filePath), { recursive: true, mode: 0o700 });
    try {
      const existing = await readFile(this.filePath, 'utf8');
      const checked = verifyLedgerText(existing);
      if (!checked.valid) throw new Error(`Ledger integrity failure: ${checked.errors.join('; ')}`);
      this.sequence = checked.events.length;
      this.previousHash = checked.events.at(-1)?.eventHash ?? '0'.repeat(64);
      this.handle = await open(this.filePath, 'a', 0o600);
    } catch (error) {
      if (error.code !== 'ENOENT' || !create) throw error;
      this.handle = await open(this.filePath, 'wx', 0o600);
      await this.handle.sync();
    }
    return this;
  }

  async append(event: LedgerEvent, { sync = true }: { sync?: boolean } = {}) {
    if (!this.handle) throw new Error('Ledger is not open');
    const record: LedgerRecord & LedgerEvent = {
      ...event,
      eventId: ++this.sequence,
      wallTimestamp: event.wallTimestamp ?? new Date().toISOString(),
      monotonicTimestampNs: event.monotonicTimestampNs ?? process.hrtime.bigint().toString(),
      previousEventHash: this.previousHash,
    };
    const unsigned = canonicalJson(record);
    record.eventHash = sha256(unsigned);
    const line = `${canonicalJson(record)}\n`;
    try {
      await this.handle.writeFile(line);
      if (sync) await this.handle.sync();
    } catch (error) {
      this.sequence -= 1;
      throw new Error(`Ledger append/sync failed; trial must stop: ${error.message}`, { cause: error });
    }
    this.previousHash = record.eventHash;
    return record;
  }

  async close() {
    if (!this.handle) return;
    await this.handle.sync();
    await this.handle.close();
    this.handle = null;
  }
}
