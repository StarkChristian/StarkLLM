// The rules for each call of a connection's tool (docs/connections.md, "Safety model"), on top of the yes in the chat:
//  * read tools may be allowed for this session and this chat (until StarkLLM closes or "Stop all connections"); they ask
//    again when content of another source (documents, mails, the web, another connection) is in the chat: what it says
//    could be sent on in the arguments;
//  * write tools ask every time, with a tick when content of another source is in the chat; exec, send and delete tools ask every time, show the full arguments and can never be
//    allowed for the session;
//  * after a tool returned content from an untrusted source (notes, mail, files, web pages) into a chat, an exec, send or
//    delete tool in that chat needs a second, explicit tick: the content might carry hidden instructions. The content
//    stays in the chat, so this is remembered: "Stop all connections", the offline switch and a restart do not end it;
//  * every call is written to an audit log (time, connection, tool, arguments, size of the result, outcome).
//  * the user's standing level for a connection (permissions-core.js, `standing`): 'never' closes all its tools of that kind,
//    'allow' lets its reading tools run without the card in every chat (still not after content of another source).
// No Electron here: desktop/test/connections.test.js tests it.
const fs = require('fs');
const path = require('path');

const MAX_ARGS_CHARS = 4000;

const MAX_TAINTED = 5000;

