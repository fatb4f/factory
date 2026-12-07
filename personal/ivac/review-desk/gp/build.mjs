import fs from 'node:fs/promises';
const read = (path) => fs.readFile(path, 'utf8');
const generic = await read('public/index.html');
const viewHtml = generic
  .replace(
    /<div class="access">Owner workspace<\/div>/,
    '<button class="signout" id="signout">Sign out</button>',
  )
  .replace(/<div id="snapbox">.*?<\/select><\/div>/s, '<p id="snapshot-label"></p>')
  .replace(/<label class="import-label".*?<\/details>/s, '');
const reader = (await read('public/desk.js')) + '\n' + (await read('gp/reader.js'));
const assets = {
  '/': ['text/html; charset=utf-8', await read('gp/login.html')],
  '/login.js': ['text/javascript; charset=utf-8', await read('gp/login.js')],
  '/desk': ['text/html; charset=utf-8', viewHtml],
  '/desk.js': [
    'text/javascript; charset=utf-8',
    (await read('records.mjs')) + '\n' + (await read('public/matrix.js')) + '\n' + reader,
  ],
  '/desk.css': ['text/css; charset=utf-8', await read('public/desk.css')],
};
const host = process.argv[2],
  origin = process.argv[3],
  out = process.argv[4];
if (!host || !origin || !out) throw Error('Supply the GP hostname, owner origin and output path.');
await fs.writeFile(
  out,
  'const GP_HOST=' +
    JSON.stringify(host) +
    ';\nconst GP_ORIGIN=' +
    JSON.stringify(new URL(origin).origin) +
    ';\nconst GP_ASSETS=' +
    JSON.stringify(assets) +
    ';\n' +
    (await read('gp/gateway.mjs')),
);
