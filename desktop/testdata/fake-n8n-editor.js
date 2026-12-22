// A stand-in for n8n's editor (n8n 3.5) for the tests of the n8n tutor (test/n8n-tutor.test.js): plain HTML with the
// same data-test-id marks as the real editor (found in a real n8n 3.5.4, 17 Dec 2026), a small DOM to run the tutor's
// page script on (n8n-tutor-page.js, unchanged), and the editor's reactions to clicks and typing. No browser, no n8n.
const vm = require('node:vm');
const { TUTOR_SCRIPT } = require('../n8n-tutor-page');

// ── a small DOM: enough for the tutor's page script ──
const VOID = new Set(['input', 'meta', 'br', 'img', 'link']);
class El {
  constructor(tag, attrs = {}) { this.tagName = tag.toUpperCase(); this.attrs = attrs; this.kids = []; this.parentElement = null; }
  get children() { return this.kids.filter((k) => k instanceof El); }
  get hidden() { return /display:\s*none/.test(this.attrs.style || '') || ['HEAD', 'TITLE', 'META'].includes(this.tagName); }
  get innerText() {
    if (this.hidden) return '';
    if (this.tagName === 'INPUT') return '';
    const parts = this.kids.map((k) => (k instanceof El ? k.innerText : k));
    return parts.join(['DIV', 'LI', 'P', 'HEADER', 'UL', 'DIALOG'].includes(this.tagName) ? '\n' : '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
  }
  get value() { return this.attrs.value || ''; }
  getAttribute(n) { return n in this.attrs ? String(this.attrs[n]) : null; }
  tree() { return this.children.flatMap((k) => [k, ...k.tree()]); }
  matches(sel) {
    return sel.split(',').some((one) => {
      const m = one.trim().match(/^([a-z0-9]*)((?:\[[^\]]+\])*)$/i);
      if (!m) throw new Error(`the stand-in DOM does not know the selector ${one}`);
      if (m[1] && m[1].toUpperCase() !== this.tagName) return false;
      return (m[2].match(/\[[^\]]+\]/g) || []).every((a) => {
        const [, n, v] = a.match(/^\[([^=\]]+)(?:="?([^"\]]*)"?)?\]$/);
        return n in this.attrs && (v === undefined || String(this.attrs[n]) === v);
      });
    });
  }
  querySelectorAll(sel) { return this.tree().filter((x) => x.matches(sel)); }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  getBoundingClientRect() {
    for (let p = this; p; p = p.parentElement) if (p.hidden) return { left: 0, top: 0, width: 0, height: 0 };
    return { left: 10, top: 10, width: 100, height: 20 };
  }
}
function parse(html) {
  const root = new El('#document');
  const stack = [root];
  const re = /<\/([a-zA-Z0-9]+)\s*>|<([a-zA-Z0-9]+)((?:\s+[^\s=>/]+(?:="[^"]*")?)*)\s*\/?>|([^<]+)/g;
  for (let m = re.exec(html); m; m = re.exec(html)) {
    const top = stack[stack.length - 1];
    if (m[1]) { const at = stack.map((x) => x.tagName).lastIndexOf(m[1].toUpperCase()); if (at > 0) stack.length = at; continue; }
    if (m[2]) {
      const attrs = {};
      for (const a of (m[3] || '').matchAll(/([^\s=]+)(?:="([^"]*)")?/g)) attrs[a[1]] = (a[2] || '').replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&amp;/g, '&');
      const el = new El(m[2], attrs);
      el.parentElement = top === root ? null : top;
      top.kids.push(el);
      if (!VOID.has(m[2].toLowerCase())) stack.push(el);
      continue;
    }
    if (m[4] && m[4].trim()) top.kids.push(m[4].replace(/&lt;/g, '<').replace(/&amp;/g, '&'));
  }
  return root;
}
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');

const HOURS = ['Midnight', '1am', '2am', '3am', '4am', '5am', '6am', '7am', '8am', '9am', '10am', '11am', 'Noon', '1pm', '2pm', '3pm', '4pm', '5pm', '6pm', '7pm', '8pm', '9pm', '10pm', '11pm'];
const NODES = ['Schedule Trigger', 'RSS Read', 'RSS Feed Trigger', 'Aggregate', 'Aggregate Data', 'Schedule Helper', 'Edit Fields (Set)', 'Send Email'];

// The editor. opts: version ('3.5.4'), signedIn (true), hourId ('parameter-input-triggerAtHour': another one makes the
// page not match), feedWorks (true), headlines
function createEditor({ version = '3.5.4', signedIn = true, hourId = 'parameter-input-triggerAtHour', feedWorks = true, headlines = ['First headline', 'Second headline'] } = {}) {
  const s = {
    signedIn, path: '/', search: '', id: 'Wf7Tutor1', name: 'My workflow', editingName: false, nodes: [], creator: null, search_: '', ndv: -1,
    hourOpen: false, executed: '', logsOpen: false, clicks: [], typed: [], published: false, opened: [],
  };
  const sentry = Buffer.from(JSON.stringify({ dsn: '', environment: 'production', release: `n8n@${version}` })).toString('base64');
  const node = (n, k) => {
    const last = k === s.nodes.length - 1;
    const status = s.executed === 'ok' ? '<div data-test-id="canvas-node-status-success"></div>' : s.executed === 'failed' && k === 1 ? '<div data-test-id="canvas-node-status-mark-error"></div>' : '';
    return `<div data-test-id="canvas-node"><div data-test-id="canvas-default-node">${esc(n.name)}</div>${status}${last ? '<div data-test-id="canvas-handle-plus-wrapper"><g data-test-id="canvas-handle-plus"></g></div>' : ''}</div>`;
  };
  const params = (n) => {
    if (n.name === 'Schedule Trigger') {
      const opts = s.hourOpen ? `<ul>${HOURS.map((h) => `<li data-test-id="parameter-input-item">${h}</li>`).join('')}</ul>` : '';
      return `<div data-test-id="parameter-input-daysInterval"><input value="1"></div><div data-test-id="${hourId}"><input readonly value="${HOURS[n.hour]}"></div>${opts}<div data-test-id="parameter-input-triggerAtMinute"><input value="${n.minute}"></div>`;
    }
    if (n.name === 'RSS Read') return `<div data-test-id="parameter-input-url"><input data-test-id="parameter-input-field" value="${esc(n.url)}"></div>`;
    if (n.name === 'Aggregate') return `<div data-test-id="parameter-input-fieldToAggregate"><input data-test-id="parameter-input-field" value="${esc(n.field)}"></div>`;
    return '';
  };
  function html() {
    const head = `<head><title>${s.signedIn ? `${esc(s.name)} - n8n` : 'n8n.io - Workflow Automation'}</title><meta name="n8n:config:sentry" content="${sentry}"></head>`;
    if (!s.signedIn) return `<html>${head}<body><div data-test-id="signin-form"><div data-test-id="auth-form">Sign in<input><button data-test-id="form-submit-button">Sign in</button></div></div></body></html>`;
    const name = `<div data-test-id="workflow-name-input"><div data-test-id="inline-editable-area"><span data-test-id="inline-edit-preview">${esc(s.name)}</span>${s.editingName ? `<input data-test-id="inline-edit-input" value="${esc(s.name)}">` : ''}</div></div>`;
    const canvas = `<div data-test-id="canvas">${s.nodes.length ? s.nodes.map(node).join('') : '<div data-test-id="canvas-add-button"><button data-test-id="canvas-plus-button"></button>Add first step…</div>'}</div>`;
    const list = NODES.filter((n) => !s.search_ || n.toLowerCase().includes(s.search_.toLowerCase().split(' ')[0]));
    const creator = s.creator ? `<div data-test-id="node-creator"><input data-test-id="node-creator-search-bar" value="${esc(s.search_)}">${list.map((n) => `<div data-test-id="item-iterator-item"><div data-test-id="node-creator-node-item"><span data-test-id="node-creator-item-name">${n}</span><p data-test-id="node-creator-item-description">About ${n}</p></div></div>`).join('')}</div>` : '';
    const ndv = s.ndv >= 0 ? `<dialog data-test-id="ndv"><button data-test-id="ndv-close-button"></button><div data-test-id="node-parameters">${params(s.nodes[s.ndv])}</div></dialog>` : '';
    const logs = `<div data-test-id="logs-panel"><header data-test-id="logs-overview-header">Logs</header>${s.logsOpen && s.executed === 'ok' ? `<div data-test-id="logs-overview-body">Success</div><div data-test-id="log-details-output">OUTPUT\n1 item\ntitle\n${headlines.map((h, i) => `<div>${i}:${esc(h)}</div>`).join('')}</div>` : ''}</div>`;
    return `<html>${head}<body>${name}<button data-test-id="workflow-open-publish-modal-button">Publish</button>${canvas}<button data-test-id="execute-workflow-button">Execute</button>${creator}${ndv}${logs}</body></html>`;
  }
  const mark = (el) => { for (let p = el; p; p = p.parentElement) if (p.attrs['data-test-id']) return p; return el; };

  function onClick(el) {
    const id = mark(el).attrs['data-test-id'] || '';
    s.clicks.push(id);
    if (id === 'canvas-plus-button') { s.creator = { after: -1 }; s.search_ = ''; } else if (id === 'canvas-handle-plus') { s.creator = { after: s.nodes.length - 1 }; s.search_ = ''; } else if (id === 'node-creator-node-item' || id === 'node-creator-item-name') {
      const name = mark(el).attrs['data-test-id'] === 'node-creator-item-name' ? el.innerText : mark(el).querySelector('[data-test-id="node-creator-item-name"]').innerText;
      s.nodes.push({ name, hour: 0, minute: 0, url: '', field: '' });
      s.creator = null;
      s.ndv = s.nodes.length - 1;
      s.search = ''; // n8n saves the new workflow by itself: the address loses "?new=true"
    } else if (id === 'ndv-close-button') { s.ndv = -1; s.hourOpen = false; } else if (id === 'inline-edit-preview') s.editingName = true;
    else if (id === 'parameter-input-item') { s.nodes[s.ndv].hour = HOURS.indexOf(el.innerText); s.hourOpen = false; } else if (id === hourId) s.hourOpen = true;
    else if (id === 'execute-workflow-button') {
      const [a, b, c] = s.nodes;
      s.executed = feedWorks && a && a.name === 'Schedule Trigger' && b && b.name === 'RSS Read' && /^https?:/.test(b.url) && c && c.name === 'Aggregate' && c.field === 'title' ? 'ok' : 'failed';
    } else if (id === 'logs-overview-header') s.logsOpen = !s.logsOpen;
    else if (id === 'workflow-open-publish-modal-button') s.published = true;
  }
  function onType(el, value, enter) {
    const id = el.attrs['data-test-id'] === 'parameter-input-field' || !el.attrs['data-test-id'] ? mark(el.parentElement || el).attrs['data-test-id'] : el.attrs['data-test-id'];
    s.typed.push([id, value]);
    if (id === 'node-creator-search-bar') s.search_ = value;
    else if (id === 'inline-edit-input') { s.name = value; if (enter) s.editingName = false; } else if (id === 'parameter-input-triggerAtMinute') s.nodes[s.ndv].minute = Number(value);
    else if (id === 'parameter-input-url') s.nodes[s.ndv].url = value;
    else if (id === 'parameter-input-fieldToAggregate') s.nodes[s.ndv].field = value;
  }

  // the page driver of n8n-tutor-core.js over this editor, with the tutor's page script running on the stand-in DOM
  let numbered = new Map();
  let doc = null;
  const render = () => {
    const root = parse(html());
    doc = Object.assign(root, { title: root.querySelector('title') ? root.querySelector('title').kids.join('') : '' });
  };
  const run = (expr) => {
    render();
    numbered = new Map();
    let k = 0;
    const window = { atob: (b) => Buffer.from(b, 'base64').toString('latin1'), location: { pathname: s.path }, __starkllmNumber: (el) => { const n = 1000 + k++; numbered.set(n, el); return n; } };
    return vm.runInNewContext(`${TUTOR_SCRIPT}\n${expr}`, { window, document: doc, JSON });
  };
  const page = {
    async open(url) {
      const u = new URL(url);
      s.opened.push(url);
      if (!s.signedIn) { s.path = '/signin'; s.search = '?redirect=%2Fworkflow%2Fnew'; return; }
      s.path = u.pathname === '/workflow/new' ? `/workflow/${s.id}` : u.pathname;
      s.search = u.pathname === '/workflow/new' ? '?new=true' : '';
    },
    url: async () => `http://127.0.0.1:5678${s.path}${s.search}`,
    state: async (signinId) => run(`window.__starkllmTutor.state(${JSON.stringify(signinId)})`),
    find: async (target, text) => run(`window.__starkllmTutor.find(${JSON.stringify(target)}, ${JSON.stringify(text)})`),
    count: async (target, text) => run(`window.__starkllmTutor.count(${JSON.stringify(target)}, ${JSON.stringify(text)})`),
    text: async (target, text) => run(`window.__starkllmTutor.text(${JSON.stringify(target)}, ${JSON.stringify(text)})`),
    value: async (target, text) => run(`window.__starkllmTutor.value(${JSON.stringify(target)}, ${JSON.stringify(text)})`),
    async click(n) { const el = numbered.get(n); if (!el) throw new Error('the element is no longer on the page'); onClick(el); return { done: true }; },
    async type(n, value, enter) { const el = numbered.get(n); if (!el) throw new Error('the field is no longer on the page'); onType(el, String(value), enter); return { kind: '' }; },
  };
  return { page, state: s, signIn: () => { s.signedIn = true; } };
}

module.exports = { createEditor, parse, HOURS };
