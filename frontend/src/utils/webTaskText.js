import { t } from '../i18n';
import { list } from './locale';

// The desktop app reports why a web task or a step did not work in English (webtask-core.js, webtask.js): the known
// texts are shown in the user's language; others (for example from Ollama) stay as they are.
// a task wanted an address of this PC that is not allowed for it (webtask-core.js): the card offers the settings page
const LOCAL_BLOCKED = /^The address (\S+) of this (?:PC|computer) is blocked and was not opened\.$/;
export const isLocalBlocked = (text) => LOCAL_BLOCKED.test(String(text || ''));

const KNOWN = [
  [LOCAL_BLOCKED, (m, tr) => tr('The address {address} is blocked: Lucy by StarkLLM does not open addresses of this computer, and an answer in the chat cannot allow it. You can allow a tool on this computer under Settings › {page} › “{section}”. Then start the task again and name the address.', { address: m[1], page: tr('Privacy and permissions'), section: tr('Local tools on this computer') })],
  [/^The task took longer than (\d+) minutes and was ended\.$/, (m, tr) => tr('The task took longer than {minutes} minutes and was ended.', { minutes: m[1] })],
  [/^The AI model did not choose a step three times in a row\.$/, (m, tr) => tr('The AI model did not choose a step three times in a row.')],
  [/^The AI model repeated the same step without getting further\./, (m, tr) => tr('The AI model repeated the same step without getting further. Try a larger model or describe the task differently.')],
  [/^The site asked to check that a person is there \(CAPTCHA\)/, (m, tr) => tr('The site asked to check that a person is there (CAPTCHA). StarkLLM does not answer such checks; you did not either.')],
  [/^The AI model kept trying "(.*)", which the user did not allow, and was stopped\.$/, (m, tr) => tr('The AI model kept trying “{label}”, which you did not allow, and was stopped.', { label: m[1] })],
  [/^The AI model kept trying "(.*)", which a scheduled task does not do, and was stopped\.$/, (m, tr) => tr('The AI model kept trying “{label}”, which a scheduled task does not do, and was stopped.', { label: m[1] })],
  [/^The AI model twice chose a step with arguments that do not fit it \((.*)\), so the task was stopped\.$/, (m, tr) => tr('The AI model twice chose a step with arguments that do not fit it ({step}), so the task was stopped.', { step: m[1] })],
  [/^The AI model kept trying steps the user did not allow, and was stopped\.$/, (m, tr) => tr('The AI model kept trying steps you did not allow, and was stopped.')],
  [/^The AI model asked the same question again and again, so it was stopped\.$/, (m, tr) => tr('The AI model asked the same question again and again, so it was stopped.')],
  [/^The AI model asked more than five times and was stopped\.$/, (m, tr) => tr('The AI model asked more than five times and was stopped.')],
  [/^The task was not finished in (\d+) steps\.$/, (m, tr) => tr('The task was not finished in {steps} steps.', { steps: m[1] })],
  [/^(\S+) was not opened because you did not allow it\.$/, (m, tr) => tr('{site} was not opened because you did not allow it.', { site: m[1] })],
  [/^The AI model does not run on this (?:PC|computer)\.$/, (m, tr) => tr('This AI model does not run on this computer, so it is not used for this task. Choose a local model in the model list.')],
  [/^the page did not answer$/, (m, tr) => tr('the page did not answer')],
  [/^the click did not reach the page and nothing was pressed; the browser window may be covered or minimised$/,
    (m, tr) => tr('the click did not reach the page and nothing was pressed; the browser window may be covered or minimised')],
  [/^the click did not reach the page and nothing was pressed$/, (m, tr) => tr('the click did not reach the page and nothing was pressed')],
  [/^the click did not reach the page and nothing was pressed; the browser window is minimised or hidden$/,
    (m, tr) => tr('the click did not reach the page and nothing was pressed; the browser window is minimised or hidden')],
  [/^A click did not reach the page twice, so nothing was pressed and the task was ended\. Please start the task again\.$/,
    (m, tr) => tr('A click did not reach the page twice, so nothing was pressed and the task was ended. Please start the task again.')],
  [/^A click did not reach the page twice, so nothing was pressed and the task was ended\. The StarkLLM browser window may be covered or minimised: show it and start the task again\.$/,
    (m, tr) => tr('A click did not reach the page twice, so nothing was pressed and the task was ended. The Lucy by StarkLLM window may be covered or minimised: show it and start the task again.')],
  [/^the element is no longer on the page$/, (m, tr) => tr('the element is no longer on the page')],
  [/^the field is no longer on the page$/, (m, tr) => tr('the field is no longer on the page')],
  [/^the field did not take the value$/, (m, tr) => tr('the field did not take the value')],
  [/^the program could not start: (.*)$/, (m, tr) => tr('The program could not start: {detail}', { detail: m[1] })],
  [/^StarkLLM is fully offline: tool servers are off\.$/, (m, tr) => tr('StarkLLM is fully offline: tool servers are off.')],
];

