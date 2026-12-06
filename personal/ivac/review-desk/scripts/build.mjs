import fs from 'node:fs/promises';
const assets = {};
for (const [path, type, file] of [
  ['/', 'text/html; charset=utf-8', 'index.html'],
  ['/desk.css', 'text/css', 'desk.css'],
  ['/desk.js', 'text/javascript', 'desk.js'],
]) {
  const content = await fs.readFile('public/' + file, 'utf8');
  assets[path] = [
    type,
    file === 'desk.js'
      ? (await fs.readFile('records.mjs', 'utf8')) +
        '\n' +
        (await fs.readFile('public/matrix.js', 'utf8')) +
        '\n' +
        content +
        '\n' +
        (await fs.readFile('public/owner.js', 'utf8'))
      : content,
  ];
}
await fs.mkdir('dist/server', { recursive: true });
await fs.mkdir('dist/.openai', { recursive: true });
await fs.writeFile(
  'dist/server/index.js',
  'const ASSETS=' +
    JSON.stringify(assets) +
    ';\n' +
    (
      await Promise.all(
        ['records.mjs', 'mcp.mjs', 'worker.mjs'].map((file) => fs.readFile(file, 'utf8')),
      )
    ).join('\n'),
);
// Hosting identity belongs to the deployment environment, not this checkout.
try {
  await fs.copyFile('.openai/hosting.json', 'dist/.openai/hosting.json');
} catch (error) {
  if (error.code !== 'ENOENT') throw error;
}
