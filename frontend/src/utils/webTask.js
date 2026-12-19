// Web tasks (docs/web-tasks.md): what the chat shows of a task, from the events of the desktop app (webtask.js).
// A pure function, so it can be tested without the app: reduce(state, event) -> new state.

export const initialWebTask = (task = '') => ({ status: 'starting', task, steps: [], ask: null, answer: '', url: '', title: '', error: '' });

// Saved web tasks are prompt templates with this tag (Templates in the chat); choosing one turns "Web task" on.
export const WEB_TASK_TAG = 'web-task';
export const isWebTaskTemplate = (template) => Boolean(template && String(template.tags || '').split(/[,\s]+/).includes(WEB_TASK_TAG));

export function reduceWebTask(state, e) {
  if (!e || !e.type) return state;
  switch (e.type) {
    case 'started':
      return { ...state, status: 'running', folder: e.folder || state.folder || '', ...(e.taskId ? { taskId: e.taskId } : {}) };
    case 'step':
      return {
        ...state,
        status: 'running',
        steps: [...state.steps, e.extra ? { action: e.action, detail: e.detail || '', extra: e.extra } : { action: e.action, detail: e.detail || '' }],
        url: e.url || state.url,
        title: e.title || state.title,
      };
    case 'ask':
      // native: after the yes here the desktop app asks once more in a dialog of its own (a command, a file that runs)
      return { ...state, ask: { qid: e.qid, kind: e.ask, text: e.text || '', url: e.url || '', siteKind: e.kind || '', ...(e.extra ? { extra: e.extra } : {}), ...(e.native ? { native: true } : {}) } };
    case 'answer':
      // findings: the notes the task wrote down on its pages (desktop/webtask-context.js), for a follow-up
      return { ...state, status: 'done', ask: null, answer: e.text || '', url: e.url || state.url, title: e.title || state.title, files: e.files || state.files || [], facts: e.facts || null, ...withFindings(e.findings) };
    case 'error':
      // stop: why the task ended, in parts ({ why: 'loop' | 'blocked', ... }), when the desktop app knows it
      return { ...state, status: 'error', ask: null, error: e.text || '', files: e.files || state.files || [], ...(e.stop && typeof e.stop === 'object' ? { stop: e.stop } : {}), ...(e.built ? { built: true } : {}),
        ...(typeof e.lang === 'string' && /^[a-z]{2}$/.test(e.lang) ? { lang: e.lang } : {}) };
    case 'stopped':
      return { ...state, status: 'stopped', ask: null, paused: false, files: e.files || state.files || [] };
    case 'window-closed':
      // the user closed the browser window: the task ends (its "ended" follows, or the chat stops waiting for it)
      return { ...state, ask: null, paused: false };
    case 'show-card':
      // "Zum Chat" in the task window: the open card is scrolled into view again (WebTaskCard.jsx)
      return { ...state, shown: (state.shown || 0) + 1 };
    case 'paused':
      return { ...state, paused: true };
    case 'resumed':
      return { ...state, paused: false };
    case 'ended':
      // the end of the run: a task that ended without an answer, error or stop is not finished
      return state.status === 'running' || state.status === 'starting' ? { ...state, status: 'error', ask: null } : { ...state, ask: null };
    default:
      return state;
  }
}

// After the user answered a question in the chat, the question is gone until the next one.
export const answered = (state, qid) => (state.ask && state.ask.qid === qid ? { ...state, ask: null } : state);

// The user said yes on the card to a question that the desktop app asks once more in a dialog of its own: until that
// dialog is answered the card says where to answer, instead of vanishing (2.8.0-p1: "Apply this change" looked lost).
export const replying = (state, qid, answer) => (state.ask && state.ask.qid === qid && state.ask.native && answer && answer.ok
  ? { ...state, ask: { ...state.ask, waiting: true } }
  : answered(state, qid));

// The desktop app's answer to the reply. 'asking': its dialog for this question is already open, so the card keeps waiting.
// 'busy' (another dialog was open, nobody was asked, or the reply failed): the question is shown again to answer.
// Anything else: the question is gone (answered, or its task ended meanwhile).
export function replied(state, qid, r, open) {
  if (r && r.error === 'asking') return state;
  if (r && r.error === 'busy' && open && open.qid === qid) {
    if (state.ask && state.ask.qid !== qid) return state;
    if (state.status !== 'running' && state.status !== 'starting') return answered(state, qid);
    return { ...state, ask: { ...open, waiting: false } };
  }
  return answered(state, qid);
}

