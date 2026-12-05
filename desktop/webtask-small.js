// Web tasks with small local models (docs/web-tasks.md, "Small models"). Models of about 9B and less, and models
// without the "tools" capability, need a narrower way to choose a step, and code that notices when they go in circles.
// What is here, as plain functions without Electron (webtask-core.js uses them, the tests run them with a scripted
// stand-in model):
//  * JSON actions: a model that cannot call tools answers with one flat JSON object {action, ref, text, reason}, which
//    Ollama holds it to (`format`). The object is turned into the same tool call a larger model would make, so every
//    rule of the loop (the user's yes, the hand-overs, the protected fields, the site rules) is the same code.
//  * the loop guard: each step has a fingerprint (action, element, address, the page as it is); the second identical
//    step is not done again and the model is told, the third ends the task.
//  * what a step did: url_changed, page_changed, blocked. A blocked page is final.
//  * sampling: Ollama ignores the repeat, presence and frequency penalties, so nothing relies on them. A small model
//    at temperature 0 repeats the same wrong step for ever: it gets about 0.3, a little more after each repeat that was
//    noticed, with explicit num_ctx and num_predict, and without thinking (which can use up the output before the step).
const crypto = require('crypto');

// action of the JSON reply -> the tool of webtask-core.js and its arguments
const ACTIONS = {
  open: { tool: 'open_url', says: 'open a web address; text: the full address starting with https://', args: (a) => ({ url: a.text }) },
  search: { tool: 'search_web', says: 'search the web; text: the search words', args: (a) => ({ query: a.text }) },
  click: { tool: 'click', says: 'click an element; ref: its number [n]', args: (a) => ({ element: a.ref }) },
  type: { tool: 'type_text', says: 'type into a text field; ref: its number [n], text: what to type', args: (a) => ({ element: a.ref, text: a.text }) },
  type_enter: { tool: 'type_text', says: 'type into a field and press Enter (for a search field); ref: its number [n], text: what to type', args: (a) => ({ element: a.ref, text: a.text, press_enter: true }) },
  select: { tool: 'select_option', says: 'choose in a drop-down list; ref: its number [n], text: the option', args: (a) => ({ element: a.ref, option: a.text }) },
  scroll: { tool: 'scroll', says: 'scroll the page; text: "down" or "up"', args: (a) => ({ direction: /up/i.test(a.text) ? 'up' : 'down' }) },
  back: { tool: 'go_back', says: 'go back to the previous page', args: () => ({}) },
  read: { tool: 'read_page', says: 'read the whole text of the page', args: () => ({}) },
  paste: { tool: 'paste_workflow', says: 'put a ready workflow on the canvas of the tool; text: the name of the template', args: (a) => ({ template: a.text }) },
  ask: { tool: 'ask_user', says: 'ask the user, or ask the user to do a step in the window (sign in, a password, a payment, a CAPTCHA); text: the question in the user\'s language', args: (a) => ({ question: a.text }) },
  finish: { tool: 'finish', says: 'end the task; text: the answer for the user, in the user\'s language', args: (a) => ({ answer: a.text }) },
};

// the actions a task has: those whose tool it has (no browser while fully offline, paste only in a known local tool)
function actionsFor(tools) {
  const names = new Set((tools || []).map((x) => x && x.function && x.function.name));
  return Object.keys(ACTIONS).filter((a) => names.has(ACTIONS[a].tool));
}

// The flat schema Ollama holds the reply to (`format`): no nesting, every field always there. ref is 0 and text is ""
// where an action does not need them.
function actionSchema(actions) {
  return {
    type: 'object',
    properties: {
      action: { type: 'string', enum: [...actions] },
      ref: { type: 'integer' },
      text: { type: 'string' },
      reason: { type: 'string' },
    },
    required: ['action', 'ref', 'text', 'reason'],
  };
}

// The same schema in words, for the system prompt: a model follows a format better when it also reads it.
function actionPrompt(actions) {
  return [
    'You cannot call tools. Instead, reply with exactly ONE JSON object and nothing else, in this form:',
    `{"action": one of ${actions.map((a) => `"${a}"`).join(', ')}, "ref": integer, "text": string, "reason": string}`,
    'The actions:',
    ...actions.map((a) => `- ${a}: ${ACTIONS[a].says}`),
    '"ref" is the number [n] of an element of the current page, or 0 when the action needs none. "text" is "" when the action needs none. "reason": one short sentence on why this step.',
    'Never put data about the user into "text" that the task or an answer of the user did not give.',
    'Example: {"action": "click", "ref": 4, "text": "", "reason": "The link leads to the opening hours."}',
  ].join('\n');
}

// The rules and notes of the loop name the tools; for a model that answers with JSON they name its actions.
const TOOL_WORDS = [['open_url', 'open'], ['search_web', 'search'], ['type_text', 'type'], ['select_option', 'select'], ['go_back', 'back'], ['read_page', 'read'], ['paste_workflow', 'paste'], ['ask_user', 'ask']];
function inActions(text) {
  let s = String(text || '')
    .replace(/Call exactly one tool per turn\./g, 'Choose exactly one action per turn.')
    .replace(/\bcall (ask_user|finish)\b/g, 'use the action "$1"')
    .replace(/\bCall (ask_user|finish)\b/g, 'Use the action "$1"')
    .replace(/\bwith press_enter\b/g, 'with type_enter')
    .replace(/\bwithout press_enter\b/g, 'with the action "type"');
  for (const [tool, action] of TOOL_WORDS) s = s.split(tool).join(action);
  return s;
}

