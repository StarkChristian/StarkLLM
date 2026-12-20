// The AI's memory of a long chat (proposal P5): a small meter of how full it was at the last answer, a divider where
// the running summary ends, and a dialog to read, correct or undo the summary or start a new chat from it. The
// summary is made by the engine (services/chat_compaction.py); nothing here deletes a message. Pins (proposal P6,
// services/chat_pins.py): a pinned message stays whole in what the AI reads, a pinned document is named in every
// prompt and its passages are preferred.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { X, Layers, Gauge, Pin, PinOff } from 'lucide-react';
import modal from './SummaryModal.module.css';
import styles from './ChatMemory.module.css';
import DialogBox from './DialogBox';
import HintButton from './HoverHint';
import { t } from '../i18n';
import { count } from '../utils/locale';
import { useEscape } from '../utils/useEscape';
import { keyForRequest } from '../utils/cloudKey';
import { everyFewMinutes, formatTokens, isPinned, meterLevel, meterView, modelSettings, toLocalHeadings, toModelHeadings, unpinnedDocuments } from '../utils/chatMemory';

// the sections of a summary as the user reads them, in the order of MODEL_HEADINGS (utils/chatMemory.js)
export const headings = () => [t('How you want answers'), t('Warnings'), t('Facts you gave'), t('Goals'), t('Decisions and agreements'),
  t('Documents and files'), t('Open questions')];

const OPEN_EVENT = 'starkllm:chat-memory';

export function useChatMemory({ chatId, token, isGenerating, toast, onOpenChat, workspaceId }) {
  const [ctx, setCtx] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const chatRef = useRef(chatId);
  chatRef.current = chatId;
  const headers = useCallback(() => ({ 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }), [token]);

  const reload = useCallback(async () => {
    const id = chatRef.current;
    if (!id || !token) { setCtx(null); return; }
    try {
      const r = await fetch(`/api/v1/chat/${id}/context`, { headers: headers() });
      if (r.ok && chatRef.current === id) setCtx(await r.json());
    } catch { /* the meter waits for the next answer */ }
  }, [token, headers]);

  // the meter beside the model picker opens this dialog (SidebarTokenMeter)
  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN_EVENT, show);
    return () => window.removeEventListener(OPEN_EVENT, show);
  }, []);
  // while this chat is open, its model is not unloaded after 5 minutes (backend: services/model_stay.py)
  useEffect(() => (chatId && token ? everyFewMinutes(() => fetch(`/api/v1/chat/${chatId}/open`, { method: 'POST', headers: headers() }).catch(() => {})) : undefined),
    [chatId, token, headers]);
  // another chat, or an answer that just ended (a summary may have been made after it)
  useEffect(() => { setCtx(null); reload(); }, [chatId, reload]);
  useEffect(() => {
    if (isGenerating) return undefined;
    const timer = setTimeout(reload, 1500);
    return () => clearTimeout(timer);
  }, [isGenerating, reload]);

  const call = useCallback(async (method, path, body, done) => {
    const id = chatRef.current;
    if (!id) return null;
    setBusy(true);
    try {
      const r = await fetch(`/api/v1/chat/${id}/${path}`, { method, headers: headers(), body: body ? JSON.stringify(body) : undefined });
      if (!r.ok) throw new Error(String(r.status));
      const data = await r.json();
      if (done && toast) toast.success(done);
      return data;
    } catch {
      if (toast) toast.error(t('The summary could not be made or changed. Please try again in a moment.'));
      return null;
    } finally {
      setBusy(false);
    }
  }, [headers, toast]);

  const summariseUpTo = useCallback(async (messageId) => {
    if (toast) toast.info(t('Summarizing… This takes about as long as an answer.'));
    const data = await call('POST', 'summary', { upto_message_id: messageId, ...modelSettings(window.localStorage), api_key: await keyForRequest(token) },
      t('Everything up to here is summarized for the AI. The messages stay here for you.'));
    if (data) setCtx(data);
  }, [call, token]);
  const save = useCallback(async (text) => {
    const data = await call('PUT', 'summary', { summary: toModelHeadings(text, headings()) }, t('The summary was saved. The AI reads it from the next question on.'));
    if (data) setCtx(data);
    return Boolean(data);
  }, [call]);
  const undo = useCallback(async () => {
    const data = await call('DELETE', 'summary', null, t('The summary is undone. The AI reads the messages again as far as they fit.'));
    if (data) { setCtx(data); setOpen(false); }
  }, [call]);
  const newChat = useCallback(async () => {
    const data = await call('POST', 'summary/new-chat', {});
    if (data && onOpenChat) { setOpen(false); onOpenChat(data.id); }
  }, [call, onOpenChat]);

  // pin or unpin a message ({message_id}) or a document ({document_id})
  const setPin = useCallback(async (body, on) => {
    const id = chatRef.current;
    if (!id) return;
    try {
      const r = await fetch(`/api/v1/chat/${id}/pins${on ? '' : '/remove'}`, { method: 'POST', headers: headers(), body: JSON.stringify(body) });
      if (r.status === 409) { if (toast) toast.error(t('Too many pins in this chat. Unpin one first.')); return; }
      if (!r.ok) throw new Error(String(r.status));
      if (chatRef.current === id) setCtx(await r.json());
      if (on && toast) toast.success(t('Pinned. The AI keeps it from the next question on.'));
    } catch {
      if (toast) toast.error(t('The pin could not be changed. Please try again in a moment.'));
    }
  }, [headers, toast]);
  // the documents of the workspace, for "pin a document" in the dialog
  useEffect(() => {
    if (!open || !workspaceId || !token) return;
    fetch(`/api/v1/documents/${workspaceId}`, { headers: headers() })
      .then((r) => (r.ok ? r.json() : [])).then((d) => setDocuments(Array.isArray(d) ? d : [])).catch(() => setDocuments([]));
  }, [open, workspaceId, token, headers]);

  return { ctx, open, setOpen, busy, reload, summariseUpTo, save, undo, newChat, setPin, documents };
}

