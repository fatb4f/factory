import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { createHash, pbkdf2Sync, randomBytes } from 'node:crypto';
import fs from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const gateway = (await import(pathToFileURL(resolve(process.argv[2])))).default;
const owner = (await import('../dist/server/index.js')).default;
const sql = new DatabaseSync(':memory:');
sql.exec(await fs.readFile('gp/schema.sql', 'utf8'));
const DB = {
  prepare(s) {
    return {
      bind(...values) {
        const q = sql.prepare(s);
        return {
          first: async () => q.get(...values),
          run: async () => ({ meta: { changes: q.run(...values).changes } }),
        };
      },
    };
  },
};
const sha = (s) => createHash('sha256').update(s).digest('hex');
const salt = randomBytes(16).toString('hex'),
  pass = 'Invented single-use test only',
  proof = (p) => pbkdf2Sync(p, Buffer.from(salt, 'hex'), 600000, 32, 'sha256').toString('hex');
const user = 'fixture',
  first = proof(pass),
  second = proof('Example chosen by fixture user');
sql
  .prepare('INSERT INTO accounts(username,salt,verifier,activation_expires) VALUES(?,?,?,?)')
  .run(user, salt, sha(first), 2 ** 31);
const env = { DB, DESK_ORIGIN_AUTH: JSON.stringify({ platform: 'test', grant: 'example' }) },
  origin = 'https://gp.example.test';
const data = {
  format: 'review-desk/1',
  label: 'Invented fixture',
  asOf: '2001-01-01',
  sections: {
    Timeline: [
      {
        id: 'event/1',
        title: 'Appointment example',
        date: '2001-01-01',
        sort: '2001-01-01',
        status: 'unverified',
      },
    ],
    Documents: [],
  },
};
const dig = sha(JSON.stringify(data));
const ownerEnv = {
  OWNER_EMAIL: 'owner@example.test',
  GP_SNAPSHOT: dig,
  GP_READ_SECRET: 'example',
  BUCKET: {
    get: async (k) =>
      k === 'snapshots/' + dig ? { json: async () => data, body: JSON.stringify(data) } : null,
  },
};
const callOwner = (path, options) =>
  owner.fetch(new Request('https://desk.example' + path, options), ownerEnv);
