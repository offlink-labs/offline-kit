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

// Revoke on the server before removing the browser copy. A failed request must
// not report logout or discard the credential needed to retry.
export async function signOutLauncher(): Promise<void> {
  const token = launcherSession();
  if (!token) throw new Error('This browser session is unavailable. Open library in Offline Kit to sign in again.');
  const response = await fetch('/api/launcher/logout', {
    method: 'POST', headers: {'Authorization': 'Bearer ' + token},
    credentials: 'omit', redirect: 'error', cache: 'no-store',
  });
  if (!response.ok) throw new Error('Sign out could not be confirmed. Keep this page open and retry, or quit Offline Kit to end its browser sessions.');
  // Another handoff may have replaced this tab's identity while logout awaited.
  const current = launcherSession();
  if (current !== null && current !== token) return;
  // If reading storage failed, we cannot tell which credential a delete would affect.
  if (current === token) {
    try { sessionStorage.removeItem(launcherSessionKey); } catch { /* server revocation still holds */ }
  }
  location.replace('/launcher/signed-out');
}
