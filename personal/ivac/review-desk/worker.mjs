const privateHeaders = {
  'cache-control': 'private, no-store',
  'referrer-policy': 'no-referrer',
  'x-content-type-options': 'nosniff',
  'x-robots-tag': 'noindex, nofollow',
};
const reply = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { ...privateHeaders, 'content-type': 'application/json' },
  });
const limit = 30 * 1024 * 1024;
export default {
  async fetch(req, env) {
    const url = new URL(req.url),
      path = url.pathname,
      method = req.method;
    if (method === 'GET' && Object.hasOwn(ASSETS, path)) {
      const [type, content] = ASSETS[path];
      return new Response(content, {
        headers: {
          ...privateHeaders,
          'content-type': type,
          'content-security-policy':
            "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'",
        },
      });
    }
    const owner =
      Boolean(env.OWNER_EMAIL) &&
      req.headers.get('oai-authenticated-user-email')?.toLowerCase() === env.OWNER_EMAIL.toLowerCase();
    if (path === '/mcp') return mcp(req, env, owner);
    if (path === '/api/guest-copy') return guestCopy(req, env);
    if (!path.startsWith('/api/snapshots')) return reply({}, 404);
    const service =
      Boolean(env.IMPORT_TOKEN) && req.headers.get('x-desk-import-token') === env.IMPORT_TOKEN;
    if (!(owner || service)) return reply({}, 403);
    const root = 'snapshots/';
    if (path === '/api/snapshots' && method === 'GET') {
      let cursor;
      const all = [];
      do {
        const page = await env.BUCKET.list({ prefix: root, include: ['customMetadata'], cursor });
        all.push(
          ...page.objects.map((o) => ({
            id: o.key.slice(root.length),
            label: o.customMetadata?.label || 'Snapshot',
            at: o.uploaded,
          })),
        );
        cursor = page.truncated ? page.cursor : undefined;
      } while (cursor);
      return reply(all.sort((a, b) => new Date(b.at) - new Date(a.at)));
    }
    if (path === '/api/snapshots' && method === 'POST') {
      if (!service && req.headers.get('origin') !== url.origin) return reply({}, 403);
      if (!req.headers.get('content-type')?.startsWith('application/json')) return reply({}, 415);
      if (Number(req.headers.get('content-length')) > limit) return reply({}, 413);
      const reader = req.body?.getReader();
      if (!reader) return reply({}, 400);
      const chunks = [];
      let n = 0;
      while (true) {
        const p = await reader.read();
        if (p.done) break;
        n += p.value.length;
        if (n > limit) {
          await reader.cancel();
          return reply({}, 413);
        }
        chunks.push(p.value);
      }
      const bytes = await new Blob(chunks).arrayBuffer();
      let data;
      try {
        data = JSON.parse(new TextDecoder().decode(bytes));
      } catch {
        return reply({}, 400);
      }
      if (
        data?.format !== 'review-desk/1' ||
        typeof data.label !== 'string' ||
        !data.label.trim() ||
        data.label.length > 100 ||
        !data.sections ||
        Array.isArray(data.sections) ||
        typeof data.sections !== 'object'
      )
        return reply({}, 422);
      const ids = new Set();
      for (const group of Object.values(data.sections)) {
        if (!Array.isArray(group)) return reply({}, 422);
        for (const r of group) {
          if (!r || typeof r.id !== 'string' || typeof r.title !== 'string' || ids.has(r.id))
            return reply({}, 422);
          ids.add(r.id);
        }
      }
      for (const group of Object.values(data.sections))
        for (const r of group)
          if (!Array.isArray(r.links ?? []) || (r.links ?? []).some((id) => !ids.has(id)))
            return reply({}, 422);
      if (!validMatrix(data, ids)) return reply({}, 422);
      const id = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (b) =>
        b.toString(16).padStart(2, '0'),
      ).join('');
      const stored = await env.BUCKET.put(root + id, bytes, {
        onlyIf: { etagDoesNotMatch: '*' },
        customMetadata: { label: data.label },
        httpMetadata: { contentType: 'application/json' },
      });
      return reply({ id, records: ids.size }, stored ? 201 : 200);
    }
    const match = /^\/api\/snapshots\/([a-f0-9]{64})$/.exec(path);
    if (match && ['HEAD', 'GET'].includes(method)) {
      if (method === 'GET' && !owner) return reply({}, 403);
      const o =
        method === 'HEAD'
          ? await env.BUCKET.head(root + match[1])
          : await env.BUCKET.get(root + match[1]);
      if (!o) return reply({}, 404);
      return new Response(method === 'HEAD' ? null : o.body, {
        headers: {
          ...privateHeaders,
          'content-type': 'application/json',
          'content-length': String(o.size),
          'x-snapshot-sha256': match[1],
        },
      });
    }
    return reply({}, 404);
  },
};
