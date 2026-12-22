// "Open with" in Explorer (docs/open-with.md): the desktop app hands over the name of a file and a token; the content
// comes only after the user chose what to do with it. No React here, so the node tests can use it.
export const openWithBridge = () => (typeof window !== 'undefined' && window.starkllmDesktop && window.starkllmDesktop.openWith) || null;

const TYPES = {
  pdf: 'application/pdf', docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  txt: 'text/plain', md: 'text/markdown', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  tif: 'image/tiff', tiff: 'image/tiff',
};

/** Why a file cannot be used: a sentence for t(). code: from the desktop app or the engine. */
export function problemText(code) {
  switch (code) {
    case 'network': return 'This file is on another computer or a network share. Copy it to this computer first, then open it again.';
    case 'missing': return 'This file is no longer there.';
    case 'not-a-file': return 'This is a shortcut or a folder, not a file StarkLLM can open.';
    case 'empty': return 'This file is empty.';
    case 'too-large': return 'This file is larger than 100 MB, which is too large for StarkLLM.';
    case 'unsupported': return 'StarkLLM cannot open this kind of file.';
    case 'unreadable': return 'StarkLLM could not read any text in this file. It may be damaged or protected with a password.';
    default: return 'That did not work. Please try again.';
  }
}

/** An error with a code for problemText. */
export function problem(code) {
  const e = new Error(code);
  e.code = code;
  return e;
}

/** The chosen file with its content, from the desktop app. */
export async function readOpened(bridge, token) {
  const r = await bridge.read(token);
  if (!r || r.error || !r.bytes) throw problem((r && r.error) || 'failed');
  const ext = String(r.name || '').split('.').pop().toLowerCase();
  return new File([r.bytes], r.name, { type: TYPES[ext] || 'application/octet-stream' });
}

/** Adds the file to a workspace, as any upload. Returns the document of the answer. */
export async function addTo(workspaceId, file, headers, fetchFn = fetch) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetchFn(`/api/v1/documents/${workspaceId}/upload`, { method: 'POST', headers, body: form });
  if (!res.ok) throw problem(res.status === 413 ? 'too-large' : 'failed');
  return res.json();
}

/** Asks about the file without adding it. Returns the answer of the engine (a stream) with what it said about the file. */
export async function askAbout(file, { question, previous, model, language, headers, signal }, fetchFn = fetch) {
  const form = new FormData();
  form.append('question', question);
  form.append('file', file);
  if (model) form.append('model', model);
  if (language) form.append('language', language);
  if (previous && previous.question && previous.answer) {
    form.append('previous_question', previous.question.slice(0, 2000));
    form.append('previous_answer', previous.answer.slice(0, 20000));
  }
  const res = await fetchFn('/api/v1/chat/file-question', { method: 'POST', headers, body: form, signal });
  if (!res.ok) {
    const j = await res.json().catch(() => ({}));
    throw problem((j.detail && j.detail.code) || 'failed');
  }
  let warnings = [];
  try { warnings = JSON.parse(res.headers.get('X-File-Warnings') || '[]'); } catch { /* none */ }
  return { response: res, whole: res.headers.get('X-File-Whole') !== '0', warnings };
}