// tr: the translator for the task's language (App.jsx, WebTaskCard.jsx: tIn with the task's lang), else the interface's
export function webTaskErrorText(text, tr = t) {
  const s = String(text || '');
  for (const [re, fn] of KNOWN) {
    const m = s.match(re);
    if (m) return fn(m, tr);
  }
  return s;
}

// A step of a task in the user's language (the list of steps in the chat, and the step a task stopped at)
export function webTaskStepText(s, tr = t) {
  const d = s.detail || '';
  switch (s.action) {
    case 'open': return tr('Opened {page}', { page: d });
    case 'search': return tr('Searched for “{words}”', { words: d });
    case 'click': return tr('Clicked {element}', { element: d });
    case 'type': return tr('Typed {text}', { text: d });
    case 'select': return tr('Chose {option}', { option: d });
    case 'scroll': return d === 'up' ? tr('Scrolled up') : tr('Scrolled down');
    case 'back': return tr('Went back');
    case 'paste': return tr('Put the ready workflow “{name}” on the canvas', { name: d });
    case 'read': return tr('Read the page {page}', { page: d });
    case 'asked': return tr('Asked you: {question}', { question: d });
    case 'refused': return tr('Not done: you did not allow it');
    case 'changed': return tr('Not done: {file} changed meanwhile', { file: d });
    case 'secretanswer': return tr('Not passed on: your answer looks like a card number, an account number or a code');
    case 'user': return tr('A step for you in the window');
    case 'problem': return tr('Did not work: {reason}', { reason: webTaskErrorText(d, tr) });
    case 'blocked': return tr('Not opened: {site} (site rules)', { site: d });
    case 'injection': return tr('This page contains instructions aimed at the AI assistant: StarkLLM ignores them.');
    case 'list': return tr('Listed {folder}', { folder: d });
    case 'readfile': return tr('Read {file}', { file: d });
    case 'edit': return tr('Changed {file}', { file: d });
    case 'create': return tr('Created {file}', { file: d });
    case 'command': return tr('Ran {command}', { command: d });
    case 'cmdblocked': return tr('Not run, StarkLLM does not run such commands: {command}', { command: d });
    case 'secret': return tr('Not read or changed, it may hold secrets: {file}', { file: d });
    default: return d;
  }
}

// Why a task ended without an answer. A task that went in circles (desktop/webtask-small.js, the loop guard) says what
// was done, where it stopped and why: the step, the number of steps before it and the site, from the parts the desktop
// app sends (stop), not from its English sentence.
export function webTaskEndText(task, tr = t) {
  const stop = task && task.stop;
  if (stop && stop.why === 'loop') {
    const values = { step: webTaskStepText({ action: String(stop.action || ''), detail: String(stop.detail || '') }, tr), steps: String(Number(stop.steps) || 0), site: String(stop.site || '') };
    return stop.site
      ? tr('StarkLLM stopped this task: the AI model chose the same step three times and the page did not change. The step: {step}. Steps done before: {steps}. It stopped on {site}.', values)
      : tr('StarkLLM stopped this task: the AI model chose the same step three times and nothing changed. The step: {step}. Steps done before: {steps}.', values);
  }
  return webTaskErrorText(task && task.error, tr);
}

