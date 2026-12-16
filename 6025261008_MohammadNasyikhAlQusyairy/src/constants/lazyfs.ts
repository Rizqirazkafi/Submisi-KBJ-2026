import path from 'node:path';
import { homedir } from 'node:os';

export const LAZYFS_EXPECTED_COMMIT = '045a0b3a1126725e693934e29d3ba15e08cc39ec';
export const LAZYFS_PATH = path.resolve(process.env.LAZYFS_SOURCE || path.join(homedir(), '.local', 'src', 'lazyfs'));
