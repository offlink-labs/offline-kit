import {localApi} from './localApi';

export type Health = {
  status: string;
  drive_status?: string;
  catalog_status?: string;
  model?: string;
  model_available?: boolean;
  model_service_available?: boolean;
  free_bytes?: number;
  total_bytes?: number;
  used_bytes?: number;
};

const catalogLabels: Record<string, string> = {
  ready: 'Catalog available',
  catalog_empty: 'Catalog is empty',
  catalog_missing: 'Catalog missing',
  catalog_unsafe: 'Catalog path unsafe',
  catalog_unreadable: 'Catalog unreadable',
  catalog_incompatible: 'Catalog schema incompatible',
  mount_changed: 'Catalog unavailable',
};

export function driveLabel(health: Health | null) {
  if (!health) return 'Checking drive…';
  if (health.drive_status === 'connected') return 'Drive connected';
  return health.status === 'mount_changed' ? 'Drive unavailable' : 'Drive status unavailable';
}

export function catalogLabel(health: Health | null) {
  return health ? catalogLabels[health.catalog_status ?? health.status] ?? 'Catalog status unavailable'
    : 'Checking catalog…';
}

const recoveryMessages: Record<string, string> = {
  catalog_missing: 'The catalog is missing. Run make index from the Offline Kit folder, then retry.',
  catalog_unsafe: 'The catalog path is unsafe. See Catalog recovery in the Offline Kit troubleshooting guide.',
  catalog_unreadable: 'The catalog cannot be read. See Catalog recovery in the Offline Kit troubleshooting guide.',
  catalog_incompatible: 'The catalog schema is incompatible. Run make index, then make index-verify before retrying.',
  mount_changed: 'The drive is unavailable or has changed. Reconnect the original drive and restart Offline Kit.',
  session_ended: 'Restart Offline Kit and sign in again to restore your browser session.',
  request_timeout: 'Offline Kit took too long to respond. Retry the library check.',
};

export function recoveryMessage(code: string) {
  return recoveryMessages[code] ?? 'The library check failed. Make sure Offline Kit is running, then retry.';
}

export class ReadinessError extends Error {
  constructor(public readonly code: string) {
    super(recoveryMessage(code));
  }
}

export async function readLocal<T>(path: string, controller: AbortController, onResponse?: (response: Response) => void): Promise<T> {
  const signal = controller.signal;
  let timedOut = false;
  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, 8000);
  try {
    const response = await localApi(path, {cache: 'no-store', signal});
    if (!signal.aborted) onResponse?.(response);
    if (!response.ok) {
      if (response.status === 401 || response.status === 403) throw new ReadinessError('session_ended');
      const body = await response.json().catch(() => null);
      throw new ReadinessError(typeof body?.code === 'string' ? body.code : 'unavailable');
    }
    return await response.json() as T;
  } catch (error) {
    if (timedOut) throw new ReadinessError('request_timeout');
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}