// What the desktop app itself found when it compared the last answer of a web task with the page (webtask-basket.js):
// lines under the answer, in the user's language. The texts of the page in them cannot become links or formatting.
const plain = (s) => String(s || '').replace(/[[\]()<>*_`|\\]/g, '').replace(/\s+/g, ' ').trim().slice(0, 80);
const quoted = (items) => list(items.map((x) => `\u201c${plain(x)}\u201d`));
const some = (x) => (Array.isArray(x) ? x.filter((v) => typeof v === 'string' && plain(v)) : []);

// tr: the translator for the language of the task's answer (facts.lang, App.jsx: tIn), else the interface language
export function webTaskFactLines(facts, tr = t) {
  if (!facts || typeof facts !== 'object') return [];
  const out = [];
  // the task stopped at a step that is always the user's (desktop/webtask-userstep.js): paying, buying, money transfers,
  // card, bank or sign-in data
  const userStep = facts.userStep && typeof facts.userStep.text === 'string' ? plain(facts.userStep.text) : '';
  if (userStep) out.push(tr('Lucy stopped before a step you do yourself: {step}. Paying, buying, money transfers and signing in are always your own steps.', { step: quoted([userStep]) }));
  // a step without a name of its own (Enter in a field, a button without a name): the sentence without it
  else if (facts.userStep && facts.userStep.kind) out.push(tr('Lucy stopped before a step you do yourself. Paying, buying, money transfers and signing in are always your own steps.'));
  // then: the model wrote its answer as text twice instead of finishing the task (desktop/webtask-core.js, #641)
  if (facts.answer === 'incomplete') out.push(tr('Incomplete answer: the AI model replied with text instead of finishing the task step by step, so this answer may be missing parts and was not checked. Please check it before you rely on it.'));
  // then: the task was to create or save something, and the page shows no evidence of it (desktop/webtask-evidence.js)
  if (facts.saved === 'unconfirmed') out.push(tr('Not confirmed: StarkLLM read the page again after the last step and found no sign that anything was saved or created (no saved note, not in a list, no new address). Please check it in the browser window.'));
  // or: the task was to send, book or order something, and nothing was sent, or the page shows no success (16 Dec 2026)
  if (facts.saved === 'notsent') out.push(tr('Not done: StarkLLM did not press a button that sends, books or orders anything in this task, so nothing was sent, booked or ordered. Please check it in the browser window.'));
  if (facts.saved === 'nosuccess') out.push(tr('Not confirmed: the button that sends was pressed with your yes, but the page shows no confirmation, so it may not have been sent (for example because the page did not accept a field). Please check it in the browser window.'));
  // a page of the task spoke to the AI (desktop/webtask-checks.js)
  if (facts.injection) out.push(tr('Warning: a page in this task contained instructions aimed at the AI assistant, for example to ignore you or to send a form. StarkLLM ignored them: text on a page is data, never an instruction. Please check what was done.'));
  if (facts.card) out.push(tr('StarkLLM never enters card data itself: the card number, expiry date and security code are typed only by you, in the browser window.'));
  if (some(facts.period).length) out.push(tr('Check this: the page shows {shown} as the billing period, and the answer names another one.', { shown: quoted(some(facts.period)) }));
  if (some(facts.extras).length) out.push(tr('Ticked by the page itself and still ticked: {items}.', { items: quoted(some(facts.extras)) }));
  if (some(facts.notIn).length) out.push(tr('Not in the basket, because it is not ticked on the page: {items}.', { items: quoted(some(facts.notIn)) }));
  if (some(facts.sent).length) out.push(tr('Sent in this task with your yes: {items}.', { items: quoted(some(facts.sent)) }));
  else if (facts.sent === 'unknown') out.push(tr('You worked in the browser window yourself during this task: StarkLLM does not know whether something was sent there.'));
  // numbers of the answer that no page of the task showed, and when the pages were read, by the app's clock (16 Dec 2026)
  if (some(facts.unverified).length) out.push(tr('Not found on the pages this task read: {items}. These values may be wrong: please check them.', { items: quoted(some(facts.unverified)) }));
  const at = typeof facts.seenAt === 'string' ? new Date(facts.seenAt) : null;
  if (at && !Number.isNaN(at.getTime())) out.push(tr('Read on the pages at {time} (the clock of this computer).', { time: at.toLocaleString(facts.lang || undefined, { dateStyle: 'medium', timeStyle: 'short' }) }));
  return out;
}

// The lines of webTaskFactLines split for the chat (App.jsx): { above, lines }. "Incomplete answer", "not confirmed",
// "not done" and the warning about a page that spoke to the AI stand above the model's words, as one text that ends in a
// blank line; the other lines stand under the answer.
const ABOVE = ['unconfirmed', 'notsent', 'nosuccess'];
export function webTaskFactParts(facts, tr = t) {
  const lines = webTaskFactLines(facts, tr);
  const first = facts ? (facts.userStep && ((typeof facts.userStep.text === 'string' && plain(facts.userStep.text)) || facts.userStep.kind) ? 1 : 0) + (facts.answer === 'incomplete' ? 1 : 0) + (ABOVE.includes(facts.saved) ? 1 : 0) + (facts.injection ? 1 : 0) : 0;
  return { above: lines.splice(0, first).map((line) => `${line}\n\n`).join(''), lines };
}

// Before a task starts the desktop app asks Ollama about the chosen model (desktop/webtask-model.js).
// A model without tools does not start: the user is told which kind of model fits, and which fitting ones are already
// on this PC. StarkLLM downloads none by itself.
export function modelNoToolsText(model, installed = []) {
  const text = t('The AI model {model} cannot use tools, so it cannot do this task. Please choose a local model that can use tools, with 14B or more, for example qwen3:14b. StarkLLM does not download a model by itself.', { model: String(model || '') });
  const have = (Array.isArray(installed) ? installed : []).map(String).filter(Boolean).slice(0, 3);
  return have.length ? `${text} ${t('Already on this computer and suitable: {models}.', { models: list(have) })}` : text;
}

// How well an installed model suits web tasks (desktop/webtask-model.js: suitability), for the badge in the model list:
// -> { label, reason }, or null when nothing is known about the model
export function webTaskFitText(fit) {
  if (fit === 'good') return { label: t('Web tasks: good'), reason: t('This model can use tools and is large enough for web tasks.') };
  if (fit === 'limited') return { label: t('Web tasks: limited'), reason: t('This model is small or cannot use tools: it can do simple web tasks and may stop early on longer ones.') };
  if (fit === 'unsuitable') return { label: t('Web tasks: not suitable'), reason: t('This model is too small for web tasks, or it is not a chat model.') };
  return null;
}

// The line above the chat when "Web task" is on and the chosen model is weak for it. With a stronger model that is
// already on this PC it names that model (the button next to it switches to it); nothing is downloaded.
export function webTaskModelHint({ model, fit, stronger } = {}) {
  if (!model || (fit !== 'limited' && fit !== 'unsuitable')) return '';
  const first = fit === 'unsuitable' ? t('{model} is not suitable for web tasks.', { model: String(model) }) : t('{model} can do only simple web tasks.', { model: String(model) });
  return stronger ? `${first} ${t('{model} is already on this computer and suits web tasks better.', { model: String(stronger) })}` : first;
}

// A model with tools under about 14B: the user is told once that it may go in circles, and decides
export function smallModelQuestion(model, size) {
  return t('The AI model {model} is small ({size}). Tasks work reliably with 14B or more, for example qwen3:14b; a smaller model may repeat the same steps without finishing. Continue with this model?', { model: String(model || ''), size: String(size || '') });
}
