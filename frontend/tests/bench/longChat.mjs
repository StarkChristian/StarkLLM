// node tests/bench/longChat.mjs [questions] [tokens]: the real ChatArea, a long chat, an answer streamed word by word
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from 'vite'; import react from '@vitejs/plugin-react';
import { miniPage } from '../ui/miniDom.mjs';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '../..');
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'bench-'));
await build({ root, configFile: false, logLevel: 'error', publicDir: false, plugins: [react()], ssr: { noExternal: true }, mode: 'production', define: { 'process.env.NODE_ENV': '"production"' },
  build: { ssr: path.join(root, 'tests/ui/chat-redraw.jsx'), outDir: out, emptyOutDir: true, minify: false, rollupOptions: { output: { entryFileNames: 'chat.mjs' } } } });
const page = miniPage();
const { chatIn } = await import(pathToFileURL(path.join(out, 'chat.mjs')));
const Q = Number(process.argv[2] || 200), T = Number(process.argv[3] || 500);
let drawn = 0;
const long = '## Heading\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- one\n- two **bold**\n\n```js\nconst x = 1;\n```\n\nSome text with a [link](https://example.com).';
const msgs = [];
for (let i = 0; i < Q * 2; i++) {
  const user = i % 2 === 0;
  const m = { id: i + 1, role: user ? 'user' : 'assistant', content: user ? `Question ${i}` : `Answer ${i}\n\n${long}`, timestamp: '2026-12-01T10:00:00Z' };
  Object.defineProperty(m, 'speedStats', { enumerable: true, get: () => { drawn++; return null; } });
  msgs.push(m);
}
const show = chatIn(page);
const at = (c) => ({ role: 'assistant', content: c, turnId: 'x', timestamp: new Date() });
show([...msgs, { role: 'user', content: 'q', turnId: 'u' }, at('')]);
let text = ''; const times = []; drawn = 0;
for (let t = 0; t < T; t++) {
  text += (t % 40 === 39 ? '\n\n- item ' : ' word') + t;
  const s = performance.now();
  show([...msgs, { role: 'user', content: 'q', turnId: 'u' }, at(text)]);
  times.push(performance.now() - s);
}
times.sort((a, b) => a - b);
console.log(JSON.stringify({ questions: Q, tokens: T, medianMs: +times[T >> 1].toFixed(2), p90Ms: +times[Math.floor(T * 0.9)].toFixed(2), olderDrawn: drawn }));
show.close(); fs.rmSync(out, { recursive: true, force: true }); process.exit(0);
