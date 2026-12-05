// The answer-direction rule (src/utils/answerBidi.js) as data, for the iOS app's port of it
// (mobile/ios/Packages/StarkCore/Sources/StarkCore/AnswerDirection.swift). build() runs the rule over the sample answers
// of mixedDirectionSamples.mjs (split into their blocks) and a few short texts, and gives what every function says.
// tests/answerDirection.test.mjs checks that fixtures/answerDirection.json is what build() gives today; the iOS tests
// check the Swift port against the same file. A change of the rule therefore needs the file made again, and the iOS
// port is then out of date until its tests pass:
//     node -e "import('./tests/fixtures/answerDirectionCases.mjs').then(m => process.stdout.write(m.json()))" > tests/fixtures/answerDirection.json
// (from frontend/). Run positions are UTF-16 offsets, as in JavaScript and NSString. Arabic and Persian are written as
// \u escapes in the file: only the translation files hold Arabic script (scripts/check-languages.py).
import {
  answerDirection, blockDirection, decideDirection, isolatedRuns, lastStrong, latinRuns, quotedRuns, rtlFileRuns,
  rtlRuns,
} from '../../src/utils/answerBidi.js';
import { firstStrong, ltrRuns, wordDirections } from '../../src/utils/bidi.js';
import { SAMPLES } from './mixedDirectionSamples.mjs';

// short texts the samples do not hold: a name alone, a short English exclamation, a Persian sentence after a Latin
// name, an English sentence after a Persian word, numbers alone
const MORE = [
  'StarkLLM',
  'Thank you!',
  'Visual Studio Code',
  '2026-12-05',
  '42',
  'All documents stay on your PC.',
  'StarkLLM \u0686\u0637\u0648\u0631 \u06a9\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0646\u062f\u061f',
  '\u0633\u0644\u0627\u0645 is the Persian word for hello.',
  '\u0633\u0644\u0627\u0645',
  'Docker Desktop 4.36 \u0631\u0627 \u0646\u0635\u0628 \u06a9\u0646\u06cc\u062f.',
  '\u06af\u0632\u0627\u0631\u0634-\u0645\u0627\u0644\u06cc\u0627\u062a.pdf',
  'Call +49 30 1234567 or write to info@example.org.',
  '87% \u062f\u0642\u062a',
];

// the blocks of a Markdown answer as the reader sees them: without heading, quote, list and table marks and without
// code blocks; table cells one by one
export function blocks(text) {
  const out = [];
  let inCode = false;
  for (const raw of String(text).split('\n')) {
    if (/^```/.test(raw)) { inCode = !inCode; continue; }
    if (inCode || !raw.trim() || /^\s*\|?\s*:?-{3,}/.test(raw)) continue;
    if (/^\s*\|/.test(raw)) {
      for (const cell of raw.split('|').slice(1, -1)) if (cell.trim()) out.push(cell.trim());
      continue;
    }
    out.push(raw.replace(/^\s*(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)/, '').replace(/`/g, '').trim());
  }
  return out.filter(Boolean);
}

const runs = (list) => list.map(({ start, end, dir }) => (dir ? [start, end, dir] : [start, end]));

export function build() {
  const texts = [];
  for (const s of SAMPLES) for (const b of blocks(s.text)) if (!texts.includes(b)) texts.push(b);
  for (const t of MORE) if (!texts.includes(t)) texts.push(t);
  return {
    texts: texts.map((text) => ({
      text,
      firstStrong: firstStrong(text),
      lastStrong: lastStrong(text),
      words: wordDirections(text),
      decide: { ltr: decideDirection(text, 'ltr'), rtl: decideDirection(text, 'rtl') },
      block: { ltr: blockDirection(text, 'ltr'), rtl: blockDirection(text, 'rtl') },
      ltrRuns: runs(ltrRuns(text)),
      latinRuns: runs(latinRuns(text)),
      rtlRuns: runs(rtlRuns(text)),
      rtlFileRuns: runs(rtlFileRuns(text)),
      quoted: { ltr: runs(quotedRuns(text, 'ltr')), rtl: runs(quotedRuns(text, 'rtl')) },
      isolated: { ltr: runs(isolatedRuns(text, 'ltr')), rtl: runs(isolatedRuns(text, 'rtl')) },
    })),
    answers: SAMPLES.filter((s) => !s.sameAs).map((s) => ({
      id: s.id,
      blocks: blocks(s.text),
      ltr: answerDirection(blocks(s.text), 'ltr'),
      rtl: answerDirection(blocks(s.text), 'rtl'),
    })),
  };
}

// JSON with every character outside ASCII as \u escape, one case per line
export function json() {
  const ascii = (s) => s.replace(/[\u0080-\uffff]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);
  const data = build();
  const lines = (list) => list.map((x) => `    ${ascii(JSON.stringify(x))}`).join(',\n');
  return `{\n  "texts": [\n${lines(data.texts)}\n  ],\n  "answers": [\n${lines(data.answers)}\n  ]\n}\n`;
}
