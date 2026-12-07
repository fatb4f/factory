// Portable review of the public directory and invented case. Never read user files.
import fs from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
const read = (path) => fs.readFile(path, 'utf8');
const packs = ['example', 'directory'].map((name) =>
  JSON.parse(
    execFileSync('python3', ['../../../scripts/ivac_desk_' + name + '.py'], {
      maxBuffer: 8 * 1024 * 1024,
    }),
  ),
);
const code = (await Promise.all(['records.mjs', 'public/matrix.js', 'public/desk.js'].map(read))).join(
  '\n',
);
const bootstrap = `
const packs = ${JSON.stringify(packs).replaceAll('<', '\\u003c')};
$('snapshot').replaceChildren(new Option('Invented case','0'), new Option('2021 Gazette','1'));
$('snapshot').onchange=()=>usePack(packs[$('snapshot').value]);
$('snapshot').onchange();
`;
const html = (await read('public/index.html'))
  .replace('Owner workspace', 'Offline preview')
  .replace(/<label class="import-label".*?<\/details>/s, '')
  .replace('<script defer src="/desk.js"></script>', '')
  .replace(
    '<link rel="stylesheet" href="/desk.css">',
    '<style>' + (await read('public/desk.css')) + '</style>',
  )
  .replace('</body>', () => '<script>' + code + '\n' + bootstrap + '</script></body>');
await fs.mkdir('dist', { recursive: true });
await fs.writeFile('dist/Review-Desk.html', html);
