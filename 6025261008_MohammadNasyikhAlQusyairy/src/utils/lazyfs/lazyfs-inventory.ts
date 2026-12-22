import { readdir, lstat, readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';

export async function inventoryTree(root: any, prefix: any = ''): Promise<any[]> {
  const result: any[] = [];
  const entries = await readdir(root, { withFileTypes: true });
  for (const entry of entries.sort((a, b: any) => a.name.localeCompare(b.name))) {
    const relative = path.posix.join(prefix, entry.name);
    const full = path.join(root, entry.name);
    const metadata = await lstat(full);
    if (metadata.isSymbolicLink()) result.push({ path: relative, type: 'symlink' });
    else if (metadata.isDirectory()) {
      result.push({ path: relative, type: 'directory' });
      result.push(...await inventoryTree(full, relative));
    } else if (metadata.isFile()) {
      result.push({ path: relative, type: 'file', size: metadata.size, sha256: createHash('sha256').update(await readFile(full)).digest('hex') });
    } else result.push({ path: relative, type: 'other' });
  }
  return result;
}

export function isAllowedRedisPath(relative: any, durability: any) {
  if (relative.startsWith('appendonlydir/')) return ['D2', 'D3'].includes(durability) && /^appendonlydir\/(?:appendonly\.aof\.[0-9]+\.(?:base\.rdb|incr\.aof)|appendonly\.aof\.manifest)$/.test(relative);
  if (relative === 'appendonlydir') return ['D2', 'D3'].includes(durability);
  if (relative === 'dump.rdb') return durability === 'D1';
  if (/^temp-[A-Za-z0-9._-]+$/.test(relative)) return ['D1', 'D2', 'D3'].includes(durability);
  return false;
}
