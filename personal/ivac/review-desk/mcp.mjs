const mcpTools = [
  {
    name: 'views',
    description:
      'List review overviews or records in one overview. Returns dated source records and evidence status.',
    inputSchema: {
      type: 'object',
      properties: {
        view: { type: 'string', enum: Object.keys(labels) },
        offset: { type: 'integer', minimum: 0 },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'search',
    description:
      'Find evidence using all supplied terms across the shared snapshot, optionally within one collection. Returns stable record IDs.',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', minLength: 1, maxLength: 300 },
        collection: { type: 'string' },
      },
      required: ['query'],
      additionalProperties: false,
    },
  },
  {
    name: 'fetch',
    description:
      'Read one record by its exact ID. Returns source fields, linked records, dates and original evidence status.',
    inputSchema: {
      type: 'object',
      properties: {
        id: { type: 'string', minLength: 1, maxLength: 600 },
        offset: { type: 'integer', minimum: 0 },
      },
      required: ['id'],
      additionalProperties: false,
    },
  },
].map((tool) => ({
  ...tool,
  annotations: { readOnlyHint: true, destructiveHint: false, openWorldHint: false },
}));
async function mcp(request, env, owner) {
  if (request.method !== 'POST') return reply({}, 405);
  let rpc;
  try {
    rpc = await request.json();
  } catch {
    return reply({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Invalid JSON' } }, 400);
  }
  const output = (result) => reply({ jsonrpc: '2.0', id: rpc?.id ?? null, result });
  const error = (code, message) =>
    reply({ jsonrpc: '2.0', id: rpc?.id ?? null, error: { code, message } });
  if (!rpc || rpc.jsonrpc !== '2.0' || typeof rpc.method !== 'string')
    return error(-32600, 'Invalid request');
  if (rpc.method === 'server/discover')
    return output({ supportedVersions: ['2026-07-28'], capabilities: { tools: {} } });
  if (rpc.method === 'initialize')
    return output({
      protocolVersion: ['2025-03-26', '2025-06-18', '2025-11-25', '2026-07-28'].includes(
        rpc.params?.protocolVersion,
      )
        ? rpc.params.protocolVersion
        : '2025-11-25',
      capabilities: { tools: {} },
      serverInfo: { name: 'review-desk', version: '1.0.0' },
    });
  if (rpc.method.startsWith('notifications/')) return new Response(null, { status: 202 });
  if (rpc.method === 'ping') return output({});
  if (rpc.method === 'tools/list') return output({ tools: mcpTools });
  if (rpc.method !== 'tools/call') return error(-32601, 'Unknown method');
  if (!owner) return reply({ error: 'Owner sign-in required' }, 403);
  const args = rpc.params?.arguments ?? {},
    tool = rpc.params?.name;
  const respond = (value, isError = false) =>
    output({ content: [{ type: 'text', text: JSON.stringify(value) }], isError });
  if (!mcpTools.some((t) => t.name === tool)) return error(-32602, 'Unknown tool');
  const offset = args.offset ?? 0;
  if (!Number.isSafeInteger(offset) || offset < 0) return respond('Invalid offset', true);
  const object = await sharedPacket(env);
  if (!object) return respond('Snapshot unavailable', true);
  const pack = await object.json();
  const provenance = { snapshot: pack.label, asOf: pack.asOf };
  if (tool === 'views') {
    if (args.view === undefined)
      return respond({
        ...provenance,
        views: Object.entries(labels).map(([id, title]) => ({
          id,
          title,
          count: viewRows(pack, id).length,
        })),
        collections: Object.keys(pack.sections),
      });
    if (!Object.hasOwn(labels, args.view)) return respond('Unknown view', true);
    const rows = viewRows(pack, args.view);
    return respond({
      ...provenance,
      total: rows.length,
      records: rows
        .slice(offset, offset + 20)
        .map(({ id, title, status, date }) => ({ id, title, status, date })),
      nextOffset: offset + 20 < rows.length ? offset + 20 : null,
    });
  }
  if (tool === 'search') {
    if (typeof args.query !== 'string' || !args.query.trim() || args.query.length > 300)
      return respond('Supply 1–300 characters.', true);
    return respond({ ...provenance, results: searchRecords(pack, args.query, args.collection) });
  }
  if (typeof args.id !== 'string' || args.id.length > 600) return respond('Invalid record ID', true);
  for (const [collection, rows] of Object.entries(pack.sections)) {
    const row = rows.find((r) => r.id === args.id);
    if (!row) continue;
    const content = JSON.stringify(row);
    return respond({
      ...provenance,
      collection,
      id: row.id,
      record: content.slice(offset, offset + 12000),
      nextOffset: offset + 12000 < content.length ? offset + 12000 : null,
    });
  }
  return respond('Record not found', true);
}
async function sharedPacket(env) {
  const digest = env.GP_SNAPSHOT;
  if (!/^[a-f0-9]{64}$/.test(digest || '')) return null;
  return env.BUCKET.get('snapshots/' + digest);
}
async function guestCopy(request, env) {
  if (
    request.method !== 'GET' ||
    !env.GP_READ_SECRET ||
    request.headers.get('X-Review-Grant') !== env.GP_READ_SECRET
  )
    return reply({}, 403);
  const obj = await sharedPacket(env);
  if (!obj) return reply({}, 404);
  return new Response(obj.body, {
    headers: {
      ...privateHeaders,
      'content-type': 'application/json',
      'x-snapshot-sha256': env.GP_SNAPSHOT,
    },
  });
}
