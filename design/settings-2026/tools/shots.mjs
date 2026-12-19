// Pictures and checks of the drafts with headless Chrome: node design/settings-2026/tools/shots.mjs [start of a name]
// Every view is also checked for contrast (WCAG AA), cut text and missing Persian texts; problems are printed.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const chrome = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const root = new URL('../', import.meta.url);
// name, address, width, height (a page longer than 900 gets a taller window, so the whole page is in the picture)
const SHOTS = [
  ['a-1-start-light', 'view=start'], ['a-1-start-dark', 'view=start&theme=dark'],
  ['a-2-look-light', 'view=look', 1440, 1120],
  ['a-3-documents-light', 'view=documents', 1440, 1010],
  ['a-4-privacy-light', 'view=privacy', 1440, 1080], ['a-4-privacy-dark', 'view=privacy&theme=dark', 1440, 1080],
  ['a-5-search-light', 'view=search', 1440, 960], ['a-5-search-dark', 'view=search&theme=dark', 1440, 960],
  ['a-6-answers-light', 'view=answers'],
  ['a-6-answers-experts-open-light', 'view=experts', 1440, 1480], ['a-6-answers-experts-open-dark', 'view=experts&theme=dark', 1440, 1480],
  ['a-7-persian-start-light', 'view=start&lang=fa'], ['a-7-persian-start-dark', 'view=start&lang=fa&theme=dark'],
  ['a-8-narrow-start-light', 'view=start', 700, 1100], ['a-8-narrow-privacy-dark', 'view=privacy&theme=dark', 700, 1330],
  ['b-1-start-light', 'view=start'], ['b-1-start-dark', 'view=start&theme=dark'],
  ['b-2-privacy-light', 'view=privacy'], ['b-2-privacy-dark', 'view=privacy&theme=dark'],
];

const profile = mkdtempSync(join(tmpdir(), 'settings-drafts-'));
const run = (...args) => execFileSync(chrome, ['--headless=new', '--disable-gpu', '--no-first-run', `--user-data-dir=${profile}`, '--hide-scrollbars', '--force-device-scale-factor=1', ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1 << 26 });
let problems = 0;
for (const [name, query, w = 1440, h = 900] of SHOTS) {
  if (process.argv[2] && !name.startsWith(process.argv[2])) continue;
  const page = new URL(name[0] === 'a' ? 'a-calm.html' : 'b-window.html', root).href;
  const size = `--window-size=${w},${h}`;
  run(size, `--screenshot=${fileURLToPath(new URL(`shots/${name}.png`, root))}`, `${page}?${query}`);
  const said = /<pre id="audit">(?!\$)([\s\S]*?)\[end\]/.exec(run(size, '--dump-dom', `${page}?audit=1&${query}`));
  const found = said ? said[1].trim() : 'the check did not run';
  if (found) { problems += 1; console.log(`${name}\n  ${found.replace(/\n/g, '\n  ')}`); }
}
rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 });
console.log(problems ? `${problems} view(s) with problems` : 'all views pass');
