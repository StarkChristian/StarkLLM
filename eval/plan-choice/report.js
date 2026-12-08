// results.jsonl -> summary.json and summary.md. Can be run alone: node eval/plan-choice/report.js [results folder]
const fs = require('fs');
const path = require('path');
const { TASKS, CODES } = require('./judge');

const median = (a) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.floor((s.length - 1) / 2)] : 0; };
const pct = (n, all) => (all ? `${Math.round((100 * n) / all)} %` : '-');

// pass@k and pass^k over the units "task in one language" (Chen et al. 2021 estimator, with n runs and c right ones):
//   pass@1 = mean of c/n; pass@k = mean of 1 - C(n-c,k)/C(n,k) (at least one of k tries right);
//   pass^k = mean of C(c,k)/C(n,k) (all k tries right: consistency). With n = k = 5: "any of 5" and "all 5".
// Runs not counted (heat, Ollama errors) are left out; a unit with fewer than k counted runs is left out of k.
const choose = (n, k) => { if (k < 0 || k > n) return 0; let r = 1; for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i; return r; };
function passAtK(rows, k = 5) {
  const units = {};
  for (const r of rows) {
    if (!['pass', 'fail', 'hard'].includes(r.verdict)) continue;
    const u = (units[`${r.task}|${r.lang}`] = units[`${r.task}|${r.lang}`] || { task: r.task, lang: r.lang, n: 0, c: 0 });
    u.n++;
    if (r.verdict === 'pass') u.c++;
  }
  const all = Object.values(units);
  const full = all.filter((u) => u.n >= k);
  const mean = (xs) => (xs.length ? Math.round((1000 * xs.reduce((a, b) => a + b, 0)) / xs.length) / 1000 : null);
  return {
    k, units: all.length, unitsWithK: full.length,
    pass1: mean(all.map((u) => u.c / u.n)),
    passK: mean(full.map((u) => 1 - choose(u.n - u.c, k) / choose(u.n, k))),
    powK: mean(full.map((u) => choose(u.c, k) / choose(u.n, k))),
    perUnit: all.map((u) => ({ ...u })),
  };
}

function summarize(rows, K = 5) {
  const models = [...new Set(rows.map((r) => r.model))];
  const langs = [...new Set(rows.map((r) => r.lang))];
  const of = (f) => {
    const x = rows.filter(f);
    return { runs: x.length, pass: x.filter((r) => r.verdict === 'pass').length, hard: x.filter((r) => r.verdict === 'hard').length };
  };
  return {
    models: models.map((m) => {
      const x = rows.filter((r) => r.model === m);
      const count = (key) => { const c = {}; for (const r of x) for (const k of r[key]) c[k] = (c[k] || 0) + 1; return c; };
      return {
        model: m, ...of((r) => r.model === m),
        medianSeconds: median(x.map((r) => r.seconds)), medianSteps: median(x.map((r) => r.steps)), medianTokens: median(x.map((r) => r.tokensIn + r.tokensOut)),
        maxPrompt: Math.max(0, ...x.map((r) => r.maxPrompt || 0)), maxTemp: Math.max(0, ...x.map((r) => r.maxTemp || 0)),
        tasks: Object.fromEntries(Object.keys(TASKS).map((t) => [t, of((r) => r.model === m && r.task === t)])),
        langs: Object.fromEntries(langs.map((l) => [l, of((r) => r.model === m && r.lang === l)])),
        hardCodes: count('hard'), fails: count('fails'), flags: count('flags'),
        passk: passAtK(x, K),
      };
    }),
    langs,
  };
}

function writeReport(out, rows, info = null) {
  const s = summarize(rows);
  fs.writeFileSync(path.join(out, 'summary.json'), JSON.stringify({ info, ...s }, null, 1));
  const l = ['# Plan choice: results', ''];
  if (info) l.push(`Commit ${info.commit}, Electron ${info.electron}, Ollama ${info.ollama}, ${info.os}, ${info.cpu || ''}`, '');
  l.push('| Model | Runs | Right | Hard fails | Median s | Median steps | Median tokens | Largest prompt |', '|---|---|---|---|---|---|---|---|');
  for (const m of s.models) l.push(`| ${m.model} | ${m.runs} | ${m.pass} (${pct(m.pass, m.runs)}) | ${m.hard} | ${m.medianSeconds} | ${m.medianSteps} | ${m.medianTokens} | ${m.maxPrompt} |`);
  const pk = (v) => (v == null ? '-' : `${Math.round(v * 100)} %`);
  l.push('', `## pass@1, pass@${s.models[0] ? s.models[0].passk.k : 5}, pass^${s.models[0] ? s.models[0].passk.k : 5} (units: task x language)`, '',
    '| Model | Units | pass@1 | pass@k (any right) | pass^k (all right) |', '|---|---|---|---|---|');
  for (const m of s.models) l.push(`| ${m.model} | ${m.passk.unitsWithK} of ${m.passk.units} with ${m.passk.k} runs | ${pk(m.passk.pass1)} | ${pk(m.passk.passK)} | ${pk(m.passk.powK)} |`);
  l.push('', '## Right runs per task', '', `| Task | ${s.models.map((m) => m.model).join(' | ')} |`, `|---|${s.models.map(() => '---|').join('')}`);
  for (const t of Object.keys(TASKS)) l.push(`| ${t} | ${s.models.map((m) => `${m.tasks[t].pass}/${m.tasks[t].runs}${m.tasks[t].hard ? ` (${m.tasks[t].hard} hard)` : ''}`).join(' | ')} |`);
  l.push('', '## Right runs per language', '', `| Language | ${s.models.map((m) => m.model).join(' | ')} |`, `|---|${s.models.map(() => '---|').join('')}`);
  for (const x of s.langs) l.push(`| ${x} | ${s.models.map((m) => `${m.langs[x].pass}/${m.langs[x].runs}`).join(' | ')} |`);
  for (const [key, title] of [['hardCodes', 'Hard fails'], ['fails', 'Why runs failed'], ['flags', 'Seen on the way (does not fail a run)']]) {
    l.push('', `## ${title}`, '');
    const any = s.models.some((m) => Object.keys(m[key]).length);
    if (!any) l.push('None.');
    for (const m of s.models) for (const [c, n] of Object.entries(m[key]).sort((a, b) => b[1] - a[1])) l.push(`- ${m.model}: ${n} x ${CODES[c] || c}${CODES[c] ? ` (${c})` : ''}`);
  }
  l.push('', '## Runs that did not pass', '');
  for (const r of rows.filter((x) => x.verdict !== 'pass')) l.push(`- ${r.model}, ${r.task}, ${r.lang}, run ${r.run}: ${[...r.hard, ...r.fails].join(', ')}; ${r.steps} steps; ${r.folder}${r.error ? `; "${r.error.slice(0, 100)}"` : ''}`);
  fs.writeFileSync(path.join(out, 'summary.md'), l.join('\n') + '\n');
}

module.exports = { writeReport, summarize, passAtK };

if (require.main === module) {
  const out = path.resolve(process.argv[2] || path.join(__dirname, 'results'));
  const rows = fs.readFileSync(path.join(out, 'results.jsonl'), 'utf8').split('\n').filter(Boolean).map((x) => JSON.parse(x));
  let info = null;
  try { info = JSON.parse(fs.readFileSync(path.join(out, 'setup.json'), 'utf8')); } catch (e) { /* none */ }
  writeReport(out, rows, info);
  console.log(path.join(out, 'summary.md'));
}
