import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { canonicalJson, ORACLE_OUTCOMES } from '@/utils/config.ts';
import { verifyLedgerText } from '@/utils/ledger.ts';
import { REQUIRED_RESULT_FIELDS, RESULT_STATUSES, CSV_HEADERS, SECRET_PATTERNS } from '@/constants/dataset.ts';
import { buildCsv, parseCsv, parseJsonl } from '@/utils/dataset/dataset-csv.ts';
import { checkLedgerConsistency } from '@/utils/dataset/ledger-consistency.ts';
import { validateExportHistory } from '@/utils/dataset/export-history.ts';

export async function validateRunDataset(runDir: any) {
  const errors = [];
  let hasMissingPlannedTrial = false;
  const trialsDir = path.join(runDir, 'trials');
  let entries: any[] = [];
  try { entries = await readdir(trialsDir, { withFileTypes: true }); }
  catch (error) { errors.push(`trials directory unavailable: ${error.message}`); }
  const trialDirs = entries.filter((item) => item.isDirectory()).map((item) => item.name).sort();
  const records = [];
  for (const trialId of trialDirs) {
    const resultPath = path.join(trialsDir, trialId, 'result.json');
    try {
      const result = JSON.parse(await readFile(resultPath, 'utf8'));
      records.push(result);
      for (const field of REQUIRED_RESULT_FIELDS) if (!(field in result)) errors.push(`${trialId}: missing ${field}`);
      if (!RESULT_STATUSES.has(result.status)) errors.push(`${trialId}: invalid status ${result.status}`);
      if (!ORACLE_OUTCOMES.has(result.oracle)) errors.push(`${trialId}: invalid oracle ${result.oracle}`);
      if (result.trialId !== trialId) errors.push(`${trialId}: trial ID does not match directory`);
      if (result.startedAt && result.finishedAt) {
        const started = Date.parse(result.startedAt);
        const finished = Date.parse(result.finishedAt);
        if (!Number.isFinite(started) || !Number.isFinite(finished)) errors.push(`${trialId}: invalid timestamp format`);
        else if (finished < started) errors.push(`${trialId}: invalid timestamp order`);
      }
      for (const pattern of SECRET_PATTERNS) if (pattern.test(JSON.stringify(result))) errors.push(`${trialId}: possible secret material in result`);
    } catch (error) { errors.push(`${trialId}: missing/invalid result (${error.message})`); }
  }

  const ids = new Set();
  const combos = new Set();
  for (const result of records) {
    if (ids.has(result.trialId)) errors.push(`duplicate trial ID ${result.trialId}`);
    ids.add(result.trialId);
    const combo = JSON.stringify(result.factors);
    if (combos.has(combo)) errors.push(`duplicate factor combination ${combo}`);
    combos.add(combo);
    if (['O1', 'O2', 'O3'].includes(result.oracle)) {
      for (const field of ['redisAck', 'httpAck', 'actualAckToFaultMs', 'recoveryDurationMs', 'replayStatus']) {
        if (result[field] === undefined || result[field] === null) errors.push(`${result.trialId}: missing required evidence ${field}`);
      }
    }
  }

  let ledger: { valid: boolean; errors: string[]; events: any[] } = { valid: false, errors: ['ledger.jsonl missing'], events: [] };
  let ledgerText = '';
  try {
    ledgerText = await readFile(path.join(runDir, 'ledger.jsonl'), 'utf8');
    ledger = verifyLedgerText(ledgerText);
  } catch (error) { errors.push(`ledger unavailable: ${error.message}`); }
  if (!ledger.valid) errors.push(...ledger.errors.map((error) => `ledger: ${error}`));

  const recordIds = new Set(records.map((item) => item.trialId));
  const ledgerTrialIds = new Set(ledger.events.map((item) => item.trialId).filter(Boolean));
  for (const id of ledgerTrialIds) if (!recordIds.has(id)) errors.push(`ledger has unexpected trial ${id} without result.json`);
  for (const result of records) checkLedgerConsistency(result, ledger.events.filter((item) => item.trialId === result.trialId), errors);

  let matrix;
  let manifest;
  try { matrix = JSON.parse(await readFile(path.join(runDir, 'matrix.json'), 'utf8')); }
  catch (error) { errors.push(`matrix.json unavailable or invalid (${error.message})`); }
  try { manifest = JSON.parse(await readFile(path.join(runDir, 'manifest.json'), 'utf8')); }
  catch (error) { errors.push(`manifest.json unavailable or invalid (${error.message})`); }
  if (manifest) {
    for (const result of records) {
      if (result.runId !== manifest.runId) errors.push(`${result.trialId}: runId disagrees with manifest`);
      if (result.experimentId !== manifest.experimentId) errors.push(`${result.trialId}: experimentId disagrees with manifest`);
    }
  }
  if (matrix) {
    if (!Array.isArray(matrix.trials)) errors.push('matrix.json has no trials array');
    if (manifest && matrix.matrixHash !== manifest.matrixHash) errors.push('matrix hash disagrees with manifest');
    if (manifest && matrix.plannedTrials !== manifest.plannedTrials) errors.push('planned trial count disagrees with manifest');
    const planned = new Map();
    for (const item of Array.isArray(matrix.trials) ? matrix.trials : []) {
      if (planned.has(item.trialId)) errors.push(`matrix has duplicate trial ID ${item.trialId}`);
      planned.set(item.trialId, item);
    }
    const reruns = new Map(ledger.events.filter((item) => item.eventType === 'resume_rerun_created' && item.trialId).map((item) => [item.trialId, item.rerunOf]));
    for (const [trialId] of planned) {
      if (!recordIds.has(trialId)) {
        errors.push(`planned trial ${trialId} has no result record`);
        hasMissingPlannedTrial = true;
      }
    }
    for (const result of records) {
      let expected = planned.get(result.trialId);
      let isRerun = false;
      if (!expected && reruns.has(result.trialId)) {
        expected = planned.get(reruns.get(result.trialId));
        isRerun = true;
        if (!expected) errors.push(`${result.trialId}: resume references unknown planned trial ${reruns.get(result.trialId)}`);
        if (result.factors?.rerunOf !== reruns.get(result.trialId)) errors.push(`${result.trialId}: rerunOf disagrees with resume ledger`);
      }
      if (!expected) {
        errors.push(`${result.trialId}: unexpected trial record absent from matrix and resume ledger`);
        continue;
      }
      for (const key of Object.keys(expected)) {
        if (isRerun && key === 'trialId') continue;
        if (result.factors?.[key] !== expected[key]) errors.push(`${result.trialId}: factor ${key} disagrees with planned matrix`);
      }
    }
  }

  let rawTrialsText;
  try { rawTrialsText = await readFile(path.join(runDir, 'raw', 'trials.jsonl'), 'utf8'); }
  catch (error) { errors.push(`raw/trials.jsonl unavailable: ${error.message}`); rawTrialsText = ''; }
  const rawTrials = parseJsonl(rawTrialsText, 'raw/trials.jsonl', errors);
  const rawIds = new Set();
  for (const result of rawTrials) {
    if (rawIds.has(result.trialId)) errors.push(`raw/trials.jsonl: duplicate trial ID ${result.trialId}`);
    rawIds.add(result.trialId);
  }
  for (const result of records) {
    const exported = rawTrials.find((item) => item.trialId === result.trialId);
    if (!exported) errors.push(`${result.trialId}: missing from raw/trials.jsonl`);
    else if (canonicalJson(exported) !== canonicalJson(result)) errors.push(`${result.trialId}: raw JSONL record disagrees with result.json`);
  }
  for (const result of rawTrials) if (!recordIds.has(result.trialId)) errors.push(`raw/trials.jsonl has unexpected trial ${result.trialId}`);

  try {
    const rawEvents = await readFile(path.join(runDir, 'raw', 'events.jsonl'), 'utf8');
    if (rawEvents !== ledgerText) errors.push('raw/events.jsonl disagrees with canonical ledger.jsonl');
  } catch (error) { errors.push(`raw/events.jsonl unavailable: ${error.message}`); }

  try {
    const csvText = await readFile(path.join(runDir, 'raw', 'dataset.csv'), 'utf8');
    const rows = parseCsv(csvText);
    if (!rows.length || canonicalJson(rows[0]) !== canonicalJson(CSV_HEADERS)) errors.push('raw/dataset.csv has unexpected headers');
    else {
      const csvIds = new Set();
      const trialIdIndex = CSV_HEADERS.indexOf('trialId');
      for (const row of rows.slice(1)) {
        if (row.length !== CSV_HEADERS.length) errors.push('raw/dataset.csv has a row with an invalid column count');
        const id = row[trialIdIndex];
        if (csvIds.has(id)) errors.push(`raw/dataset.csv: duplicate trial ID ${id}`);
        csvIds.add(id);
      }
    }
    if (csvText !== buildCsv(records)) errors.push('raw/dataset.csv disagrees with canonical result records/JSONL values');
  } catch (error) { errors.push(`raw/dataset.csv unavailable or invalid (${error.message})`); }

  await validateExportHistory(runDir, errors);

  const counts: Record<string, number> = { O1: 0, O2: 0, O3: 0, O4: 0, O5: 0 };
  for (const result of records) if (Object.hasOwn(counts, result.oracle)) counts[result.oracle] += 1;
  const infrastructureFailures = records.filter((item) => item.oracle === 'O4' || item.status === 'INFRA_FAILURE' || item.status === 'CLEANUP_FAILURE').length;
  const classified = errors.length === 0 ? 'VALID' : records.length === 0 || hasMissingPlannedTrial ? 'INCOMPLETE' : 'INVALID';
  return {
    schemaVersion: 1,
    classification: classified,
    valid: classified === 'VALID',
    structuralValidityOnly: true,
    researchConclusion: 'NOT_ASSESSED_BY_STRUCTURAL_VALIDATION',
    trialCount: records.length,
    eventCount: ledger.events.length,
    outcomeCounts: counts,
    infrastructureFailureCount: infrastructureFailures,
    errors,
  };
}
