// Models that think before every answer, also when the app asks them not to ("think": false), such as "qwen3:4b" of
// Ollama's library: they get a thought that is already ended, so a web task has its next step at once. The same as the
// engine's backend/app/services/always_thinks.py, which says why; both are tested with
// backend/tests/always_thinks_templates.json.
const ENDED = 'The question is clear.\n\nConsidering the limited time by the user, I have to give the solution based on the '
  + 'thinking directly now.\n';

// Does the template begin every answer with an open thought, whatever "think" says, and can it read a given one?
function opensAThought(template) {
  const text = typeof template === 'string' ? template : '';
  if (!text.includes('.Thinking')) return false;
  const start = text.slice(Math.max(0, text.lastIndexOf('assistant'))); // what stands in front of the answer
  return start.includes('<think>') && !start.includes('</think>') && !/\.(?:IsThinkSet|Think)\b/.test(start);
}

// The request to Ollama's /api/chat, with the ended thought as its last message; with "think": true as it is.
function withoutThought(body) {
  if (body.think) return body;
  return { ...body, think: true, messages: [...body.messages, { role: 'assistant', content: '', thinking: ENDED }] };
}

module.exports = { ENDED, opensAThought, withoutThought };
