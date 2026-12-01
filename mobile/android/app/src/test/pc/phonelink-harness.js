// The PC side for the Android tests (src/test/.../pc/RealPc.kt): the real desktop/phonelink.js with a stand-in engine, all
// on 127.0.0.1 (the iOS tests have the same idea in mobile/ios/Packages/StarkLink/Tests/relay-harness.js). Node only, no
// packages. Prints one JSON line with what the phone needs, then answers POST on a small control server:
//   /code                  a new pairing code (the answer is the code)
//   /expire                eleven minutes pass on the PC
//   /remove/<device>       that phone is removed on the PC
//   /level/<device>/<l>    what that phone may do (ask, work, manage)
//   /engine/<on|off>       the engine is ready, or still starting
//   /account/<in|out>      somebody is signed in on the PC, or nobody
//   /offline/<on|off>      the PC goes fully offline, or back
//   /plevel/<level>        the PC's connection level (connected, home, confidential; none: an older PC; or any word).
//                          A PC without the levels only says it, and closes its link at confidential
//   /delay/<ms>            how long the engine takes for a read
//   /answer/<n>/<ms>       answers have n words, one every ms
//   /cut                   the PC closes every open connection (and listens again)
//   /crash                 the engine drops its connections in the middle of an answer
//   /hold/<on|off>         the engine takes a question and says nothing
//   /drop/<workspace>      that workspace is deleted on the PC
//   /log                   what the engine saw: questions, uploads, done
// It stops when its standard input closes (the test ended).
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');

// STARKLLM_DESKTOP: the desktop folder of another checkout (a branch of the PC that is not merged yet)
const root = path.resolve(__dirname, '../../../../../..');
const desktop = process.env.STARKLLM_DESKTOP || path.join(root, 'desktop');
const { createPhoneLink } = require(path.join(desktop, 'phonelink'));
const { createGuard } = require(path.join(desktop, 'netguard'));

