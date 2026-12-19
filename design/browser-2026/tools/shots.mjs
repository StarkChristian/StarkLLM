// Pictures and checks of the drafts with headless Chrome: node design/browser-2026/tools/shots.mjs [draft letter] [part of a name]
// Each view is also checked for contrast (WCAG AA), cut text and missing Persian texts; problems are printed.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const chrome = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const root = new URL('../', import.meta.url);
const SHOTS = [
  ['1-start-light', 'view=start'], ['1-start-dark', 'view=start&theme=dark'],
  ['2-work-light', 'view=work'], ['2-work-dark', 'view=work&theme=dark'],
  ['3-needs-you-light', 'view=ask'], ['3-needs-you-dark', 'view=ask&theme=dark'],
  ['4-panel-light', 'view=panel'], ['4-panel-dark', 'view=panel&theme=dark'],
  ['5-button-in-app-light', 'view=app'], ['5-button-in-app-dark', 'view=app&theme=dark'],
  ['6-persian-start-light', 'view=start&lang=fa'], ['6-persian-work-dark', 'view=work&lang=fa&theme=dark'], ['6-persian-button-in-app-light', 'view=app&lang=fa'],
  ['7-narrow-start-light', 'view=start', true], ['7-narrow-work-dark', 'view=work&theme=dark', true],
];
// checked, no picture
const MORE = [['view=ask&lang=fa'], ['view=panel&lang=fa'], ['view=ask&lang=fa', true], ['view=panel', true], ['view=start&lang=fa', true], ['view=work&lang=fa', true]].map(([q, narrow]) => ['', q, narrow]);

const profile = mkdtempSync(join(tmpdir(), 'browser-drafts-'));
const run = (...args) => execFileSync(chrome, ['--headless=new', '--disable-gpu', '--no-first-run', `--user-data-dir=${profile}`, '--hide-scrollbars', '--force-device-scale-factor=1', ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 1 << 26 });
let problems = 0;
for (const draft of ['a-familiar', 'b-side', 'c-lucy']) {
  if (process.argv[2] && draft[0] !== process.argv[2]) continue;
  const page = new URL(`${draft}.html`, root).href;
  for (const [name, query, narrow] of [...SHOTS, ...MORE]) {
    if (process.argv[3] && !name.includes(process.argv[3])) continue;
    const size = `--window-size=${narrow ? '700,900' : '1440,900'}`;
    if (name) run(size, `--screenshot=${fileURLToPath(new URL(`shots/${draft[0]}-${name}.png`, root))}`, `${page}?shot=1&${query}`);
    const said = /<pre id="audit">(?!\$)([\s\S]*?)\[end\]/.exec(run(size, '--dump-dom', `${page}?shot=1&audit=1&${query}`));
    const found = said ? said[1].trim() : 'the check did not run';
    if (found) { problems += 1; console.log(`${draft} ${query}${narrow ? ' narrow' : ''}\n  ${found.replace(/\n/g, '\n  ')}`); }
  }
}
rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 });
console.log(problems ? `${problems} view(s) with problems` : 'all views pass');