// the first {...} of a text that is balanced, outside of strings
function firstObject(text) {
  const s = String(text || '');
  const from = s.indexOf('{');
  if (from < 0) return '';
  let depth = 0;
  let inString = false;
  for (let k = from; k < s.length; k++) {
    const c = s[k];
    if (inString) {
      if (c === '\\') k++;
      else if (c === '"') inString = false;
    } else if (c === '"') inString = true;
    else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return s.slice(from, k + 1);
  }
  return '';
}

// The model's JSON reply -> { name, args, reason } as a tool call of the loop, or null (not JSON, or no such action
// in this task). Text that is no JSON object is never taken for an answer: the model is asked again.
function parseAction(reply, actions) {
  const content = String((reply && reply.content) || '').replace(/<think>[\s\S]*?<\/think>/g, '').trim();
  let obj = null;
  try { obj = JSON.parse(content); } catch (e) {
    try { obj = JSON.parse(firstObject(content)); } catch (e2) { obj = null; }
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return null;
  const action = String(obj.action || '').trim().toLowerCase();
  if (!actions.includes(action) || !ACTIONS[action]) return null;
  const ref = Number.isInteger(obj.ref) ? obj.ref : parseInt(obj.ref, 10) || 0;
  const flat = { ref, text: typeof obj.text === 'string' ? obj.text : obj.text == null ? '' : String(obj.text) };
  return { name: ACTIONS[action].tool, args: ACTIONS[action].args(flat), reason: String(obj.reason || '').slice(0, 300), action };
}

// ── The loop guard ──
// The page as it is for a step: its address, title, place, text and what its elements show.
function pageHash(snap) {
  if (!snap) return '';
  const elements = (snap.elements || []).map((e) => `${e.i}|${e.role || ''}|${e.label || ''}|${e.value || ''}|${e.checked ? 1 : 0}|${e.filled ? 1 : 0}`).join('\n');
  return crypto.createHash('sha1').update([snap.url, snap.title, snap.scroll || 0, snap.text || '', elements].join('\n\u0000')).digest('hex').slice(0, 16);
}

// action + ref (and what else the step says) + address + page hash
function fingerprint(call, snap) {
  return `${call.name} ${JSON.stringify(call.args || {})} @${snap ? snap.url : ''} #${pageHash(snap)}`;
}

// see(fp) -> how often this very step was chosen on this very page (1: the first time)
function createLoopGuard() {
  const seen = new Map();
  return {
    see(fp) { const n = (seen.get(fp) || 0) + 1; seen.set(fp, n); return n; },
    // a step that was not done because the user took over does not count
    unsee(fp) { if (seen.get(fp) > 0) seen.set(fp, seen.get(fp) - 1); },
    // the user worked in the window: every step may be right again
    reset() { seen.clear(); },
  };
}

const SAME_STEP = 'this did not change the page; choose a different action';
const BLOCKED_IS_FINAL = 'blocked by policy, do not retry; ask the user or finish';

// What the last step did, as one line for the model: url_changed, page_changed, and blocked with its reason.
function resultLine({ action = '', urlChanged = false, pageChanged = false, blocked = '', repeated = false } = {}) {
  if (blocked) return `Result of your last step${action ? ` (${action})` : ''}: blocked: ${blocked}. This is ${BLOCKED_IS_FINAL}.`;
  if (repeated) return `Result of your last step${action ? ` (${action})` : ''}: not done again: ${SAME_STEP}.`;
  return `Result of your last step${action ? ` (${action})` : ''}: url_changed: ${urlChanged ? 'yes' : 'no'}, page_changed: ${pageChanged ? 'yes' : 'no'}.${urlChanged || pageChanged ? '' : ` It had no effect: ${SAME_STEP}.`}`;
}

// ── Sampling ──
// small: about 9B and less (webtask-model.js). heat: how many repeats the loop guard noticed in this task so far.
// terminal: a task in a project folder writes files, which takes more output than a step on a page.
function sampling({ small = false, heat = 0, terminal = false } = {}) {
  if (!small) return { think: false, options: { num_ctx: 16384, temperature: 0.1, num_predict: terminal ? 4096 : 2048 } };
  const temperature = Math.min(0.7, Math.round((0.3 + 0.15 * Math.max(0, heat)) * 100) / 100);
  return { think: false, options: { num_ctx: 16384, temperature, top_p: 0.9, num_predict: terminal ? 4096 : 1024 } };
}

module.exports = { inActions, ACTIONS, actionsFor, actionSchema, actionPrompt, parseAction, firstObject, pageHash, fingerprint, createLoopGuard, resultLine, sampling, SAME_STEP, BLOCKED_IS_FINAL };
