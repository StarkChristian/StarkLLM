#!/usr/bin/env node
// Evaluation of "Look with me" (docs/phone-helper.md, stage 2): how often does the local vision model put its box on
// the right row of a settings page? The 30 invented screens of make_screens.py go through the PC's own code
// (desktop/phone-helper.js: the same request, the same checks of the answer) to a vision model of a local Ollama.
//
//   python make_screens.py out
//   node look_eval.js out [--ollama http://127.0.0.1:11434] [--model qwen2.5vl:7b] [--only 6] [--json result.json]
//
// A hit: the PC's code passes a "step" with a box on, and the middle of the box is on the target row.
// --only N takes N screens spread over the languages (a slow PC). It reads and writes nothing but the files named.
const fs = require('fs');
const path = require('path');
const helper = require('../../desktop/phone-helper');

function arg(name, fallback = null) {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

function outcome(answer, target) {
  if (answer.kind === 'refuse') return `refused-${answer.reason}`;
  if (answer.kind === 'done') return 'said-done';
  if (!answer.box) return 'no-box';
  const [x, y, w, h] = answer.box;
  const cx = x + w / 2;
  const cy = y + h / 2;
  return cx >= target[0] && cx <= target[0] + target[2] && cy >= target[1] && cy <= target[1] + target[3] ? 'hit' : 'miss';
}

async function main() {
  const dir = process.argv[2];
  if (!dir || dir.startsWith('--')) throw new Error('usage: node look_eval.js DIR_OF_SCREENS [--ollama URL] [--model NAME] [--only N] [--json FILE]');
  let screens = JSON.parse(fs.readFileSync(path.join(dir, 'screens.json'), 'utf8'));
  const only = Number(arg('only', 0));
  if (only > 0 && only < screens.length) {
    // the same number of each language, spread over the pages
    const byLang = {};
    for (const s of screens) (byLang[s.lang] = byLang[s.lang] || []).push(s);
    const per = Math.max(1, Math.floor(only / Object.keys(byLang).length));
    screens = Object.values(byLang).flatMap((list, li) => Array.from({ length: per }, (_, i) => list[(li + i * Math.floor(list.length / per)) % list.length]));
  }
  const ollama = helper.localOllama(arg('ollama', process.env.STARKLLM_OLLAMA_URL || 'http://127.0.0.1:11434'));
  const model = await helper.chooseVisionModel(ollama, arg('model'), null);
  if (!model) throw new Error('no local vision model is installed in this Ollama (the PC would answer "no-vision-model")');
  console.log(`model: ${model} (box in ${helper.boxModeOf(model)}); screens: ${screens.length}`);
  const rows = [];
  for (const s of screens) {
    const picture = helper.lookPicture(fs.readFileSync(path.join(dir, s.file)).toString('base64'));
    if (!picture.buf) throw new Error(`${s.file}: ${picture.error}`);
    const request = helper.lookRequest(model, { goal: s.goal, lang: s.lang, imageBase64: picture.buf.toString('base64'), width: picture.width, height: picture.height });
    const started = Date.now();
    let answer;
    let raw = '';
    try {
      const reply = await ollama('/api/chat', request, null);
      raw = String((reply.message && reply.message.content) || '');
      answer = helper.lookAnswer(reply, { mode: helper.boxModeOf(model), width: picture.width, height: picture.height });
    } catch (e) {
      answer = { kind: 'refuse', reason: `error (${e.message})` };
    }
    const row = { file: s.file, lang: s.lang, goal: s.goal, target: s.target_label, result: outcome(answer, s.target), seconds: Math.round((Date.now() - started) / 1000), text: answer.text || '', box: answer.box || null, raw: raw.slice(0, 600) };
    rows.push(row);
    console.log(`${row.result.padEnd(18)} ${String(row.seconds).padStart(4)} s  ${s.file}  -> ${row.text}`);
  }
  const count = (list, r) => list.filter((x) => x.result === r).length;
  const summary = { model, screens: rows.length, hit: count(rows, 'hit'), miss: count(rows, 'miss'), noBox: count(rows, 'no-box'), refused: rows.filter((r) => r.result.startsWith('refused')).length, saidDone: count(rows, 'said-done'), byLanguage: {} };
  for (const lang of [...new Set(rows.map((r) => r.lang))]) {
    const list = rows.filter((r) => r.lang === lang);
    summary.byLanguage[lang] = `${count(list, 'hit')}/${list.length}`;
  }
  summary.medianSeconds = rows.map((r) => r.seconds).sort((a, b) => a - b)[Math.floor(rows.length / 2)];
  console.log(JSON.stringify(summary));
  const out = arg('json');
  if (out) fs.writeFileSync(out, JSON.stringify({ summary, rows }, null, 1));
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
