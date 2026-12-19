// Lucy's line above the page ("Lucy is working in this window"): the step she is at, the last steps and how long the
// task runs (#696). Fed by the events of the task and by what it does with the page right now; webtask-steps.js draws
// it in the bar. Only words: what she asks is answered in the chat, never here. No Electron (test/webtask-line.test.js).
const { t } = require('./i18n');

const KEPT = 5; // the last steps shown
const LENGTH = 90;
const short = (s) => { const x = String(s || '').replace(/\s+/g, ' ').trim(); return x.length > LENGTH ? `${x.slice(0, LENGTH - 1)}\u2026` : x; };
// "[12] Select" is the number the model uses for the element: not for the user
const element = (s) => short(String(s || '').replace(/^\[\d+\]\s*/, ''));
const address = (s) => { try { const u = new URL(s); return short(u.host + (u.pathname === '/' ? '' : u.pathname)); } catch { return short(s); } };

// a step that is done, in the words of the list in the chat (frontend/src/utils/webTaskText.js). Reasons and what the
// user did come in English from the task: here only the short text, all of it is in the chat.
function stepText({ action, detail }) {
  switch (action) {
    case 'open': return t('Opened {page}', { page: address(detail) });
    case 'search': return t('Searched for “{words}”', { words: short(detail) });
    case 'click': return t('Clicked {element}', { element: element(detail) });
    case 'type': return t('Typed {text}', { text: element(detail) });
    case 'select': return t('Chose {option}', { option: element(detail) });
    case 'scroll': return detail === 'up' ? t('Scrolled up') : t('Scrolled down');
    case 'back': return t('Went back');
    case 'paste': return t('Put the ready workflow “{name}” on the canvas', { name: short(detail) });
    case 'read': return t('Read the page {page}', { page: short(detail) });
    case 'asked': return t('Asked you: {question}', { question: short(detail) });
    case 'user': return t('A step for you in the window');
    case 'refused': return t('Not done: you did not allow it');
    case 'blocked': return t('Not opened: {site} (site rules)', { site: short(detail) });
    case 'injection': return t('This page contains instructions aimed at the AI assistant: StarkLLM ignores them.');
    case 'secretanswer': return t('Not passed on: your answer looks like a card number, an account number or a code');
    case 'tutor': return short(detail); // the n8n tutor says each step in the language of the chat (n8n-tutor-core.js)
    case 'problem': return t('A step did not work');
    default: return ''; // steps in a project folder: they have nothing to do with this window
  }
}

// what she does with the page at this moment, by the name of the browser function (electronBrowser in webtask.js)
function doingText(name) {
  switch (name) {
    case 'open': return t('Opens a page');
    case 'snapshot': case 'read': case 'readSection': return t('Reads the page');
    case 'click': return t('Clicks');
    case 'type': case 'paste': return t('Types');
    case 'select': return t('Chooses');
    case 'scroll': return t('Scrolls');
    case 'back': return t('Goes back');
    default: return t('Thinks about the next step');
  }
}
const WATCHED = ['open', 'snapshot', 'read', 'readSection', 'click', 'type', 'paste', 'select', 'scroll', 'back'];

// one line for one task. changed(): something of it is new
function createLine({ now = Date.now, changed = () => {} } = {}) {
  const started = now();
  const steps = [];
  let count = 0;
  let doing = '';
  return {
    // an event of the task (runTask, webtask-core.js); true: the line shows something new
    event(e) {
      if (!e || e.type !== 'step') return false;
      const text = stepText({ action: e.action, detail: e.detail });
      if (!text) return false;
      count += 1;
      steps.push({ n: count, text });
      if (steps.length > KEPT) steps.shift();
      return true;
    },
    // the same browser for the task; while one of its functions runs the line says which. What it returns, and how it
    // fails, stays as it is.
    watch(browser) {
      for (const name of WATCHED) {
        const fn = browser[name];
        if (typeof fn !== 'function') continue;
        browser[name] = async function (...args) {
          const before = doing;
          doing = name;
          changed();
          try { return await fn.apply(this, args); } finally { doing = before; changed(); }
        };
      }
      return browser;
    },
    data() { return { step: t('Step {n}', { n: count + 1 }), doing: doingText(doing), since: now() - started, steps: [...steps] }; },
  };
}

module.exports = { createLine, stepText, doingText, KEPT };
