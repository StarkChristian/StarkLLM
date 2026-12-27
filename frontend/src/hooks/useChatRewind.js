// "Rewind to here", its "Undo", and "New chat from here" (utils/chatRewind.js; engine: services/chat_rewind.py).
// The removed messages are never lost: the engine keeps them in the trash, and "Undo" brings them back while nothing
// new was asked in the chat. "Undo" stays offered for the whole session, not only in the toast.
import { useEffect, useRef, useState } from 'react';
import { t } from '../i18n';
import { draftKey, drafts } from '../utils/drafts';
import { forkBody, hadImage, questionText, rewindCut, rewindOffered, rewindStart, undoableRewind, undoProblem } from '../utils/chatRewind';

const PROBLEM_TEXTS = {
  changed: () => t('The chat has gone on since. The removed messages are in the trash.'),
  gone: () => t('The removed messages are no longer in the trash.'),
  failed: () => t('This did not work. Please try again in a moment.'),
};

export function useChatRewind({ getHeaders, messagesRef, setMessages, activeChatIdRef, workspaceId, titleOf, stopAnswer,
  settle, loadChat, openChat, toast, sessionEnded }) {
  const [last, setLast] = useState(null);       // { chatId, partId, workspaceId, text, length }
  const lastRef = useRef(null);
  const remember = (value) => { lastRef.current = value; setLast(value); };

  // the switch of the engine (STARKLLM_CHAT_REWIND): off, the menu under the messages is not shown
  const [offered, setOffered] = useState(false);
  useEffect(() => {
    let alive = true;
    fetch('/api/v1/version')
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => { if (alive) setOffered(rewindOffered(j)); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  const call = async (url, body) => {
    const res = await fetch(`/api/v1/chat/${url}`, {
      method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body || {}),
    });
    if (res.status === 401) sessionEnded();
    let data = null;
    try { data = await res.json(); } catch { /* no body */ }
    return { status: res.status, ok: res.ok, data };
  };

  const undo = async (which = lastRef.current) => {
    if (!which) return;
    try {
      const r = await call(`rewind/${which.partId}/undo`);
      if (r.status === 401) return;
      if (lastRef.current && lastRef.current.partId === which.partId) remember(null);
      if (!r.ok) { toast.error(PROBLEM_TEXTS[undoProblem(r.status, r.data)]()); return; }
      const key = draftKey(which.workspaceId, which.chatId);
      if (which.text && drafts.get(key).text === which.text) drafts.setText(key, '');   // the question is back in the chat
      if (activeChatIdRef.current === which.chatId) await loadChat(which.chatId);
      toast.success(t('The removed messages are back.'));
    } catch {
      toast.error(PROBLEM_TEXTS.failed());
    }
  };

  // true when the chat was cut here
  const rewind = async (index) => {
    stopAnswer();                               // an answer that is still written would come back
    await settle();
    const list = messagesRef.current;
    const msg = list[index];
    const chatId = activeChatIdRef.current;
    if (!msg) return false;
    const start = rewindStart(list, index);
    const cut = rewindCut(list, index);
    let partId = null;
    if (cut) {
      if (!chatId) return false;
      try {
        const r = await call('rewind', { chat_id: chatId, ...cut, part_title: t('{title} (removed part)', { title: titleOf(chatId) }) });
        if (r.status === 401) return false;
        if (!r.ok) throw new Error(String(r.status));
        partId = r.data && r.data.part_id;
      } catch {
        toast.error(PROBLEM_TEXTS.failed());
        return false;
      }
    }
    setMessages(list.slice(0, start));
    const text = questionText(msg);
    if (text) drafts.setText(draftKey(workspaceId, chatId), text);   // to change it and ask again
    if (hadImage(msg)) toast.warning(t('The image of this question is not kept. Add the image again to ask about it.'));
    if (partId) {
      const done = { chatId, partId, workspaceId, text, length: start };
      remember(done);
      toast.success(t('Gone back to this point. The removed messages are in the trash.'), 12000,
        { label: t('Undo'), onClick: () => undo(done) });
    }
    return true;
  };

  const fork = async (index) => {
    const chatId = activeChatIdRef.current;
    const body = forkBody(messagesRef.current, index);
    if (!chatId || !body) return;
    try {
      const r = await call('fork', { chat_id: chatId, ...body, title: t('{title} (copy)', { title: titleOf(chatId) }) });
      if (r.status === 401) return;
      if (!r.ok) throw new Error(String(r.status));
      await openChat(r.data.chat_id);
      toast.success(t('A new chat starts from here. The old chat stays as it was.'));
    } catch {
      toast.error(PROBLEM_TEXTS.failed());
    }
  };

  return { offered, rewind, fork, undo: () => undo(), undoable: (chatId, messages) => undoableRewind(last, chatId, messages) };
}