export function PinButton({ pinned, onPin, id, className }) {
  const label = pinned ? t('Unpin this message') : t('Pin this message');
  return (
    <HintButton className={className} onClick={() => onPin({ message_id: id }, !pinned)} name={label}
      text={pinned ? t('The AI may then sum it up when the chat gets long.') : t('The AI then keeps this message whole, even in a long chat.')}
      aria-pressed={pinned}>
      {pinned ? <PinOff size={14} /> : <Pin size={14} />}
    </HintButton>
  );
}

function PinnedSection({ memory }) {
  const pins = (memory.ctx && memory.ctx.pins) || { messages: [], documents: [] };
  const free = unpinnedDocuments(memory.documents, memory.ctx);
  const empty = !pins.messages.length && !pins.documents.length;
  return (
    <section className={styles.pins} aria-labelledby="dlg-chat-pins-title">
      <h4 id="dlg-chat-pins-title"><Pin size={13} aria-hidden="true" /> {t('Pinned')}</h4>
      <p className={styles.hint}>{empty ? t('Nothing pinned yet. Use the pin under a message, or pin a document here.')
        : t('Pinned messages and documents stay in what the AI reads, also in a long chat.')}</p>
      <ul>
        {pins.messages.map((m) => (
          <li key={`m${m.id}`}><span dir="auto">{m.excerpt}</span>
            <button type="button" onClick={() => memory.setPin({ message_id: m.id }, false)}>{t('Unpin')}</button></li>
        ))}
        {pins.documents.map((d) => (
          <li key={`d${d.id}`}><span dir="auto">{d.filename}</span>
            <button type="button" onClick={() => memory.setPin({ document_id: d.id }, false)}>{t('Unpin')}</button></li>
        ))}
      </ul>
      {free.length > 0 && (
        <select value="" aria-label={t('Pin a document')} onChange={(e) => { if (e.target.value) memory.setPin({ document_id: Number(e.target.value) }, true); }}>
          <option value="">{t('Pin a document')}</option>
          {free.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
        </select>
      )}
    </section>
  );
}

export function ChatMemoryMeter({ memory }) {
  const { ctx } = memory;
  const level = meterLevel(ctx);
  if (!level) return null;
  const label = t('Conversation memory: {percent} %', { percent: ctx.percent });
  return (
    <HintButton beside className={`${styles.meter} ${styles[level]}`} onClick={() => memory.setOpen(true)}
      name={label} text={t('Shows how full the AI’s memory of this chat is. When it gets full, StarkLLM sums up the older part by itself.')}>
      <Gauge size={14} aria-hidden="true" />
      <span className={styles.meterBar} aria-hidden="true"><span style={{ width: `${Math.max(4, Math.min(100, ctx.percent))}%` }} /></span>
    </HintButton>
  );
}

// beside the model picker (Sidebar.jsx): tokens used of the current model's context size, and what fills it
export function SidebarTokenMeter({ token, chatId, model, writing }) {
  const [ctx, setCtx] = useState(null);
  const [limit, setLimit] = useState(null);
  const auth = { headers: { Authorization: `Bearer ${token}` } };
  useEffect(() => {
    if (!token || !model) { setLimit(null); return; }
    const { provider, base_url: baseUrl } = modelSettings(window.localStorage);
    const q = new URLSearchParams({ model, provider: provider || 'ollama', ...(baseUrl ? { base_url: baseUrl } : {}) });
    fetch(`/api/v1/chat/settings/context-size?${q}`, auth).then((r) => (r.ok ? r.json() : null)).then(setLimit).catch(() => setLimit(null));
  }, [token, model]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!chatId) setCtx(null);
    if (!token || !chatId || writing) return undefined;
    let gone = false;
    const timer = setTimeout(() => fetch(`/api/v1/chat/${chatId}/context`, auth).then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (!gone) setCtx(d); }).catch(() => {}), 1500);
    return () => { gone = true; clearTimeout(timer); };
  }, [token, chatId, writing]); // eslint-disable-line react-hooks/exhaustive-deps
  const view = meterView(ctx, limit);
  if (!view) return null;
  const names = { history: t('Chat history'), documents: t('Documents'), summary: t('Summary of the chat'), instructions: t('Instructions') };
  const title = [t('Context size of {model}: {window} tokens', { model, window: count(view.window) }),
    t('Used at the last answer: {used} tokens ({percent} %)', { used: count(view.used), percent: view.percent }),
    ...view.parts.map(([k, n]) => `${names[k]}: ${count(n)}`),
    t('Click to see the summary, summarize the chat or start a new chat with the summary.')].join('\n');
  return (
    <button type="button" className={`${styles.sideMeter} ${styles[view.level] || ''}`} title={title}
      aria-label={t('Conversation memory: {percent} %', { percent: view.percent })}
      onClick={() => window.dispatchEvent(new CustomEvent(OPEN_EVENT))}>
      <span className={styles.meterBar} aria-hidden="true"><span style={{ width: `${Math.max(2, view.percent)}%` }} /></span>
      <span className={styles.sideMeterText}><bdi>{formatTokens(view.used)} / {formatTokens(view.window)}</bdi> · {view.percent} %</span>
    </button>
  );
}

