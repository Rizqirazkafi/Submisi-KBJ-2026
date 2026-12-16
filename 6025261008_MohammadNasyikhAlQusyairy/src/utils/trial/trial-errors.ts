export function safeErrorDetail(error: unknown): string {
  const candidate = error as { stderr?: unknown; message?: unknown } | null;
  const raw = String(candidate?.stderr || candidate?.message || 'unknown_error').trim();
  const lines = raw.split('\n').filter(Boolean);
  const excerpt = lines.length > 2 ? `${lines[0]} | ${lines.at(-1)}` : lines.join(' | ');
  return (excerpt || 'unknown_error').replace(/\s+/g, ' ').slice(0, 300);
}

export function safeErrorCode(error: unknown): string {
  const detail = safeErrorDetail(error).toLowerCase();
  if (detail.includes('network') && detail.includes('not found')) return 'docker_network_not_found';
  if (detail.includes('permission denied')) return 'permission_denied';
  if (detail.includes('no space left')) return 'disk_full';
  if (detail.includes('refusing')) return 'safety_refusal';
  if (detail.includes('timeout')) return 'timeout';
  if (detail.includes('version mismatch')) return 'redis_version_mismatch';
  if (detail.includes('config mismatch')) return 'redis_config_mismatch';
  return 'infrastructure_error';
}