globalThis.fetch = async (url, init) => callOwner(new URL(url).pathname, init);
async function req(path, { body, cookie, otherOrigin, host = origin } = {}) {
  const headers = {};
  if (cookie) headers.Cookie = cookie;
  if (body) {
    headers.Origin = otherOrigin || origin;
    headers['Content-Type'] = 'application/json';
  }
  return gateway.fetch(
    new Request(host + path, {
      method: body ? 'POST' : 'GET',
      headers,
      body: body ? JSON.stringify(body) : undefined,
    }),
    env,
  );
}
const cookieOf = (r) => r.headers.get('set-cookie').split(';')[0];
assert.equal((await req('/api/packet')).status, 403);
assert.equal((await req('/desk')).status, 303);
assert.equal((await req('/api/packet', { host: 'https://unbound.example' })).status, 404);
assert.equal(
  (
    await req('/auth/sign-in', {
      body: { username: user, proof: first },
      otherOrigin: 'https://other.example',
    })
  ).status,
  403,
);
assert.equal(
  (await req('/auth/sign-in', { body: { username: user, proof: '0'.repeat(64) } })).status,
  401,
);
assert.equal((await (await req('/auth/salt', { body: { username: user } })).json()).salt, salt);
const login = await req('/auth/sign-in', { body: { username: user, proof: first } });
assert.equal(login.status, 200);
const change = cookieOf(login);
assert.match(login.headers.get('set-cookie'), /HttpOnly; Secure; SameSite=Strict/);
assert.equal((await req('/api/packet', { cookie: change })).status, 403);
const rotated = await req('/auth/change', { cookie: change, body: { salt, proof: second } });
assert.equal(rotated.status, 200);
const session = cookieOf(rotated);
assert.equal((await req('/api/packet', { cookie: change })).status, 403);
assert.equal((await req('/auth/sign-in', { body: { username: user, proof: first } })).status, 401);
assert.equal((await (await req('/api/packet', { cookie: session })).json()).label, data.label);
const readerHtml = await (await req('/desk', { cookie: session })).text();
const ownerHtml = await (await callOwner('/')).text();
for (const html of [ownerHtml, readerHtml]) {
  assert.match(html, /Sequela Matrix/);
  assert.match(html, /Collections Browser/);
  assert.doesNotMatch(html, /<aside/);
}
assert.doesNotMatch(readerHtml, /id="import"|id="snapshot"/);
assert.match(ownerHtml, /id="import"/);
const readerJs = await (await req('/desk.js', { cookie: session })).text();
const ownerJs = await (await callOwner('/desk.js')).text();
assert.match(readerJs, /renderMatrix/);
assert.doesNotMatch(readerJs, /api\/snapshots/);
assert.match(ownerJs, /api\/snapshots/);
assert.equal((await req('/api/snapshots', { cookie: session, body: { test: true } })).status, 404);
assert.equal((await req('/auth/logout', { cookie: session, body: {} })).status, 200);
assert.equal((await req('/api/packet', { cookie: session })).status, 403);
assert.equal((await req('/auth/sign-in', { body: { username: user, proof: second } })).status, 200);
sql.prepare('UPDATE accounts SET change_required=1,activation_expires=0').run();
assert.equal((await req('/auth/sign-in', { body: { username: user, proof: second } })).status, 401);
for (let i = 0; i < 12; i++)
  await req('/auth/sign-in', { body: { username: user, proof: '0'.repeat(64) } });
assert.equal(sql.prepare('SELECT attempts FROM accounts').get().attempts, 10);
async function rpc(method, params, authenticated) {
  const headers = { 'content-type': 'application/json' };
  if (authenticated) headers['oai-authenticated-user-email'] = ownerEnv.OWNER_EMAIL;
  return callOwner('/mcp', {
    method: 'POST',
    headers,
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
  });
}
assert.equal((await callOwner('/api/guest-copy')).status, 403);
assert.equal(
  (await rpc('tools/call', { name: 'fetch', arguments: { id: 'event/1' } }, false)).status,
  403,
);
assert.equal((await (await rpc('tools/list', {}, false)).json()).result.tools.length, 3);
assert.equal(
  JSON.parse(
    (
      await (
        await rpc('tools/call', { name: 'search', arguments: { query: 'appointment' } }, true)
      ).json()
    ).result.content[0].text,
  ).results[0].id,
  'event/1',
);
assert.equal(
  JSON.parse(
    (await (await rpc('tools/call', { name: 'views', arguments: {} }, true)).json()).result.content[0]
      .text,
  ).views.length,
  6,
);
assert.equal(
  JSON.parse(
    (await (await rpc('tools/call', { name: 'fetch', arguments: { id: 'event/1' } }, true)).json())
      .result.content[0].text,
  ).id,
  'event/1',
);
console.log(
  'Passed GP sign-in, forced rotation, credential replay, read-only access, logout, expiry, rate limiting and authenticated MCP view/search/fetch checks.',
);
const unauthenticated = await callOwner('/api/snapshots');
assert.equal(unauthenticated.status, 403);
const save = (body) =>
  callOwner('/api/snapshots', {
    method: 'POST',
    body: JSON.stringify(body),
    headers: {
      origin: 'https://desk.example',
      'content-type': 'application/json',
      'oai-authenticated-user-email': ownerEnv.OWNER_EMAIL,
    },
  });
assert.equal((await save({ ...data, desk: { version: 'untrusted' } })).status, 422);
assert.equal(
  (
    await save({
      ...data,
      sections: { Timeline: [{ ...data.sections.Timeline[0], links: ['absent'] }] },
    })
  ).status,
  422,
);
