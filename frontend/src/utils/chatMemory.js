// The AI's memory of a long chat, as the chat window shows it (backend: services/chat_compaction.py,
// api/chat_context.py): where the running summary ends, how full the conversation memory was at the last answer,
// and the summary itself with its section headings in the language of the interface.

// the section headings the model writes (in English, chat_compaction.SECTIONS); `shown` is the same list in the
// language of the interface (ChatMemory.jsx, headings())
export const MODEL_HEADINGS = ['STANDING INSTRUCTIONS', 'FACTS THE USER GAVE', 'GOALS', 'DECISIONS AND AGREEMENTS',
  'DOCUMENTS AND FILES', 'OPEN QUESTIONS'];
const sections = (shown) => MODEL_HEADINGS.map((model, i) => [model, (shown && shown[i]) || model]);

const bare = (line) => line.trim().replace(/^[#*\s]+|[*\s]+$/g, '').replace(/:$/, '').trim();

// the summary with headings in the language of the interface
export function toLocalHeadings(text, shown) {
  return String(text || '').split('\n').map((line) => {
    const hit = sections(shown).find(([model]) => bare(line).toUpperCase() === model);
    return hit ? `${hit[1]}:` : line;
  }).join('\n');
}

// back to the headings the model reads, after the user corrected the text
export function toModelHeadings(text, shown) {
  return String(text || '').split('\n').map((line) => {
    const b = bare(line).toLocaleLowerCase();
    const hit = sections(shown).find(([model, label]) => b && (b === label.toLocaleLowerCase() || b === model.toLowerCase()));
    return hit ? `${hit[0]}:` : line;
  }).join('\n');
}

// the divider stands after the last message the summary covers (null: no divider)
export function dividerAfter(messages, ctx) {
  const upto = ctx && ctx.upto_message_id;
  if (!upto || !Array.isArray(messages)) return null;
  const i = messages.findIndex((m) => m && m.id === upto);
  return i >= 0 && i < messages.length - 1 ? i : null;
}

// how full the memory is: 'ok' below 70 %, 'high' up to 90 %, 'full' above; null when not known yet
export function meterLevel(ctx) {
  const p = ctx && Number(ctx.percent);
  if (!ctx || ctx.percent == null || !Number.isFinite(p)) return null;
  return p >= 90 ? 'full' : p >= 70 ? 'high' : 'ok';
}

// "summarise up to here" fits an answer with an id that is not the newest message, outside a running answer
export function canSummariseAt(messages, i, generating) {
  const m = messages && messages[i];
  return Boolean(!generating && m && m.id && m.role === 'assistant' && i < messages.length - 1);
}

// the settings of the model the chat uses (the same as a question sends)
export function modelSettings(storage) {
  const get = (k) => { try { return storage.getItem(k) || undefined; } catch { return undefined; } };
  return { model: get('default_model'), provider: get('llm_provider') || 'ollama', base_url: get('llm_base_url'), api_key: get('llm_api_key') };
}
