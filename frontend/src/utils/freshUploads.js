// The documents added in this chat since its last answer (the upload lines of App.jsx: uploadId while it is read,
// docId once it is ready). The chat request sends their ids, so a typed "What does this letter want from me?" means
// the letter just added and not the one whose words fit best (backend services/this_document.py; the server checks
// that each one is a document of the workspace, read, and newer than the chat's last answer).
export function freshUploadIds(messages) {
  const ids = [];
  for (let i = (messages || []).length - 1; i >= 0; i--) {
    const m = messages[i] || {};
    if (m.role === 'assistant' && !m.greeting) break;
    const id = m.docId ?? m.uploadId;
    if (Number.isInteger(id) && !ids.includes(id)) ids.push(id);
  }
  return ids.reverse().slice(-5);
}
