// Matches the origin-scoped key written by the native launcher bootstrap.
const launcherSessionKey = 'offlink.launcher.session';

export function hasLauncherSession(): boolean {
  return launcherSession() !== null;
}

function launcherSession(): string | null {
  try {
    const token = sessionStorage.getItem(launcherSessionKey);
    return token && /^[A-Za-z0-9_-]{43}$/.test(token) ? token : null;
  } catch {
    return null;
  }
}

export function localApi(path: string, init?: RequestInit): Promise<Response> {
  const target = new URL(path, location.origin);
  const token = target.origin === location.origin && target.pathname.startsWith('/api/')
    ? launcherSession()
    : null;
  if (!token) return fetch(path, init);
  const headers = new Headers(init?.headers);
  headers.set('Authorization', 'Bearer ' + token);
  return fetch(target, {...init, headers, credentials: 'omit', redirect: 'error'});
}
