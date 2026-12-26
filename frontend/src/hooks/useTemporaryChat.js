// The temporary chat of this window (utils/temporaryChat.js): which chat it is, the switch of the start page, and
// closing it when the user goes to another chat or closes the window.
import { useCallback, useEffect, useRef, useState } from 'react';
import { closeTemporary, switchTemporary, temporaryAvailable, toClose } from '../utils/temporaryChat';
import { draftKey, drafts } from '../utils/drafts';
import { webTaskBridge } from '../utils/webTask';

export function useTemporaryChat({ token, getHeaders, workspaceId, activeChatId, onOpened, onListChanged, onUnauthorized }) {
  const [temporaryId, setTemporaryId] = useState(null);
  const [available, setAvailable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);   // the last switch did not work: the start page says so
  const idRef = useRef(null);
  const headersRef = useRef(getHeaders);
  headersRef.current = getHeaders;

  const close = useCallback((chatId, keepalive = false) => {
    drafts.forget(draftKey(null, chatId)); // not even the unsent text stays
    const bridge = webTaskBridge(); // its web task ends; its pages were never put into the history of the window
    if (bridge && bridge.temporaryClosed) bridge.temporaryClosed().catch(() => {});
    return closeTemporary({ fetch: (...a) => fetch(...a), headers: headersRef.current(), chatId, keepalive });
  }, []);

  useEffect(() => {
    if (!token) { setAvailable(false); return; }
    temporaryAvailable({ fetch: (...a) => fetch(...a), headers: headersRef.current() }).then(setAvailable);
  }, [token]);

  // another chat (or none) is open now: the temporary one is closed, and with it removed
  useEffect(() => {
    const gone = toClose(idRef.current, activeChatId);
    if (gone == null) return;
    idRef.current = null;
    setTemporaryId(null);
    close(gone);
  }, [activeChatId, workspaceId, close]);

  // the window closes or reloads: removed too (the engine removes what is left at its next start)
  useEffect(() => {
    const leave = () => { if (idRef.current != null) close(idRef.current, true); };
    window.addEventListener('pagehide', leave);
    return () => window.removeEventListener('pagehide', leave);
  }, [close]);

  const toggle = useCallback(async (on) => {
    if (busy || !workspaceId) return;
    setBusy(true);
    setFailed(false);
    try {
      const r = await switchTemporary({ fetch: (...a) => fetch(...a), headers: headersRef.current(), workspaceId, chatId: activeChatId, on });
      if (r.status === 401 && onUnauthorized) onUnauthorized();
      if (!r.ok) { setFailed(r.status !== 401); return; }
      idRef.current = r.temporary ? r.chatId : null;
      setTemporaryId(idRef.current);
      if (r.chat && onOpened) onOpened(r.chat);
      if (onListChanged) onListChanged();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }, [busy, workspaceId, activeChatId, onOpened, onListChanged, onUnauthorized]);

  const isTemporary = temporaryId != null && String(temporaryId) === String(activeChatId);
  return { available, isTemporary, busy, failed, toggle };
}
