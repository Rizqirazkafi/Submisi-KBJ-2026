import { parse } from 'csv-parse/sync';
import { stringify } from 'csv-stringify/sync';
import { REQUIRED_RESULT_FIELDS, RESULT_STATUSES, CSV_HEADERS, SECRET_PATTERNS } from '@/constants/dataset.ts';
import type { TrialCsvRecord } from '@/types/index.ts';

export {
  REQUIRED_RESULT_FIELDS as REQUIRED,
  RESULT_STATUSES as STATUS,
  CSV_HEADERS,
  SECRET_PATTERNS,
};

export function buildCsv(results: TrialCsvRecord[]) {
  const rows = results.map((result) => {
    const values: Record<string, unknown> = {
      ...result,
      durability: result.factors?.durability,
      failureModel: result.factors?.failureModel,
      replicaLagMode: result.factors?.replicaLagMode,
      ackToFaultMs: result.factors?.ackToFaultMs,
      replayStateTtlMs: result.factors?.replayStateTtlMs,
      mitigation: result.factors?.mitigation,
      serviceDowntimeMs: result.serviceDowntimeMs,
      acknowledgedReplayStateLost: result.acknowledgedReplayStateLost,
      replicationLagBytes: result.replicationLagBytes,
      failoverPromotionReply: result.failoverEvidence?.promotionReply,
    };
    return CSV_HEADERS.map((key) => values[key] ?? '');
  });
  return stringify([CSV_HEADERS, ...rows], { quoted: true, record_delimiter: '\n' });
}

export function parseJsonl(text: string, artifact: string, errors: string[]) {
  if (text === '') return [];
  const lines = text.split('\n');
  if (lines.at(-1) === '') lines.pop();
  const records = [];
  for (let i = 0; i < lines.length; i += 1) {
    if (!lines[i]) { errors.push(`${artifact}: blank record at line ${i + 1}`); continue; }
    try { records.push(JSON.parse(lines[i])); }
    catch (error) { errors.push(`${artifact}: invalid JSON at line ${i + 1} (${error.message})`); }
  }
  return records;
}

export function parseCsv(text: string): string[][] {
  return parse(text, {
    bom: true,
    skip_empty_lines: false,
    relax_column_count: false,
    record_delimiter: ['\r\n', '\n', '\r'],
  }) as string[][];
}
