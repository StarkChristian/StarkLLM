// A document translated side by side (components/TranslateView.jsx; engine: POST /api/v1/translate/document). The
// engine answers with one JSON line per piece of the document; the view shows each piece as soon as it is there.

// The engine's answer, line by line: onLine(object) for each JSON line. Blank lines are skipped. Throws AbortError
// when the user stopped (the signal of the fetch).
export async function readLines(response, onLine) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let rest = '';
  const take = (line) => { if (line.trim()) onLine(JSON.parse(line)); };
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    rest += decoder.decode(value, { stream: true });
    const lines = rest.split('\n');
    rest = lines.pop();
    lines.forEach(take);
  }
  take(rest + decoder.decode());
}

// the rows so far with the new paragraphs of one line in their places
export function addRows(rows, paragraphs) {
  const out = rows.slice();
  for (const p of paragraphs || []) out[p.index] = p;
  return out;
}

// what the user should look up in the original: values the translation lost or changed
export function toCheck(row) {
  return [...new Set([...(row?.missing || []), ...(row?.added || [])])];
}

// the translation as one text (copy, Word, PDF): the note first; a paragraph that could not be translated stays as
// in the original, so nothing of the document is lost
export function translationText(rows, note = '') {
  const body = (rows || []).filter(Boolean).map((r) => (r.failed || !r.translation ? r.original : r.translation)).join('\n\n');
  return note ? `${note}\n\n${body}` : body;
}

// why the engine refused ({detail: {code}}): 'off', 'no-local-model', 'empty' or 'error'
export function refusalCode(body) {
  const code = body?.detail?.code;
  return ['off', 'no-local-model', 'empty'].includes(code) ? code : 'error';
}

// the most of a document the engine translates (services/doc_translate.MAX_TEXT); a longer text is cut here, so the
// engine translates its beginning instead of refusing the whole document. Never in the middle of a sign pair.
export const MAX_TEXT = 400000;
export function limitText(text, max = MAX_TEXT) {
  const s = String(text || '');
  if (s.length <= max) return s;
  const cut = s.slice(0, max);
  return /[\uD800-\uDBFF]$/.test(cut) ? cut.slice(0, -1) : cut;
}
// whether only the beginning of the text is translated; the view says so in plain words
export const wasCut = (text, max = MAX_TEXT) => String(text || '').length > max;

export const RTL_LANGUAGES = ['fa', 'ar', 'he', 'ur'];
export const directionOf = (lang) => (RTL_LANGUAGES.includes(String(lang || '').slice(0, 2)) ? 'rtl' : 'ltr');