export function SummaryDivider({ memory }) {
  return (
    <div className={styles.divider} role="note">
      <Layers size={13} aria-hidden="true" />
      <span>{t('Up to here, the AI keeps a summary of this chat. The messages stay here for you.')}</span>
      <button type="button" onClick={() => memory.setOpen(true)}>{t('Show summary')}</button>
    </div>
  );
}

export function SummaryDialog({ memory }) {
  const { ctx, busy } = memory;
  const close = () => memory.setOpen(false);
  useEscape(close, memory.open);
  const shown = toLocalHeadings(ctx && ctx.summary, headings());
  const [text, setText] = useState(shown);
  const [editing, setEditing] = useState(false);
  useEffect(() => { setText(shown); setEditing(false); }, [shown, memory.open]);
  if (!memory.open) return null;
  return (
    <div className={modal.backdrop} onClick={(e) => { if (e.target === e.currentTarget) close(); }}>
      <DialogBox className={modal.modal} onClose={close} closeOnEscape={false} labelledBy="dlg-chat-memory-title">
        <div className={modal.header}>
          <div className={modal.headerLeft}>
            <div className={modal.headerIcon}><Layers size={16} /></div>
            <div>
              <h3 id="dlg-chat-memory-title" className={modal.title}>{t('Summary for the AI')}</h3>
              {ctx && ctx.percent != null && <p className={modal.subtitle}>{t('Conversation memory: {percent} %', { percent: ctx.percent })}</p>}
            </div>
          </div>
          <button className={modal.closeBtn} onClick={close} title={t('Close')}><X size={16} /></button>
        </div>
        <div className={modal.body}>
          <PinnedSection memory={memory} />
          {ctx && ctx.summary ? (
            <>
              <p className={styles.hint}>{t('This is what the AI keeps of the older part of this chat. You can correct it; the AI reads your version from the next question on.')}</p>
              {editing ? (
                <textarea className={styles.editor} dir="auto" value={text} onChange={(e) => setText(e.target.value)} rows={14} aria-label={t('Summary for the AI')} />
              ) : (
                <div className={styles.summaryText} dir="auto">{shown}</div>
              )}
              <div className={styles.actions}>
                {editing ? (
                  <>
                    <button type="button" className={styles.primary} disabled={busy} onClick={async () => { if (await memory.save(text)) setEditing(false); }}>{t('Save')}</button>
                    <button type="button" disabled={busy} onClick={() => { setText(shown); setEditing(false); }}>{t('Cancel')}</button>
                  </>
                ) : (
                  <>
                    <button type="button" disabled={busy} onClick={() => setEditing(true)}>{t('Correct the summary')}</button>
                    <button type="button" disabled={busy} onClick={() => memory.newChat()}>{t('Start a new chat with this summary')}</button>
                    <button type="button" disabled={busy} onClick={memory.undo}>{t('Undo summary')}</button>
                  </>
                )}
              </div>
            </>
          ) : (
            <p className={styles.hint}>{t('No summary yet. StarkLLM makes one when the chat gets long, or when you choose “Summarize everything up to here” under an answer.')}</p>
          )}
        </div>
      </DialogBox>
    </div>
  );
}
