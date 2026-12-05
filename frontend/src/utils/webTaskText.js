import { t } from '../i18n';
import { list } from './locale';

// The desktop app reports why a web task or a step did not work in English (webtask-core.js, webtask.js): the known
// texts are shown in the user's language; others (for example from Ollama) stay as they are.
// a task wanted an address of this PC that is not allowed for it (webtask-core.js): the card offers the settings page
const LOCAL_BLOCKED = /^The address (\S+) of this PC is blocked and was not opened\.$/;
export const isLocalBlocked = (text) => LOCAL_BLOCKED.test(String(text || ''));

const KNOWN = [
  [LOCAL_BLOCKED, (m) => t('The address {address} is blocked: StarkLLM\'s browser does not open addresses of this PC, and an answer in the chat cannot allow it. You can allow a tool on this PC under Settings › {page} › “{section}”. Then start the task again and name the address.', { address: m[1], page: t('Privacy & network'), section: t('Local tools on this PC') })],
  [/^The task took longer than (\d+) minutes and was ended\.$/, (m) => t('The task took longer than {minutes} minutes and was ended.', { minutes: m[1] })],
  [/^The AI model did not choose a step three times in a row\.$/, () => t('The AI model did not choose a step three times in a row.')],
  [/^The AI model repeated the same step without getting further\./, () => t('The AI model repeated the same step without getting further. Try a larger model or describe the task differently.')],
  [/^The site asked to check that a person is there \(CAPTCHA\)/, () => t('The site asked to check that a person is there (CAPTCHA). StarkLLM does not answer such checks; you did not either.')],
  [/^The AI model kept trying "(.*)", which the user did not allow, and was stopped\.$/, (m) => t('The AI model kept trying “{label}”, which you did not allow, and was stopped.', { label: m[1] })],
  [/^The AI model kept trying steps the user did not allow, and was stopped\.$/, () => t('The AI model kept trying steps you did not allow, and was stopped.')],
  [/^The AI model asked more than five times and was stopped\.$/, () => t('The AI model asked more than five times and was stopped.')],
  [/^The task was not finished in (\d+) steps\.$/, (m) => t('The task was not finished in {steps} steps.', { steps: m[1] })],
  [/^(\S+) was not opened because you did not allow it\.$/, (m) => t('{site} was not opened because you did not allow it.', { site: m[1] })],
  [/^The AI model does not run on this PC\.$/, () => t('This AI model does not run on this PC, so it is not used for this task. Choose a local model in the model list.')],
  [/^the page did not answer$/, () => t('the page did not answer')],
  [/^the click did not reach the page and nothing was pressed; the browser window may be covered or minimised$/,
    () => t('the click did not reach the page and nothing was pressed; the browser window may be covered or minimised')],
  [/^A click did not reach the page twice, so nothing was pressed and the task was ended\. The StarkLLM browser window may be covered or minimised: show it and start the task again\.$/,
    () => t('A click did not reach the page twice, so nothing was pressed and the task was ended. The StarkLLM browser window may be covered or minimised: show it and start the task again.')],
  [/^the element is no longer on the page$/, () => t('the element is no longer on the page')],
  [/^the field is no longer on the page$/, () => t('the field is no longer on the page')],
  [/^the program could not start: (.*)$/, (m) => t('The program could not start: {detail}', { detail: m[1] })],
  [/^StarkLLM is fully offline: tool servers are off\.$/, () => t('StarkLLM is fully offline: tool servers are off.')],
];

export function webTaskErrorText(text) {
  const s = String(text || '');
  for (const [re, fn] of KNOWN) {
    const m = s.match(re);
    if (m) return fn(m);
  }
  return s;
}

// What the desktop app itself found when it compared the last answer of a web task with the page (webtask-basket.js):
// lines under the answer, in the user's language. The texts of the page in them cannot become links or formatting.
const plain = (s) => String(s || '').replace(/[\[\]()<>*_`|\\]/g, '').replace(/\s+/g, ' ').trim().slice(0, 80);
const quoted = (items) => list(items.map((x) => `\u201c${plain(x)}\u201d`));
const some = (x) => (Array.isArray(x) ? x.filter((v) => typeof v === 'string' && plain(v)) : []);

export function webTaskFactLines(facts) {
  if (!facts || typeof facts !== 'object') return [];
  const out = [];
  if (some(facts.period).length) out.push(t('Check this: the page shows {shown} as the billing period, and the answer names another one.', { shown: quoted(some(facts.period)) }));
  if (some(facts.extras).length) out.push(t('Ticked by the page itself and still ticked: {items}.', { items: quoted(some(facts.extras)) }));
  if (some(facts.notIn).length) out.push(t('Not in the basket, because it is not ticked on the page: {items}.', { items: quoted(some(facts.notIn)) }));
  if (some(facts.sent).length) out.push(t('Sent in this task with your yes: {items}.', { items: quoted(some(facts.sent)) }));
  else if (facts.sent === 'unknown') out.push(t('You worked in the browser window yourself during this task: StarkLLM does not know whether something was sent there.'));
  return out;
}

// Before a task starts the desktop app asks Ollama about the chosen model (desktop/webtask-model.js).
// A model without tools does not start: the user is told which kind of model fits, and which fitting ones are already
// on this PC. StarkLLM downloads none by itself.
export function modelNoToolsText(model, installed = []) {
  const text = t('The AI model {model} cannot use tools, so it cannot do this task. Please choose a local model that can use tools, with 14B or more, for example qwen3:14b. StarkLLM does not download a model by itself.', { model: String(model || '') });
  const have = (Array.isArray(installed) ? installed : []).map(String).filter(Boolean).slice(0, 3);
  return have.length ? `${text} ${t('Already on this PC and suitable: {models}.', { models: list(have) })}` : text;
}

// A model with tools under about 14B: the user is told once that it may go in circles, and decides
export function smallModelQuestion(model, size) {
  return t('The AI model {model} is small ({size}). Tasks work reliably with 14B or more, for example qwen3:14b; a smaller model may repeat the same steps without finishing. Continue with this model?', { model: String(model || ''), size: String(size || '') });
}