// The notes of a web task ("host: fact", at most 15): only when there are some
const withFindings = (list) => {
  const found = Array.isArray(list) ? list.filter((x) => typeof x === 'string' && x.trim()).slice(0, 15) : [];
  return found.length ? { findings: found } : {};
};

// A follow-up ("and the 14th?"): the last finished web task of this chat, if the newest answer is one, with its notes.
export function previousWebTask(messages) {
  for (let k = messages.length - 1; k > 0; k--) {
    const m = messages[k];
    if (m.role !== 'assistant') continue;
    // a web task answer loaded with its chat from the engine (the task ended while another chat was open)
    if (!m.webTask && m.sources && m.sources.web_task) {
      const asked = messages[k - 1];
      return { task: asked && asked.role === 'user' ? asked.content : '', answer: m.sources.answer || m.content || '', ...withFindings(m.sources.findings) };
    }
    if (!m.webTask || m.webTask.status !== 'done') return null;
    const asked = messages[k - 1];
    // a follow-up of a follow-up: the whole task it stood for, not only its last words
    return { task: m.webTask.fullTask || (asked && asked.role === 'user' ? asked.content : ''), answer: m.webTask.answer || m.content || '', ...withFindings(m.webTask.findings) };
  }
  return null;
}

// A follow-up ("and next week?") saved as a template or repeated on a schedule runs without the chat around it
// (2.5.0 acceptance test: a weekly repeat of a follow-up did not know what it was about). The saved task is the task
// before it with the follow-up: label is the translated word that introduces the follow-up.
export function selfContainedTask(task, previous, label = 'Follow-up:') {
  const now = String(task || '').trim();
  const before = previous && String(previous.task || '').trim();
  if (!now || !before) return now;
  return `${before}\n\n${label} ${now}`.slice(0, 2000);
}

// The chat of a running web task, loaded again after the user was in another chat: its saved messages, then the
// question and the card of the running task (with a question it waits for). The id may come as a number or a string.
export function withLiveTask(messages, live, chatId) {
  if (!live || live.chatId == null || chatId == null || String(live.chatId) !== String(chatId)) return messages;
  const saved = messages.filter((m) => !m.greeting && m.liveId !== live.id);
  return [...saved, live.user, live.card];
}

