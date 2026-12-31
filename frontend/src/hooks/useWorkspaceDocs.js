// The documents of the open workspace: the list, the status polling after an upload, the line in the chat that says
// when a document is ready, and the refresh every 20 seconds. Moved out of App.jsx as it was (2.11 split).
import { useEffect, useRef } from 'react';
import { t } from '../i18n';
import { isolate } from '../utils/bidi';
import { indexingError } from '../utils/indexingError';
import { pagesLeftOut } from '../utils/pagesLeftOut';

export function useWorkspaceDocs({ activeWorkspace, getHeaders, sessionEnded, workspaceDocs, setWorkspaceDocs, docPollingRef, setMessages, token, showDocManager }) {
  const docsOf = useRef(null); // the workspace whose documents are shown
  docsOf.current = activeWorkspace?.id;
  const fetchWorkspaceDocs = async (workspaceId) => {
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}`, { headers: getHeaders() });
      if (res.status === 401) { sessionEnded(); return; }
      if (!res.ok) return;
      const data = await res.json();
      if (docsOf.current === workspaceId) setWorkspaceDocs(data); // not the answer for the workspace before
    } catch (err) {
      console.error('Error fetching workspace documents:', err);
    }
  };

  // Terminal statuses — polling stops when all docs reach one of these
  const TERMINAL_STATUSES = ['indexed', 'failed', 'missing'];

  const startDocPolling = (workspaceId) => {
    // Clear any existing polling interval
    if (docPollingRef.current) clearInterval(docPollingRef.current);

    docPollingRef.current = setInterval(async () => {
      try {
        const res = await fetch(`/api/v1/documents/${workspaceId}`, { headers: getHeaders() });
        if (!res.ok) return;
        const data = await res.json();
        if (docsOf.current !== workspaceId) return;
        setWorkspaceDocs(data);

        // Stop polling when all docs are in a terminal state
        const allDone = data.every(d => TERMINAL_STATUSES.includes(d.status));
        if (allDone) {
          clearInterval(docPollingRef.current);
          docPollingRef.current = null;
        }
      } catch (err) {
        console.error('Doc polling error:', err);
      }
    }, 2000);
  };

  // The upload line in the chat says when the document is ready (or why it could not be read)
  useEffect(() => {
    if (!workspaceDocs.length) return;
    setMessages(prev => {
      let changed = false;
      const next = prev.map(m => {
        if (!m.uploadId) return m;
        const d = workspaceDocs.find(x => x.id === m.uploadId);
        if (!d || !TERMINAL_STATUSES.includes(d.status)) return m;
        changed = true;
        const name = d.filename || '';
        return d.status === 'failed'
          ? { role: 'system', content: t('{name} could not be read: {error}', { name: isolate(name), error: indexingError(d.error_message) || t('unknown error') }) }
          : { role: 'system', docId: m.uploadId, content: [t('{name} is ready. Ask me about it.', { name: isolate(name) }), pagesLeftOut(d)].filter(Boolean).join(' ') };
      });
      return changed ? next : prev;
    });
  }, [workspaceDocs]);

  // Cleanup polling on unmount or when workspace changes
  useEffect(() => {
    return () => {
      if (docPollingRef.current) clearInterval(docPollingRef.current);
    };
  }, [activeWorkspace?.id]);

  // Letters also arrive without this window: from the phone, a watched folder, an e-mail. The list was read only when the
  // workspace changed, so Manage Documents did not show a letter that the inbox already had.
  useEffect(() => {
    if (!activeWorkspace || !token) return undefined;
    if (showDocManager) fetchWorkspaceDocs(activeWorkspace.id);
    const timer = setInterval(() => fetchWorkspaceDocs(activeWorkspace.id), 20000); // like the inbox
    return () => clearInterval(timer);
  }, [activeWorkspace?.id, token, showDocManager]);

  return { fetchWorkspaceDocs, startDocPolling };
}
