// The results of tools in a chat: which messages they are, how many came since the user's last own question
import { translationsOf } from '../i18n';
import { toolResultOf } from './toolResult';
import { BROKEN_MARK } from './toolCallJson';

// "Result of the tool {tool}:" in every UI language: a tool result written while the interface had another language
// is still shown as a tool result (§53)
export const TOOL_RESULT_HEADINGS = translationsOf('Result of the tool {tool}:');

// message i as a tool result, or null; the same object as long as the message and the one before it are the same
const toolResults = new WeakMap();
export function toolResultAt(messages, i) {
  const before = messages[i - 1];
  const known = toolResults.get(messages[i]);
  if (known && known.before === before) return known.result;
  const result = toolResultOf(messages[i], before, TOOL_RESULT_HEADINGS);
  toolResults.set(messages[i], { before, result });
  return result;
}

// results of tools since the user's last own question
export function toolRunsOf(messages) {
  let n = 0;
  for (let k = messages.length - 1; k >= 0; k--) {
    if (messages[k].role !== 'user') continue;
    if (!toolResultAt(messages, k)) break;
    n++;
  }
  return n;
}

// malformed calls answered since the user's last own question (the card stops the retries at MALFORMED_CAP)
export function malformedOf(messages) {
  let n = 0;
  for (let k = messages.length - 1; k >= 0; k--) {
    if (messages[k].role !== 'user') continue;
    if (!toolResultAt(messages, k)) break;
    if (String(messages[k].content || '').includes(BROKEN_MARK)) n++;
  }
  return n;
}

// the user's latest own question (not a tool result): an n8n create fills what the call left out from it
export function lastAskedOf(messages) {
  for (let k = messages.length - 1; k >= 0; k--) {
    if (messages[k].role !== 'user' || toolResultAt(messages, k)) continue;
    return String(messages[k].content || '').slice(0, 2000);
  }
  return '';
}
