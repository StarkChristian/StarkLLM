// M5 (docs/macos-test-plan.md): an hour of questions, letters and deletions, with memory, open files, child processes,
// cache and data size over time. Fails when something grows without a bound: the last third clearly above the second.
//   node mac-endurance.mjs <StarkLLM.app> <folder with letters> [out folder]      MINUTES=60
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { scenario, session, must, say, sh, sleep, userData, engineProcesses } from './mac-app.mjs';

const [appPath, letters, out = 'out-endurance'] = process.argv.slice(2);
const MINUTES = Number(process.env.MINUTES) || 60;
const cache = path.join(os.homedir(), 'Library', 'Caches', 'StarkLLM');
const kb = (dir) => Number((sh('/usr/bin/du', '-sk', dir).match(/^\d+/) || ['0'])[0]);

// [pid, ppid, rss] of the app's tree; tree of a process
function tree(root) {
  const rows = sh('/bin/ps', '-axo', 'pid=,ppid=,rss=').split('\n').map((l) => l.trim().split(/\s+/).map(Number));
  const own = new Set([root]);
  for (let grew = true; grew;) { grew = false; for (const [pid, ppid] of rows) if (own.has(ppid) && !own.has(pid)) { own.add(pid); grew = true; } }
  return rows.filter(([pid]) => own.has(pid));
}
const files = (pid) => sh('/usr/sbin/lsof', '-nP', '-p', String(pid)).split('\n').length - 1;

await scenario(out, async (start) => {
  const app = start(appPath);
  await app.ready();
  const s = await session();
  const ws = await s.workspace('Ausdauer');
  const first = await s.upload(ws, path.join(letters, 'rechnung.png'), 'rechnung.png', 'image/png');
  await s.indexed(ws, first.id);
  const end = Date.now() + MINUTES * 60000;
  const rows = [];
  let turn = 0;
  let wrong = 0;
  let failed = 0;
  const QUESTIONS = ['Wie hoch ist der Rechnungsbetrag?', 'Bis wann ist die Rechnung zu zahlen?', 'Von wem ist die Rechnung?', 'Wofür ist die Rechnung?'];
  const sample = () => {
    const [engine] = engineProcesses();
    must(engine, 'the engine is gone');
    const t = tree(app.child.pid);
    const e = tree(engine.pid);
    rows.push({ minute: Math.round((Date.now() - (end - MINUTES * 60000)) / 6000) / 10, turns: turn, engineMB: Math.round(engine.rss / 1024), appMB: Math.round(t.reduce((n, r) => n + r[2], 0) / 1024),
      engineFiles: files(engine.pid), appFiles: files(app.child.pid), appProcs: t.length, engineProcs: e.length, cacheMB: Math.round(kb(cache) / 1024), dataMB: Math.round(kb(path.join(userData(), 'data')) / 1024) });
  };
  sample();
  let nextSample = Date.now() + 60000;
  while (Date.now() < end) {
    app.alive();
    turn++;
    try {
      const a = await s.ask(ws, QUESTIONS[turn % QUESTIONS.length]);
      if (turn % QUESTIONS.length === 0 && !a.text.includes('128,40')) wrong++;
      // a letter comes and goes; every tenth a workspace as well
      const d = await s.upload(ws, Buffer.from(`Brief ${turn} der Stadtwerke, Zählerstand ${turn * 13}.\n`.repeat(40)), `brief-${turn}.txt`, 'text/plain');
      await s.indexed(ws, d.id);
      await s.call('DELETE', `/api/v1/documents/${ws}/documents/${d.id}`);
      if (turn % 10 === 0) {
        const w = await s.workspace(`Kurz ${turn}`);
        const p = await s.upload(w, path.join(letters, 'bescheid.pdf'), 'bescheid.pdf', 'application/pdf');
        await s.indexed(w, p.id);
        await s.call('DELETE', `/api/v1/workspaces/${w}`);
      }
    } catch (e) {
      failed++;
      console.log(`  turn ${turn}: ${e.message.slice(0, 200)}`);
      must(failed < 5, 'too many failed turns');
      await sleep(3000);
    }
    if (Date.now() > nextSample) { sample(); nextSample += 60000; }
  }
  sample();
  fs.writeFileSync(path.join(out, 'samples.json'), JSON.stringify(rows, null, 1));
  console.log(Object.keys(rows[0]).join('\t'));
  for (const r of rows) console.log(Object.values(r).join('\t'));
  const third = Math.floor(rows.length / 3);
  const mean = (list, k) => list.reduce((n, r) => n + r[k], 0) / Math.max(1, list.length);
  const grown = [];
  // what may be added between the second and the last third: share and a fixed amount (caches settle, the index grows a little)
  for (const [k, share, plus] of [['engineMB', 0.10, 60], ['appMB', 0.10, 80], ['engineFiles', 0.05, 15], ['appFiles', 0.05, 15], ['appProcs', 0, 1], ['engineProcs', 0, 1], ['cacheMB', 0.05, 5], ['dataMB', 0.15, 10]]) {
    const b = mean(rows.slice(third, 2 * third), k);
    const c = mean(rows.slice(2 * third), k);
    say(`${k}: second third ${b.toFixed(1)}, last third ${c.toFixed(1)}`);
    if (c > b * (1 + share) + plus) grown.push(`${k} ${b.toFixed(1)} -> ${c.toFixed(1)}`);
  }
  say(`${MINUTES} minutes, ${turn} turns, ${failed} failed, ${wrong} answers without the amount; quit after ${(await app.quit()).toFixed(1)} s`);
  must(rows.length >= 9, 'too few samples');
  must(turn >= MINUTES / 2, `only ${turn} turns`);
  must(!grown.length, `grows without a bound: ${grown.join('; ')}`);
  must(!failed, `${failed} turns failed`);
});