// The title of a chat that holds a web task: the task, at once (not "New Chat" like an empty chat)
export const isUntitledChat = (title) => !title || title === 'New Chat' || title === 'Untitled Chat';
// The title of a chat: its first question or task in one line, without a list mark in front, cut at a word boundary
// with an ellipsis; the same rule as the engine's (backend/app/services/chat_title.py)
const LIST_MARK = /^(?:[\u2022\u25CF\u25E6\u2023\u2043\u00B7\u30FB\u25AA\u25A0]+\s*|(?:[*>#-]+|\d{1,3}[.)])\s+)/;
export function chatTitleOf(text, limit = 50) {
  let one = String(text || '').replace(/\s+/g, ' ').trim();
  for (let before = null; before !== one;) { before = one; one = one.replace(LIST_MARK, '').trim(); }
  if (one.length <= limit) return one;
  let cut = one.slice(0, limit);
  const space = cut.lastIndexOf(' ');
  if (space >= Math.floor(limit / 2)) cut = cut.slice(0, space);
  return `${cut.replace(/[ ,.;:\u060C\u061B-]+$/, '')}\u2026`;
}

// Can this page start web tasks? Only in the desktop app, which has the browser window and the bridge.
// available === false: the desktop app has it switched off on this system (macOS); then there is no web task and no
// terminal, and the message box says so (webTasksOffHere).
const desktopWebTask = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.webTask) || null;
export const webTaskBridge = () => { const b = desktopWebTask(); return b && b.available !== false ? b : null; };
export const webTasksOffHere = () => { const b = desktopWebTask(); return Boolean(b && b.available === false); };

// What the desktop app knows about a model for web tasks: { fit: 'good' | 'limited' | 'unsuitable' | '', stronger }.
// stronger: a model that is already on this PC and suits web tasks better ('' when there is none). Asked once a minute
// per model at most; an older desktop app, or one that fails, knows nothing.
const ADVICE_FOR_MS = 60 * 1000;
const adviceCache = new Map();
export function modelAdviceOf(bridge, model, now = Date.now()) {
  const name = String(model || '').trim();
  const nothing = { fit: '', stronger: '' };
  if (!name || !bridge || typeof bridge.modelAdvice !== 'function') return Promise.resolve(nothing);
  const had = adviceCache.get(name);
  if (had && now - had.at < ADVICE_FOR_MS) return had.advice;
  const advice = Promise.resolve().then(() => bridge.modelAdvice(name)).then((r) => {
    const fit = r && ['good', 'limited', 'unsuitable'].includes(r.fit) ? r.fit : '';
    const stronger = r && typeof r.stronger === 'string' && r.stronger !== name ? r.stronger.slice(0, 200) : '';
    return { fit, stronger: fit === 'limited' || fit === 'unsuitable' ? stronger : '' };
  }).catch(() => nothing);
  adviceCache.set(name, { at: now, advice });
  if (adviceCache.size > 50) adviceCache.delete(adviceCache.keys().next().value);
  return advice;
}

// After a web task that stopped or was not finished: may the card offer "Retry with {model}"? Only for a web task
// (not a task in a project folder) that has its text, and only with a stronger model that is already on this PC.
export function retryModelOf(task, advice) {
  if (!task || task.folder || !String(task.fullTask || task.task || '').trim()) return '';
  if (task.status !== 'error' && task.status !== 'stopped') return '';
  const stronger = advice && typeof advice.stronger === 'string' ? advice.stronger : '';
  return stronger && stronger !== task.model ? stronger : '';
}

// A chat question that is a job on a named site ("Buche mir bei der Praxis ... (http://127.0.0.1:8602) einen Termin",
// owner demo 17 Dec, D1): the chat model can only say "I can't connect"; the chat offers the web task in one click.
// Both are needed: an address or a domain, and a verb of doing (book, buy, order, reserve, fill in, sign up, look up).
const SITE = /https?:\/\/\S+|\bwww\.\S+|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b|\blocalhost:\d+|\b[a-z0-9-]+\.(?:com|de|org|net|io|at|ch|fr|es|it|tr|ir|cn|jp|co|eu|info|app|shop|uk|nl)\b/i;
const DOING = new RegExp([
  String.raw`\b(?:book|buy|order|reserve|fill (?:in|out)|sign up|register|look (?:\w+ ){0,2}up|check (?:the )?(?:price|availability|opening))`,
  String.raw`\b(?:buche|buch\b|kauf|bestell|reservier|ausf\u00fcll|f\u00fcll\w* \S+ aus|anmeld|registrier|nachschau|schau\w* \S+ nach)`,
  String.raw`\b(?:reserv|compr|pid[ea]|pedir|rellen|r\u00e9serv|ach[e\u00e8]t|command|rempli|prenot|ordin|compil|rezervasyon|sat\u0131n al|sipari\u015f|doldur)`,
  '\u9884\u8ba2|\u9884\u7ea6|\u9884\u5b9a|\u8d2d\u4e70|\u586b\u5199|\u4e88\u7d04|\u8cfc\u5165|\u6ce8\u6587|\u8a18\u5165',
  '\u062d\u062c\u0632|\u0627\u0634\u062a\u0631|\u0634\u0631\u0627\u0621|\u0627\u0637\u0644\u0628|\u0627\u0645\u0644\u0623|\u0631\u0632\u0631\u0648|\u062e\u0631\u06cc\u062f|\u0628\u062e\u0631|\u0633\u0641\u0627\u0631\u0634|\u0646\u0648\u0628\u062a|\u062b\u0628\u062a\u200c?\u0646\u0627\u0645',
].join('|'), 'iu');
export const asksForWebTask = (text) => SITE.test(String(text || '')) && DOING.test(String(text || ''));

// Where a question goes: 'task' (the web task / terminal of the desktop app) or 'chat'. Only the switches above the
// message box decide it, nothing left over from an earlier task (2.7.0 rc1 §50: questions went on to the task runner
// after "Web task" was turned off, until StarkLLM was restarted).
export function chatRoute({ bridge, useWebTask, offline, useTerminal, terminalFolder }) {
  if (!bridge) return 'chat';
  if (useWebTask && !offline) return 'task';
  if (useTerminal && terminalFolder) return 'task';
  return 'chat';
}

// The switches after "Web task" was clicked: turned off, it turns the terminal off too, so no task mode is left on
export const toggledWebTask = ({ useWebTask, useTerminal }) => (useWebTask ? { useWebTask: false, useTerminal: false } : { useWebTask: true, useTerminal });

// The stop button and the busy message box: a chat answer that is being written, or the running task in its own chat
// (another chat, or a new one, can be used while a task runs or waits for the user)
export function busyHere({ generating, task, activeChatId }) {
  if (generating) return true;
  if (!task) return false;
  return task.chatId == null || String(task.chatId) === String(activeChatId);
}

// After "Stop" or closing the browser window, the chat waits this long for the task to end, then lets it go
export const WEB_TASK_STOP_GRACE_MS = 5000;

// The events of this task only (a task that was let go may still send its own end later)
export const isEventOf = (taskId, e) => Boolean(e) && (!taskId || !e.id || e.id === taskId);

// A web task that runs or waits outside the chat on screen (another chat, or a task the app lost track of): a bar
// above the chat shows it with "Stop", so it never goes on without a control (2.7.0 rc2 §51: a task that waited for
// an answer was left with "New chat"; every later web task only said "already running" until StarkLLM was restarted).
// task: the running task ({ chatId, waiting }) or null; stray: the desktop app said "busy" for a task this page does
// not know (the page was loaded again while a task ran).
export function webTaskElsewhere({ task, stray, activeChatId }) {
  if (task) {
    if (task.chatId == null || String(task.chatId) === String(activeChatId)) return null; // its chat has the stop button
    return { waiting: Boolean(task.waiting), chatId: task.chatId, stray: false, terminal: Boolean(task.terminal) };
  }
  return stray ? { waiting: false, chatId: null, stray: true, terminal: false } : null;
}

// A task with the terminal (a project folder) is a terminal task. The terminal and web tasks share the one task runner
// of the desktop app (desktop/webtask.js: one task at a time), so a terminal task that waits for "Apply" blocks a new
// web task; the bar and the "already running" message then name the terminal task, not a web task (2.7.0 rc4 §53:
// a waiting terminal change was shown as "A web task in another chat is waiting", and every web task was refused).
export const isTerminalTask = ({ useTerminal, terminalFolder }) => Boolean(useTerminal && terminalFolder);

// A new chat starts with every mode switch off: Terminal, Compare models and Web task (2.7.0 rc4 §53: they stayed on
// in a new chat, where the next question went to the terminal or to two models unnoticed). The project folder of the
// terminal is kept for the workspace; only the switch goes off.
// 2.7.0 rc6 §54: the compare picker ("Second model…") lived inside the message box and stayed open in a new chat, and
// the terminal's folder chip ("Terminal: invoice-project") looked switched on although it was off. The picker is one
// of the modes now (comparePicking), and an off terminal shows as the plain "Terminal" button (terminalChip).
export const NEW_CHAT_MODES = Object.freeze({ useWebTask: false, useTerminal: false, compareModel: '', comparePicking: false });

// Every mode switch off, through the setters of the app: { useWebTask, useTerminal, compareModel, comparePicking }.
export function resetChatModes(set) {
  for (const [mode, off] of Object.entries(NEW_CHAT_MODES)) {
    if (typeof set[mode] !== 'function') throw new Error(`no setter for the mode ${mode}`);
    set[mode](off);
  }
}

// "+" (a new chat): the engine makes the chat, the chat list gets it, and every mode switch goes off. The handler of
// App.jsx is this function, so a test runs the same way (tests/chatModes54.test.mjs).
//   deps: { workspace, fetch, headers, abort, onUnauthorized, onCreated(chat), modes: setters for resetChatModes }
export async function createNewChat({ workspace, fetch: fetchImpl, headers, abort, onUnauthorized, onCreated, modes }) {
  if (!workspace) return null;
  if (abort) abort();
  const res = await fetchImpl(`/api/v1/chat/sessions/${workspace.id}`, { method: 'POST', headers });
  if (res.status === 401) { if (onUnauthorized) onUnauthorized(); return null; }
  if (!res.ok) return null;
  const chat = await res.json();
  resetChatModes(modes);
  if (onCreated) onCreated(chat);
  return chat;
}

// What the terminal shows in the row of switches: 'choose' (no folder yet: "Terminal" opens the folder dialog), 'off'
// (a folder is kept for the workspace, the switch is off: the plain "Terminal" button turns it on in that folder) or
// 'on' ("Terminal ON: <folder>" with its ×).
export function terminalChip({ terminalFolder, useTerminal }) {
  if (!terminalFolder) return 'choose';
  return useTerminal ? 'on' : 'off';
}

// "Show the terminal in the + menu" (Settings): kept in utils/terminalSetting.js, here for App.jsx's one import
export { terminalEnabled } from './terminalSetting.js';
