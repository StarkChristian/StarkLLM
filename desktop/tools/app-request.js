// One request to the engine the way the desktop app makes it (engine-trust.js), for tests and CI. Prints the answer.
//   node tools/app-request.js --secret-file <secret.key> [--api http://127.0.0.1:5173] --path /api/v1/auth/desktop-session
//        [--method POST] [--body '{"enabled":true}'] [--sealed '{"key":"..."}']   (- reads the value from standard input)
const fs = require('fs');
const { appRequest } = require('../engine-trust');

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
}

const json = (v) => (v === undefined ? undefined : JSON.parse(v === '-' ? fs.readFileSync(0, 'utf8') : v));

(async () => {
  const secret = fs.readFileSync(arg('secret-file'), 'utf8').trim();
  const res = await appRequest({ apiUrl: arg('api', 'http://127.0.0.1:5173'), secret, path: arg('path'), method: arg('method', 'POST'),
    body: json(arg('body')), sealed: json(arg('sealed')), timeoutMs: 60000 });
  process.stdout.write(await res.text());
  if (!res.ok) {
    process.stderr.write(`HTTP ${res.status}\n`);
    process.exitCode = 1;
  }
})().catch((e) => {
  process.stderr.write(`${e.code || ''} ${e.message}\n`);
  process.exitCode = 1;
});