const name = process.argv[2] || 'PC-A';
const listen = (server) => new Promise((r) => server.listen(0, '127.0.0.1', r));
const json = (res, data, status = 200) => { res.writeHead(status, { 'content-type': 'application/json' }); res.end(JSON.stringify(data)); };

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'starkllm-android-'));
  let ready = true, signedIn = true, later = 0, delay = 0, hold = false, words = 5, pause = 5, nextChat = 1;
  let workspaces = [{ id: 1, name: `${name} Briefe` }, { id: 2, name: `${name} Steuer` }];
  const chats = new Map();       // id -> { workspace, title, messages }
  const log = { questions: [], uploads: [], done: [], headers: [] };
  const open = new Set();
  const guard = createGuard({ dir: null });
  let said = null;               // what the PC says as its level (null: an older PC); with real levels, the guard's own
  if (guard.setLevel) {
    // the phone of the tests is on this PC: let the guard see it as a device of the confirmed home network
    const { refuses, inbound } = guard;
    const asHome = (a) => (/^(::ffff:)?127\./.test(String(a)) || a === '::1' ? '192.168.1.50' : a);
    guard.refuses = (f, a) => refuses(f, asHome(a));
    guard.inbound = (f, a, p) => inbound(f, asHome(a), p);
    guard.setHome(['192.168.1.0/24']);
  }

  const engine = http.createServer((req, res) => {
    const parts = [];
    req.on('data', (c) => parts.push(c));
    req.on('end', () => {
      if (!req.headers.authorization) return json(res, { detail: 'Not authenticated' }, 401);
      const body = Buffer.concat(parts);
      const url = req.url.split('?')[0];
      if (req.method === 'POST' && /^\/api\/v1\/chat\/?$/.test(url)) return ask(JSON.parse(body.toString('utf8')), res);
      setTimeout(() => answer(req, res, url, body), req.method === 'GET' ? delay : 0);
    });
  });

  function ask(q, res) {
    if (!workspaces.some((w) => w.id === q.workspace_id)) return json(res, { detail: 'Workspace not found' }, 404);
    const id = q.chat_id || nextChat++;
    if (!chats.has(id)) chats.set(id, { workspace: q.workspace_id, title: q.message.slice(0, 40), messages: [] });
    const chat = chats.get(id);
    log.questions.push({ message: q.message, chat: id, workspace: q.workspace_id, language: q.language });
    chat.messages.push({ id: chat.messages.length + 1, role: 'user', content: q.message });
    if (hold) return undefined;
    res.writeHead(200, { 'content-type': 'text/plain; charset=utf-8', 'x-chat-id': String(id) });
    let n = 0, text = '';
    const timer = setInterval(() => {
      text += `Wort${++n} `;
      res.write(`Wort${n} `);
      if (n >= words) { clearInterval(timer); save(); res.end(); }
    }, pause);
    const save = () => { if (!res.saved) { res.saved = true; chat.messages.push({ id: chat.messages.length + 1, role: 'assistant', content: text, status: n >= words ? null : 'incomplete' }); } };
    // a PC without the answer contract saves what was written so far when the phone is gone
    res.on('close', () => { clearInterval(timer); save(); });
  }

  function answer(req, res, url, body) {
    let m;
    if (url.startsWith('/api/v1/workspaces')) return json(res, workspaces);
    if ((m = /^\/api\/v1\/chat\/sessions\/(\d+)$/.exec(url)) && req.method === 'GET') {
      return json(res, [...chats].filter(([, c]) => c.workspace === Number(m[1])).map(([id, c]) => ({ id, title: c.title, created_at: `2026-12-01T10:00:${String(id).padStart(2, '0')}` })));
    }
    if ((m = /^\/api\/v1\/chat\/session\/(\d+)$/.exec(url))) {
      const c = chats.get(Number(m[1]));
      if (!c) return json(res, { detail: 'Not found' }, 404);
      if (req.method === 'DELETE') { chats.delete(Number(m[1])); return json(res, { ok: true }); }
      return json(res, { chat_id: Number(m[1]), title: c.title, messages: c.messages });
    }
    if (url === '/api/v1/chat/models') return json(res, { models: ['gemma3:4b'] });
    if (url === '/api/v1/dashboard/home') return json(res, { today: '2026-12-01', recent: [{ id: 1, filename: `${name}.pdf`, sender: `${name} Stadtwerke` }] });
    if (url === '/api/v1/dashboard/inbox/count') return json(res, { new: 1, count: 1 });
    if (url === '/api/v1/dashboard/deadlines') {
      return json(res, { today: '2026-12-01', deadlines: [{ key: `${name}-1`, date: '2026-12-03', sender: `${name} Finanzamt`, amount: '12,00 EUR', text: 'Bis 03.12.2026.', days: 2, state: 'soon' }] });
    }
    if (url === '/api/v1/dashboard/deadlines/done') { log.done.push(body.toString('utf8')); return json(res, { ok: true }); }
    if (url === '/api/v1/dashboard/system-status') return json(res, {});
    if (/^\/api\/v1\/documents\/\d+\/upload$/.test(url)) {
      const head = body.toString('utf8');
      log.uploads.push({ url, name: (/filename="([^"]*)"/.exec(head) || [])[1], star: (/filename\*=([^;\r\n]*)/.exec(head) || [])[1], size: body.length });
      return json(res, { id: 1, filename: 'x', status: 'processing' });
    }
    return json(res, { detail: 'Not found' }, 404);
  }

  await listen(engine);
  const link = createPhoneLink({
    dir: path.join(dir, 'pc'), guard, pcName: name, version: '2.7.0',
    getApi: () => ({ url: ready ? `http://127.0.0.1:${engine.address().port}` : null, token: signedIn ? 'LOCAL' : null }),
    now: () => Date.now() + later,
    interfaces: () => ({ wlan: [{ family: 'IPv4', address: '192.168.0.47', internal: false }] }),
    firstPort: 0, listenHost: '127.0.0.1',
    pcStatus: () => ({ offline: guard.isOffline(), ...(said ? { network_level: said } : {}) }),
    actions: { 'backup-now': async () => ({ ok: true }), 'go-offline': async () => { if (guard.setLevel) guard.setLevel('confidential'); else guard.setOffline(true); await link.start(); } },
  });
  await link.setEnabled(true);
  const q = new URL(link.startPairing().uri).searchParams;

  const control = http.createServer(async (req, res) => {
    const done = (text = '') => { res.writeHead(200); res.end(String(text)); };
    const [, verb, a, b] = req.url.split('/').map(decodeURIComponent);
    if (verb === 'code') return done(new URL(link.startPairing().uri).searchParams.get('c'));
    if (verb === 'expire') { later += 11 * 60 * 1000; return done(); }
    if (verb === 'remove') { link.removeDevice(a); return done(); }
    if (verb === 'level') { link.setLevel(a, b); return done(); }
    if (verb === 'engine') { ready = a === 'on'; return done(); }
    if (verb === 'account') { signedIn = a === 'in'; return done(); }
    if (verb === 'offline') { guard.setOffline(a === 'on'); await link.start(); return done(link.status().port || ''); }
    if (verb === 'plevel') {
      said = a === 'none' ? null : a;
      if (guard.setLevel && ['connected', 'home', 'confidential'].includes(a)) guard.setLevel(a);
      else guard.setOffline(a === 'confidential');
      await link.start();
      return done(guard.setLevel ? 'real' : 'said');
    }
    if (verb === 'delay') { delay = Number(a); return done(); }
    if (verb === 'answer') { words = Number(a); pause = Number(b); return done(); }
    if (verb === 'cut') { link.stop(); await link.start(); return done(); }
    if (verb === 'crash') { engine.closeAllConnections(); return done(); }
    if (verb === 'hold') { hold = a === 'on'; return done(); }
    if (verb === 'drop') { workspaces = workspaces.filter((w) => w.id !== Number(a)); return done(); }
    if (verb === 'log') return done(JSON.stringify({ ...log, chats: [...chats].map(([id, c]) => ({ id, messages: c.messages })) }));
    res.writeHead(404);
    return res.end();
  });
  await listen(control);

  const stop = () => {
    link.stop(); engine.close(); control.close();
    fs.rmSync(dir, { recursive: true, force: true });
    process.exit(0);
  };
  process.stdin.on('end', stop);
  process.stdin.on('close', stop);
  process.stdin.resume();
  console.log(JSON.stringify({ port: link.status().port, fingerprint: q.get('f'), code: q.get('c'), controlPort: control.address().port }));
})().catch((e) => { console.error(e); process.exit(1); });
