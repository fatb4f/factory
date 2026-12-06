// Loopback only. No filesystem routes, credentials, uploads or private storage.
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import app from '../dist/server/index.js';
const data = execFileSync('python3', ['../../../scripts/ivac_desk_example.py']);
const directory = execFileSync('python3', ['../../../scripts/ivac_desk_directory.py'], {
  maxBuffer: 8 * 1024 * 1024,
});
const list = [
  { id: 'example', label: 'Invented case' },
  { id: 'gazette', label: '2021 Gazette' },
];
const server = http.createServer(async (req, res) => {
  if (req.method !== 'GET') return res.writeHead(405).end();
  if (
    req.url === '/api/snapshots' ||
    req.url === '/api/snapshots/example' ||
    req.url === '/api/snapshots/gazette'
  ) {
    res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
    return res.end(
      req.url.endsWith('/example')
        ? data
        : req.url.endsWith('/gazette')
          ? directory
          : JSON.stringify(list),
    );
  }
  if (!['/', '/desk.js', '/desk.css'].includes(req.url)) return res.writeHead(404).end();
  const asset = await app.fetch(new Request('http://localhost' + req.url), {});
  res.writeHead(asset.status, Object.fromEntries(asset.headers));
  const body = await asset.text();
  res.end(
    req.url === '/'
      ? body
          .replace('Owner workspace', 'Local preview')
          .replace(
            /<label class="import-label".*?<\/details>/s,
            '<input hidden type="file" id="import">',
          )
      : body,
  );
});
server.listen(Number(process.env.PORT || 3630), '127.0.0.1', () => {
  console.log('Review Desk example at http://127.0.0.1:' + server.address().port);
});