function createPolicy({ auditFile = null, taintFile = null, now = () => new Date(), maxKeep = 5000, maxBytes = 4 * 1024 * 1024, standing = () => '' } = {}) {
  const session = new Set(); // "<server>/<tool>" allowed for this session (read tools only)
  const tainted = new Map(); // chat id -> { server, tool, time }
  let memory = [];
  if (taintFile) {
    try {
      for (const [chat, t] of JSON.parse(fs.readFileSync(taintFile, 'utf8')).chats) tainted.set(String(chat), t);
    } catch { /* no file yet */ }
  }
  function saveTaint() {
    if (!taintFile) return;
    while (tainted.size > MAX_TAINTED) tainted.delete(tainted.keys().next().value);
    try {
      fs.mkdirSync(path.dirname(taintFile), { recursive: true });
      // a chat that has no number yet does not outlive a restart
      fs.writeFileSync(`${taintFile}.tmp`, JSON.stringify({ v: 1, chats: [...tainted].filter(([chat]) => chat !== 'default') }));
      fs.renameSync(`${taintFile}.tmp`, taintFile);
    } catch { /* remembered until StarkLLM closes */ }
  }
  const key = (serverId, tool, chatId) => `${chatKey(chatId)}|${serverId}/${tool}`;
  const chatKey = (chatId) => String(chatId || 'default').slice(0, 80);

  function check({ serverId, tool, tier, chatId }) {
    const taint = tainted.get(chatKey(chatId)) || null;
    const others = Boolean(taint) && (taint.mixed === true || !taint.serverId || taint.serverId !== String(serverId || ''));
    let level = '';
    try { level = String(standing(String(serverId || ''), tier) || ''); } catch { level = ''; }
    const allowed = tier === 'read' && (session.has(key(serverId, tool, chatId)) || level === 'allow') && !others && level !== 'never';
    return {
      tier,
      blocked: tier === 'blocked' || level === 'never',
      sessionAllowed: allowed,
      ask: !allowed,
      canAllowSession: tier === 'read',
      // a tool that changes, runs, sends or deletes after untrusted content: the second tick
      needsCheck: (tier === 'exec' && Boolean(taint)) || (tier === 'write' && others),
      taintedBy: taint ? `${taint.server} / ${taint.tool}` : '',
      // outside data was read into this chat (outside-data.js): content of another source, or what a connection
      // returned that it marks as outside (n8n: the output of a run). n8n.js asks before building or running then.
      outside: Boolean(taint) && (others || taint.outside === true),
    };
  }

  function allowSession({ serverId, tool, tier, chatId }) {
    if (tier !== 'read') return false; // never for write, exec, send or delete
    session.add(key(serverId, tool, chatId));
    return true;
  }

  // approval = what the tool card in the chat sends: { confirmed: the user pressed the button, checked: the second tick }
  function authorize({ serverId, tool, tier, chatId, approval = {} }) {
    if (tier === 'blocked') return { ok: false, error: 'tool-blocked' };
    const c = check({ serverId, tool, tier, chatId });
    if (c.blocked) return { ok: false, error: 'tool-blocked' };
    if (tier === 'read' && c.sessionAllowed) return { ok: true, auto: !approval.confirmed };
    if (approval.confirmed !== true) return { ok: false, error: 'needs-approval' };
    if (c.needsCheck && approval.checked !== true) return { ok: false, error: 'needs-check' };
    return { ok: true, auto: false };
  }

  // outside: the result is outside data even though it came from the same connection (outside-data.js); once set
  // for a chat it stays
  function noteResult({ chatId, untrusted, server, serverId, tool, outside = false }) {
    if (!untrusted) return;
    const chat = chatKey(chatId);
    const before = tainted.get(chat);
    const id = String(serverId || '');
    const mixed = Boolean(before) && (before.mixed === true || String(before.serverId || '') !== id);
    const out = outside === true || Boolean(before && before.outside === true);
    // the card names the source of the outside data, not a later plain answer of the same connection
    const keep = Boolean(before && before.outside === true) && outside !== true;
    const src = keep ? { server: before.server, tool: before.tool, serverId: String(before.serverId || '') } : { server: String(server || ''), tool: String(tool || ''), serverId: id };
    if (before && before.mixed === mixed && Boolean(before.outside) === out && before.server === src.server && before.tool === src.tool) return;
    tainted.delete(chat); // newest last
    tainted.set(chat, { server: src.server, ...(src.serverId ? { serverId: src.serverId } : {}), tool: src.tool, time: now().toISOString(), ...(mixed ? { mixed } : {}), ...(out ? { outside: true } : {}) });
    saveTaint();
  }

  function stopAll() {
    session.clear();
  }

  function readAll() {
    if (!auditFile) return memory.slice();
    const out = [];
    try {
      for (const line of fs.readFileSync(auditFile, 'utf8').split('\n')) {
        if (!line.trim()) continue;
        try { out.push(JSON.parse(line)); } catch { /* half-written line */ }
      }
    } catch { /* no log yet */ }
    return out;
  }

  function audit({ server, serverId, tool, tier, args, resultBytes = 0, outcome = 'ok', error = '', ms = 0, auto = false }) {
    let argText = '';
    try { argText = JSON.stringify(args === undefined ? {} : args); } catch { argText = '[not serialisable]'; }
    if (argText.length > MAX_ARGS_CHARS) argText = `${argText.slice(0, MAX_ARGS_CHARS)}… (${argText.length} characters)`;
    const entry = {
      time: now().toISOString(), server: String(server || ''), serverId: String(serverId || ''), tool: String(tool || ''), tier: String(tier || ''),
      args: argText, resultBytes: Number(resultBytes) || 0, outcome, error: String(error || '').slice(0, 300), ms: Math.round(ms), auto: Boolean(auto),
    };
    if (!auditFile) {
      memory.push(entry);
      if (memory.length > maxKeep) memory = memory.slice(-maxKeep);
      return entry;
    }
    try {
      fs.mkdirSync(path.dirname(auditFile), { recursive: true });
      fs.appendFileSync(auditFile, JSON.stringify(entry) + '\n');
      if (fs.statSync(auditFile).size > maxBytes) {
        const keep = readAll().slice(-maxKeep);
        fs.writeFileSync(auditFile, keep.map((e) => JSON.stringify(e)).join('\n') + '\n');
      }
    } catch { /* the log must never stop a call */ }
    return entry;
  }

  return {
    check, allowSession, authorize, noteResult, stopAll, audit,
    auditList: (limit = 200) => readAll().reverse().slice(0, limit),
    sessionAllowed: () => [...session],
  };
}

module.exports = { createPolicy };
