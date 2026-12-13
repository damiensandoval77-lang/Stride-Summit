// No client-supplied account ID is accepted. Privileged keys remain server-side.
// The database session-security gate must be installed before this function.
export type DeleteAccountConfig = {
  url: string;
  publishableKey: string;
  serviceRoleKey: string;
  allowedOrigins: readonly string[];
};
export function createDeleteAccountHandler(config: DeleteAccountConfig, fetcher: typeof fetch = fetch) {
  return async function handle(request: Request): Promise<Response> {
    const origin = request.headers.get('origin');
    const allowedOrigin = origin !== null && config.allowedOrigins.includes(origin) ? origin : null;
    const cors: Record<string, string> = {
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'authorization, apikey, content-type, x-client-info',
      'Cache-Control': 'no-store',
      'Vary': 'Origin',
    };
    if (allowedOrigin) cors['Access-Control-Allow-Origin'] = allowedOrigin;
    const reply = (status: number, value: unknown) => new Response(JSON.stringify(value), {
      status, headers: { ...cors, 'Content-Type': 'application/json' },
    });
    if (!allowedOrigin) return reply(403, { error: 'Origin not allowed' });
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    if (request.method !== 'POST') return reply(405, { error: 'POST required' });
    if (!config.url || !config.publishableKey || !config.serviceRoleKey) return reply(503, { error: 'Account deletion is not configured' });
    const authorization = request.headers.get('authorization') || '';
    if (!/^Bearer [A-Za-z0-9._~-]{8,16000}$/.test(authorization)) return reply(401, { error: 'Sign in first' });
    if (!(request.headers.get('content-type') || '').startsWith('application/json')) return reply(415, { error: 'JSON required' });
    const length = Number(request.headers.get('content-length') || 0);
    if (length > 2048) return reply(413, { error: 'Request too large' });
    let body: { password?: unknown; confirmation?: unknown };
    try {
      const raw = await request.text();
      if (raw.length > 2048) return reply(413, { error: 'Request too large' });
      body = JSON.parse(raw);
    } catch { return reply(400, { error: 'Invalid request' }); }
    if (!body || body.confirmation !== 'DELETE' || typeof body.password !== 'string' || !body.password || body.password.length > 128) {
      return reply(400, { error: 'Current password and DELETE confirmation are required' });
    }
    const call = (path: string, method: string, token: string, key: string, payload?: unknown) => fetcher(config.url + path, {
      method,
      headers: { apikey: key, ...(token ? { Authorization: token } : {}), 'Content-Type': 'application/json' },
      body: payload === undefined ? undefined : JSON.stringify(payload),
      redirect: 'error',
      signal: AbortSignal.timeout(20000),
    });
    try {
      // Auth validates the actual bearer token; no decoding-only authorization.
      const checked = await call('/auth/v1/user', 'GET', authorization, config.publishableKey);
      if (!checked.ok) return reply(401, { error: 'Sign in again before deleting this account' });
      const user = await checked.json();
      if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(user?.id || '') || typeof user.email !== 'string' || !user.email) {
        return reply(401, { error: 'A verified password account is required' });
      }
      // Reject JWTs belonging to sessions already logged out/revoked.
      const session = await call('/rest/v1/rpc/stride_session_active', 'POST', authorization, config.publishableKey, {});
      if (!session.ok) return reply(503, { error: 'Account session verification is unavailable' });
      if (await session.json() !== true) return reply(401, { error: 'Sign in again before deleting this account' });
      // Reauthentication is against the email returned by Auth, never the body.
      const reauth = await call('/auth/v1/token?grant_type=password', 'POST', '', config.publishableKey, { email: user.email, password: body.password });
      if (!reauth.ok) return reply(reauth.status === 429 ? 429 : 403, { error: 'Current password could not be verified' });
      const fresh = await reauth.json();
      if (fresh.user?.id !== user.id || typeof fresh.access_token !== 'string') return reply(403, { error: 'Account reauthentication failed' });
      // Revoke refresh tokens before deleting the Auth user. RLS also checks
      // auth.sessions, so outstanding JWTs cannot read or restore a snapshot.
      const revoked = await call('/auth/v1/logout?scope=global', 'POST', 'Bearer ' + fresh.access_token, config.publishableKey);
      if (!revoked.ok) return reply(503, { error: 'Session revocation failed; the account was not deleted' });
      const deleted = await call('/auth/v1/admin/users/' + encodeURIComponent(user.id), 'DELETE', 'Bearer ' + config.serviceRoleKey, config.serviceRoleKey);
      if (!deleted.ok) return reply(503, { error: 'Account deletion was not confirmed. Sign in and retry.' });
      // stride_snapshots references auth.users with ON DELETE CASCADE.
      return reply(200, { deleted: true, localDataRetained: true });
    } catch {
      // Never log bodies, passwords, keys, tokens, email addresses or snapshots.
      return reply(503, { error: 'Account deletion was not confirmed. Reconnect and check your account.' });
    }
  };
}
