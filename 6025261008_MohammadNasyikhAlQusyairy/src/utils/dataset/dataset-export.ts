import { readFile, readdir, writeFile, mkdir, rename, rm } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { buildCsv } from '@/utils/dataset/dataset-csv.ts';
import { EXPORT_FILES } from '@/constants/dataset.ts';

export function exportHash(content: any) {
  return createHash('sha256').update(content).digest('hex');
}

function exportVersionName(version: any) {
  return `export-${String(version).padStart(6, '0')}`;
}

async function readProjection(rawDir: any) {
  const projection: Record<string, string | null> = {};
  for (const name of EXPORT_FILES) {
    try { projection[name] = await readFile(path.join(rawDir, name), 'utf8'); }
    catch (error) {
      if (error.code !== 'ENOENT') throw error;
      projection[name] = null;
    }
  }
  return projection;
}

function projectionMatches(projection: any, contents: any) {
  return EXPORT_FILES.every((name) => projection[name] === contents[name]);
}

async function writeImmutableSnapshot(exportsDir: any, version: any, contents: any, results: any, ledger: any) {
  const snapshotDir = path.join(exportsDir, exportVersionName(version));
  const temporaryDir = path.join(exportsDir, `.tmp-${exportVersionName(version)}-${process.pid}-${Date.now()}`);
  await mkdir(temporaryDir, { recursive: false, mode: 0o700 });
  try {
    const hashes: Record<string, string> = {};
    for (const name of EXPORT_FILES) {
      await writeFile(path.join(temporaryDir, name), contents[name], { flag: 'wx', mode: 0o600 });
      hashes[name] = exportHash(contents[name]);
    }
    const manifest = {
      schemaVersion: 1,
      exportVersion: version,
      createdAt: new Date().toISOString(),
      trialCount: results.length,
      eventCount: ledger.trim() ? ledger.trim().split('\n').length : 0,
      hashes,
    };
    await writeFile(path.join(temporaryDir, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`, { flag: 'wx', mode: 0o600 });
    await rename(temporaryDir, snapshotDir);
    return manifest;
  } catch (error) {
    await rm(temporaryDir, { recursive: true, force: true }).catch(() => { });
    throw error;
  }
}

async function replaceProjectionFile(rawDir: any, name: any, content: any) {
  const temporary = path.join(rawDir, `.${name}.${process.pid}.${Date.now()}.tmp`);
  await writeFile(temporary, content, { flag: 'wx', mode: 0o600 });
  await rename(temporary, path.join(rawDir, name));
}

async function writeExportIndex(exportsDir: any, latestManifest: any) {
  const index = {
    schemaVersion: 1,
    latestExportVersion: latestManifest.exportVersion,
    latestExportDirectory: exportVersionName(latestManifest.exportVersion),
    latestHashes: latestManifest.hashes,
    updatedAt: new Date().toISOString(),
  };
  const temporary = path.join(exportsDir, `.index.${process.pid}.${Date.now()}.tmp`);
  await writeFile(temporary, `${JSON.stringify(index, null, 2)}\n`, { flag: 'wx', mode: 0o600 });
  await rename(temporary, path.join(exportsDir, 'index.json'));
  return index;
}

export async function exportRun(runDir: string) {
  const rawDir = path.join(runDir, 'raw');
  const exportsDir = path.join(rawDir, 'exports');
  await mkdir(rawDir, { recursive: true, mode: 0o700 });
  await mkdir(exportsDir, { recursive: true, mode: 0o700 });

  const entries = await readdir(path.join(runDir, 'trials'), { withFileTypes: true });
  const results = [];
  for (const entry of entries.filter((item) => item.isDirectory()).sort((a, b: any) => a.name.localeCompare(b.name))) {
    try { results.push(JSON.parse(await readFile(path.join(runDir, 'trials', entry.name, 'result.json'), 'utf8'))); }
    catch { }
  }
  const ledger = await readFile(path.join(runDir, 'ledger.jsonl'), 'utf8');
  const contents: Record<string, string> = {
    'trials.jsonl': results.map((result) => JSON.stringify(result)).join('\n') + (results.length ? '\n' : ''),
    'events.jsonl': ledger,
    'dataset.csv': buildCsv(results),
  };

  let index = null;
  try { index = JSON.parse(await readFile(path.join(exportsDir, 'index.json'), 'utf8')); }
  catch (error) { if (error.code !== 'ENOENT') throw error; }

  let latestManifest = null;
  let nextVersion = 1;
  if (index) {
    const latestDir = path.join(exportsDir, index.latestExportDirectory);
    latestManifest = JSON.parse(await readFile(path.join(latestDir, 'manifest.json'), 'utf8'));
    const latestContents: Record<string, string> = {};
    for (const name of EXPORT_FILES) latestContents[name] = await readFile(path.join(latestDir, name), 'utf8');
    const current = await readProjection(rawDir);
    if (!projectionMatches(current, latestContents)) throw new Error('Current raw export projection disagrees with latest immutable snapshot; refusing silent repair');
    if (!projectionMatches(latestContents, contents)) {
      nextVersion = latestManifest.exportVersion + 1;
    } else {
      return { trialRows: results.length, eventBytes: Buffer.byteLength(ledger), outputDir: rawDir, exportVersion: latestManifest.exportVersion, unchanged: true };
    }
  } else {
    const legacy = await readProjection(rawDir);
    const hasLegacy = EXPORT_FILES.some((name) => legacy[name] !== null);
    if (hasLegacy) {
      const legacyContents: Record<string, string> = Object.fromEntries(EXPORT_FILES.map((name) => [name, legacy[name] ?? ''])) as Record<string, string>;
      latestManifest = await writeImmutableSnapshot(exportsDir, 1, legacyContents, [], legacyContents['events.jsonl']);
      if (projectionMatches(legacy, contents)) {
        await writeExportIndex(exportsDir, latestManifest);
        return { trialRows: results.length, eventBytes: Buffer.byteLength(ledger), outputDir: rawDir, exportVersion: 1, unchanged: true };
      }
      nextVersion = 2;
    }
  }

  const newManifest = await writeImmutableSnapshot(exportsDir, nextVersion, contents, results, ledger);
  for (const name of EXPORT_FILES) await replaceProjectionFile(rawDir, name, contents[name]);
  await writeExportIndex(exportsDir, newManifest);
  return { trialRows: results.length, eventBytes: Buffer.byteLength(ledger), outputDir: rawDir, exportVersion: nextVersion, unchanged: false };
}
