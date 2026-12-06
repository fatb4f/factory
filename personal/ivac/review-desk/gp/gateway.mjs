const headers = {
  'Cache-Control': 'private, no-store',
  'Referrer-Policy': 'no-referrer',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'X-Robots-Tag': 'noindex, nofollow',
  'Content-Security-Policy':
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
};
const json = (v, s = 200, extra = {}) =>
  new Response(JSON.stringify(v), {
    status: s,
    headers: { ...headers, 'Content-Type': 'application/json', ...extra },
  });
const hex = (bytes) =>
  Array.from(new Uint8Array(bytes), (x) => x.toString(16).padStart(2, '0')).join('');
const random = (n) => hex(crypto.getRandomValues(new Uint8Array(n)));
const digest = async (text) =>
  hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)));
const cookie = (token, seconds) =>
  '__Host-desk=' + token + '; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=' + seconds;
const deny = () => json({ message: 'Sign-in failed or the temporary password expired.' }, 401);
async function active(req, db, now) {
  const token = (req.headers.get('Cookie') || '').match(
    /(?:^|;\s*)__Host-desk=([a-f0-9]{64})(?:;|$)/,
  )?.[1];
  return token
    ? db
        .prepare('SELECT * FROM accounts WHERE session_hash=? AND session_expires>?')
        .bind(await digest(token), now)
        .first()
    : null;
}
async function gpFetch(req, env) {
  const url = new URL(req.url),
    path = url.pathname,
    now = Math.floor(Date.now() / 1000);
  if (url.hostname !== GP_HOST) return json({}, 404);
  if (req.method === 'GET' && path === '/desk') {
    const account = env.DB && (await active(req, env.DB, now));
    if (!account || account.change_required)
      return new Response(null, { status: 303, headers: { ...headers, Location: '/' } });
  }
  if (req.method === 'GET' && Object.hasOwn(GP_ASSETS, path)) {
    const [type, body] = GP_ASSETS[path];
    return new Response(body, { headers: { ...headers, 'Content-Type': type } });
  }
  if (!env.DB) return json({ message: 'Sign-in temporarily unavailable.' }, 503);
  if (req.method === 'GET' && path === '/api/session') {
    const user = await active(req, env.DB, now);
    return json({ signedIn: !!user, changeRequired: !!user?.change_required });
  }
  if (req.method === 'GET' && path === '/api/packet') {
    const user = await active(req, env.DB, now);
    if (!user || user.change_required) return json({}, 403);
    if (!env.DESK_ORIGIN_AUTH) return json({ message: 'Reading copy unavailable.' }, 503);
    const auth = JSON.parse(env.DESK_ORIGIN_AUTH);
    const upstream = await fetch(GP_ORIGIN + '/api/guest-copy', {
      redirect: 'manual',
      headers: { 'OAI-Sites-Authorization': 'Bearer ' + auth.platform, 'X-Review-Grant': auth.grant },
    });
    if (upstream.status !== 200 || !upstream.headers.get('content-type')?.includes('application/json'))
      return json({ message: 'Reading copy temporarily unavailable.' }, 502);
    return new Response(upstream.body, {
      headers: {
        ...headers,
        'Content-Type': 'application/json',
        'x-snapshot-sha256': upstream.headers.get('x-snapshot-sha256') || '',
      },
    });
  }
  if (
    req.method !== 'POST' ||
    !['/auth/salt', '/auth/sign-in', '/auth/change', '/auth/logout'].includes(path)
  )
    return json({}, 404);
  if (
    req.headers.get('Origin') !== url.origin ||
    !req.headers.get('content-type')?.startsWith('application/json')
  )
    return json({}, 403);
  if (Number(req.headers.get('content-length') || 0) > 2048) return json({}, 413);
  const reader = req.body?.getReader();
  if (!reader) return json({}, 400);
  const chunks = [];
  let length = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    length += value.byteLength;
    if (length > 2048) {
      await reader.cancel();
      return json({}, 413);
    }
    chunks.push(value);
  }
  let body;
  try {
    body = await new Response(new Blob(chunks)).json();
  } catch {
    return json({}, 400);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) return json({}, 400);
  const username = String(body.username || '')
    .trim()
    .toLowerCase();
  if (path === '/auth/salt') {
    if (!/^[a-z0-9_-]{1,48}$/.test(username)) return deny();
    const account = await env.DB.prepare('SELECT salt FROM accounts WHERE username=?')
      .bind(username)
      .first();
    return json({ salt: account?.salt || (await digest('absent:' + username)).slice(0, 32) });
  }
  if (path === '/auth/sign-in') {
    if (!/^[a-z0-9_-]{1,48}$/.test(username) || !/^[a-f0-9]{64}$/.test(body.proof || '')) return deny();
    const account = await env.DB.prepare(
      'UPDATE accounts SET attempts=CASE WHEN window_start<=? THEN 1 ELSE attempts+1 END,window_start=CASE WHEN window_start<=? THEN ? ELSE window_start END WHERE username=? AND (window_start<=? OR attempts<10) RETURNING verifier,change_required,activation_expires',
    )
      .bind(now - 600, now - 600, now, username, now - 600)
      .first();
    if (
      !account ||
      account.verifier !== (await digest(body.proof)) ||
      (account.change_required && account.activation_expires <= now)
    )
      return deny();
    const token = random(32),
      seconds = account.change_required ? 900 : 3600;
    const result = await env.DB.prepare(
      'UPDATE accounts SET session_hash=?,session_expires=?,attempts=0,window_start=0 WHERE username=? AND verifier=?',
    )
      .bind(await digest(token), now + seconds, username, account.verifier)
      .run();
    if (!result.meta.changes) return deny();
    return json({ changeRequired: !!account.change_required }, 200, {
      'Set-Cookie': cookie(token, seconds),
    });
  }
  const user = await active(req, env.DB, now);
  if (path === '/auth/logout') {
    if (user)
      await env.DB.prepare(
        'UPDATE accounts SET session_hash=NULL,session_expires=0 WHERE session_hash=?',
      )
        .bind(user.session_hash)
        .run();
    return json({}, 200, { 'Set-Cookie': cookie('', 0) });
  }
  if (!user || !user.change_required || user.activation_expires <= now) return json({}, 403);
  if (!/^[a-f0-9]{64}$/.test(body.proof || '') || !/^[a-f0-9]{32}$/.test(body.salt || ''))
    return json({}, 400);
  const token = random(32);
  const result = await env.DB.prepare(
    'UPDATE accounts SET verifier=?,salt=?,change_required=0,activation_expires=0,session_hash=?,session_expires=? WHERE session_hash=? AND change_required=1',
  )
    .bind(await digest(body.proof), body.salt, await digest(token), now + 3600, user.session_hash)
    .run();
  if (!result.meta.changes) return deny();
  return json({}, 200, { 'Set-Cookie': cookie(token, 3600) });
}
export default {
  async fetch(req, env) {
    try {
      return await gpFetch(req, env);
    } catch {
      return json({ message: 'Service temporarily unavailable.' }, 503);
    }
  },
};
