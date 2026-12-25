// The mark of an AI-made file (EU AI Act, Article 50(2); design: docs/design/ai-notices.md, section 4): the same five
// fields in every format that has a place for them. It holds no personal data: no name, no question, no path.
// Pure, no import of the i18n module, so node tests it.

export const GENERATOR = 'StarkLLM';
export const KINDS = ['chat', 'chat-answer', 'letter', 'summary', 'studio', 'audio'];

// a model name is a short word like "qwen3:8b"; whatever else it holds (line breaks, quotes) cannot reach a file header
const cleanModel = (model) => String(model == null ? '' : model).replace(/[^\w.:\-/@+]/g, '').slice(0, 80);

/** -> { ai_generated: true, generator, model?, created, kind }. created: ISO 8601, UTC (a "Z" is the time zone). */
export function aiMark({ model = '', kind = 'chat', now = new Date() } = {}) {
  const mark = { generator: GENERATOR, ai_generated: true };
  const name = cleanModel(model);
  if (name) mark.model = name;
  mark.created = now.toISOString();
  mark.kind = KINDS.includes(kind) ? kind : 'chat';
  return mark;
}

/** The lines of a Markdown front matter (without the --- lines and without a title): "generator: StarkLLM\n…" */
export function markFrontMatter(mark) {
  return Object.entries(mark).map(([key, value]) => `${key}: ${typeof value === 'string' ? JSON.stringify(value) : value}`)
    .join('\n').replace(/^generator: "StarkLLM"$/m, 'generator: StarkLLM');
}

/** The <meta> tags of an HTML page: the five fields, with the older names kept (generator, ai-generated, keywords). */
export function markMetaTags(mark, esc) {
  const tags = [
    `<meta name="generator" content="${esc(mark.generator)} (AI-generated content)">`,
    '<meta name="ai-generated" content="true">',
    '<meta name="keywords" content="AI-generated">',
  ];
  if (mark.model) tags.push(`<meta name="starkllm-model" content="${esc(mark.model)}">`);
  tags.push(`<meta name="starkllm-created" content="${esc(mark.created)}">`, `<meta name="starkllm-kind" content="${esc(mark.kind)}">`);
  return tags.join('\n  ');
}

/** The lines of the plain-text head: "model: …" and so on, after the visible note. */
export function markTextLines(mark) {
  return [mark.model ? `model: ${mark.model}` : '', `created: ${mark.created}`, `kind: ${mark.kind}`].filter(Boolean).join('\n');
}
