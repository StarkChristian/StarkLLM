// The JSON of a tool call as a small local model writes it (ChatArea.jsx). Real n8n, 16 Dec 2026 (S04/S05): after a
// refused template the model's retry had a trailing comma or sat in ```json fences, the card said "Malformed Tool Call
// JSON" and nothing ran; the model was never told. JSON.parse comes first; then only near-misses with one clear meaning
// are mended: code fences around it, a comma before } or ], and } or ] missing at the very end (or one too many there).
// Nothing inside a string is changed. -> { value } or { error } (the parser's message)

const FENCE = /^```[a-zA-Z]*\s*\n?([\s\S]*?)\n?\s*```$/;

// A Windows path with single backslashes ("C:\Users\me\test.txt"): \U is no JSON at all, and \t or \n would silently turn
// into a tab or a new line. Only strings that begin with a drive letter and ONE backslash are changed; there every single
// backslash becomes two, also the one before the closing quote ("C:\docs\"). The values of path arguments always; other
// strings only when the call is no JSON otherwise ("A:\nfirst line" is a text, not a path).
const PATH_VALUE = /("[A-Za-z_]*(?:path|file|folder|dir|directory|source|destination|cwd|repo|root)s?"\s*:\s*)("[A-Za-z]:\\(?!\\)[^"\r\n]*")/gi;
const ANY_PATH = /"[A-Za-z]:\\(?!\\)[^"\r\n]*"/g;
const double = (m) => m.replace(/\\+/g, (b) => (b.length % 2 ? b + '\\' : b));

function mend(text) {
  let out = '';
  const stack = [];
  let inString = false;
  let escaped = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inString) {
      out += c;
      if (escaped) escaped = false;
      else if (c === '\\') escaped = true;
      else if (c === '"') inString = false;
      continue;
    }
    if (c === '"') { inString = true; out += c; continue; }
    if (c === '{' || c === '[') stack.push(c === '{' ? '}' : ']');
    if (c === '}' || c === ']') {
      out = out.replace(/,\s*$/, (m) => m.slice(1)); // a comma before the closer
      if (!stack.length) { if (/^[}\]\s]*$/.test(text.slice(i))) break; } // one too many at the end
      else if (stack[stack.length - 1] !== c) return null; // crossed brackets: not a near-miss
      else stack.pop();
    }
    out += c;
  }
  if (inString) return null;
  out = out.replace(/,\s*$/, '');
  return out + stack.reverse().join('');
}

export function parseToolCallJson(raw) {
  let text = String(raw || '').trim().replace(PATH_VALUE, (_, key, value) => key + double(value));
  try { return { value: JSON.parse(text) }; } catch (e) {
    const first = e && e.message ? e.message : 'not JSON';
    const fenced = FENCE.exec(text);
    if (fenced) text = fenced[1].trim();
    const mended = mend(text.replace(ANY_PATH, double));
    if (mended !== null) {
      try { return { value: JSON.parse(mended), mended: true }; } catch { /* the first error is the one to tell */ }
    }
    return { error: first };
  }
}

// what the model is told about a tool call that is no JSON even so (sent as the tool's result, so it can send it again)
export function brokenCallText(error) {
  return `Error: your tool call was not valid JSON (${String(error || '').slice(0, 160)}). Nothing ran. Send the call again `
    + 'as ONE JSON object in a tool_call block: {"name": "<tool>", "arguments": {...}}, with double quotes, no comments and no comma '
    + 'before } or ]. If a tool result gave you a call to copy, copy it exactly.';
}

// the words every "not valid JSON" result starts with (counted by ChatArea for the cap below)
export const BROKEN_MARK = 'your tool call was not valid JSON';
// after two malformed calls in a row (S07-en, 18 Dec 2026: three malformed set_fields calls, 157 s): no more retries
export const MALFORMED_CAP = 2;
export function brokenStopText(error) {
  return `Error: ${BROKEN_MARK} again (${String(error || '').slice(0, 120)}). Nothing ran. Do NOT send the call again. `
    + 'Ask the user ONE short question about what is missing, or tell the user plainly that it was not done.';
}
// a broken call of create_workflow_simple: its name may come after a step's "name" (a set_fields step), so the
// whole text is searched for the tool's name
export const isCreateCall = (raw) => /"name"\s*:\s*"(?:ext__n8n__)?create_workflow_simple"/.test(String(raw || ''));

// the tool's name from a broken call, for the result line ("Result of the tool …:"), or "tool_call"
export function brokenCallName(raw) {
  const m = /"name"\s*:\s*"([A-Za-z0-9_.-]{1,80})"/.exec(String(raw || ''));
  return m ? m[1].replace(/^ext__[^_]+__/, '') : 'tool_call';
}
