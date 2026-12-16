import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { EXPORT_FILES } from '@/constants/dataset.ts';
import { exportHash } from '@/utils/dataset/dataset-export.ts';

function exportVersionName(version: any) {
  return `export-${String(version).padStart(6, '0')}`;
}

export async function validateExportHistory(runDir: any, errors: any = []) {
  const rawDir = path.join(runDir, 'raw');
  const exportsDir = path.join(rawDir, 'exports');
  let index;
  try { index = JSON.parse(await readFile(path.join(exportsDir, 'index.json'), 'utf8')); }
  catch (error) {
    if (error.code === 'ENOENT') return { versioned: false };
    errors.push(`raw export index unavailable or invalid (${error.message})`);
    return { versioned: true, valid: false };
  }

  if (index.schemaVersion !== 1 || !Number.isInteger(index.latestExportVersion) || index.latestExportDirectory !== exportVersionName(index.latestExportVersion)) {
    errors.push('raw export index has invalid schema or latest snapshot path');
    return { versioned: true, valid: false };
  }

  let latestContents: Record<string, string>;
  let latestManifest;
  try {
    const latestDir = path.join(exportsDir, index.latestExportDirectory);
    latestManifest = JSON.parse(await readFile(path.join(latestDir, 'manifest.json'), 'utf8'));
    latestContents = {};
    for (const name of EXPORT_FILES) latestContents[name] = await readFile(path.join(latestDir, name), 'utf8');
  } catch (error) {
    errors.push(`latest immutable export snapshot unavailable (${error.message})`);
    return { versioned: true, valid: false };
  }

  if (latestManifest.exportVersion !== index.latestExportVersion) errors.push('raw export index and latest snapshot version disagree');
  for (const name of EXPORT_FILES) {
    const expectedHash = latestManifest.hashes?.[name];
    if (expectedHash !== exportHash(latestContents[name])) errors.push(`immutable export snapshot hash mismatch: ${name}`);
    if (index.latestHashes?.[name] !== expectedHash) errors.push(`raw export index hash disagrees with snapshot: ${name}`);
    try {
      const current = await readFile(path.join(rawDir, name), 'utf8');
      if (current !== latestContents[name]) errors.push(`current raw projection disagrees with latest immutable snapshot: ${name}`);
    } catch (error) { errors.push(`current raw projection unavailable (${name}): ${error.message}`); }
  }

  const versions = (await readdir(exportsDir, { withFileTypes: true })).filter((entry) => entry.isDirectory() && /^export-\d{6}$/.test(entry.name)).map((entry) => entry.name).sort();
  for (const versionName of versions) {
    const snapshotDir = path.join(exportsDir, versionName);
    try {
      const manifest = JSON.parse(await readFile(path.join(snapshotDir, 'manifest.json'), 'utf8'));
      for (const name of EXPORT_FILES) {
        const content = await readFile(path.join(snapshotDir, name), 'utf8');
        if (manifest.hashes?.[name] !== exportHash(content)) errors.push(`immutable export snapshot hash mismatch: ${versionName}/${name}`);
      }
    } catch (error) { errors.push(`immutable export snapshot invalid: ${versionName} (${error.message})`); }
  }
  if (!versions.includes(index.latestExportDirectory)) errors.push('latest export index points to a missing snapshot');
  return { versioned: true, latestExportVersion: index.latestExportVersion, snapshotCount: versions.length };
}
