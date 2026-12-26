// A side question (docs/design/learnharness-ideas.md, idea 1). Rendered once by the app:
//  * text selected in an answer or in a document view (elements marked data-side-ask) gets a small "Ask about this"
//    button under the selection;
//  * the button opens a floating panel: the selected text, a question, the streamed answer. The engine answers in a
//    call of its own, on this PC, without tools and without searching the documents. The chat and a running web task
//    go on untouched;
//  * with a chat on screen the exchange is kept with that chat (and shown here again), and the chat's next question
//    tells the model about it.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import MarkdownIt from 'markdown-it';
import { cjkEmphasis } from '../utils/markdownCjk';
import { answerDirections } from '../utils/answerBidi';
import { MessageCircleQuestion, Send, Square, Trash2, X } from 'lucide-react';
import styles from './SideQuestion.module.css';
import { t, language } from '../i18n';
import HelpButton from './HelpButton';
import { focusableIn } from '../hooks/useDialog';
import { OPEN_EVENT, buttonPlace, readStream, selectedIn, sideRequest } from '../utils/sideQuestion';

// the answer as simple Markdown: no HTML, no links, no images (nothing in the panel opens or loads anything)
// **bold** next to Chinese or Japanese punctuation closes (markdownCjk.js), and every block has its direction, as in
// the chat (2.8, website review: a Japanese side answer showed its stars)
const md = answerDirections(cjkEmphasis(new MarkdownIt({ html: false, linkify: false, breaks: true })));
md.disable(['link', 'image', 'autolink']);

function Exchange({ item, onDelete }) {
  return (
    <div className={styles.exchange}>
      {item.selection && <blockquote className={styles.quote} dir="auto" aria-label={t('Selected text')}>{item.selection}</blockquote>}
      <div className={styles.question} dir="auto">{item.question}</div>
      {item.answer
        ? <div className={`bidi-text ${styles.answer}`} dir="auto" dangerouslySetInnerHTML={{ __html: md.render(item.answer) }} />
        : !item.failed && <div className={styles.waiting} role="status">…</div>}
      {item.failed && <div className={styles.failed} role="alert">{t('The side question could not be answered.')}</div>}
      {onDelete && (
        <button type="button" className={styles.deleteBtn} onClick={onDelete} title={t('Delete this side question')} aria-label={t('Delete this side question')}>
          <Trash2 size={14} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export default function SideQuestion({ token, workspaceId, chatId, chatVisible, messages, model }) {
  const [pick, setPick] = useState(null);       // the selection that can be asked about, with the place of its button
  const [open, setOpen] = useState(false);
  const [quote, setQuote] = useState(null);     // { text, source } of the question being written
  const [question, setQuestion] = useState('');
  const [live, setLive] = useState(null);       // the exchange being answered: { selection, question, answer, failed }
  const [rows, setRows] = useState([]);         // the side questions kept with this chat
  const [running, setRunning] = useState(false);
  const panelRef = useRef(null);
  const buttonRef = useRef(null);
  const inputRef = useRef(null);
  const listRef = useRef(null);
  const abortRef = useRef(null);
  const keptChat = chatVisible && chatId ? chatId : null;
  const auth = useCallback((extra = {}) => ({ ...extra, ...(token ? { Authorization: `Bearer ${token}` } : {}) }), [token]);

  const loadRows = useCallback(async () => {
    if (!keptChat) { setRows([]); return []; }
    try {
      const res = await fetch(`/api/v1/chat/session/${keptChat}/side-questions`, { headers: auth() });
      const data = res.ok ? await res.json() : [];
      const list = Array.isArray(data) ? data : [];
      setRows(list);
      return list;
    } catch (_) {
      return [];
    }
  }, [keptChat, auth]);

  // the button under a selection
  useEffect(() => {
    const ours = (target) => (panelRef.current && panelRef.current.contains(target)) || (buttonRef.current && buttonRef.current.contains(target));
    const look = (e) => {
      if (ours(e.target)) return;
      setTimeout(() => {
        const found = selectedIn(window.getSelection());
        const place = found && buttonPlace(found.rect, { width: window.innerWidth, height: window.innerHeight });
        setPick(found && place ? { text: found.text, source: found.source, ...place } : null);
      }, 0);
    };
    const gone = () => { const s = window.getSelection(); if (!s || s.isCollapsed) setPick(null); };
    const moved = (e) => { if (!ours(e.target)) setPick(null); };
    document.addEventListener('mouseup', look);
    document.addEventListener('keyup', look);
    document.addEventListener('selectionchange', gone);
    window.addEventListener('scroll', moved, true);
    window.addEventListener('resize', moved);
    return () => {
      document.removeEventListener('mouseup', look);
      document.removeEventListener('keyup', look);
      document.removeEventListener('selectionchange', gone);
      window.removeEventListener('scroll', moved, true);
      window.removeEventListener('resize', moved);
    };
  }, []);

  const openWith = useCallback((selected) => {
    if (selected) setQuote({ text: selected.text, source: selected.source });
    setPick(null);
    setOpen(true);
  }, []);

  // the button above the chat opens the panel too, with the selection of that moment when there is one
  useEffect(() => {
    const onOpen = () => openWith(selectedIn(window.getSelection()));
    window.addEventListener(OPEN_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_EVENT, onOpen);
  }, [openWith]);

  useEffect(() => { if (open) loadRows(); }, [open, loadRows]);
  useEffect(() => { if (open && inputRef.current) inputRef.current.focus(); }, [open, quote]);
  useEffect(() => { if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight; }, [rows, live]);
  useEffect(() => () => { if (abortRef.current) abortRef.current.abort(); }, []);

  const close = () => { setOpen(false); setQuote(null); };

  const ask = async () => {
    const asked = question.trim();
    if (!asked || running || !workspaceId) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setLive({ selection: quote ? quote.text : '', question: asked, answer: '' });
    setQuestion('');
    setRunning(true);
    let failed = false;
    try {
      const res = await fetch('/api/v1/chat/side-question', {
        method: 'POST',
        headers: auth({ 'Content-Type': 'application/json' }),
        signal: controller.signal,
        body: JSON.stringify(sideRequest({
          workspaceId, chatId, chatVisible, messages, quote, question: asked, model,
          provider: localStorage.getItem('llm_provider') || 'ollama', language: language(),
        })),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const full = await readStream(res, (text) => setLive((l) => (l ? { ...l, answer: text } : l)));
      failed = !full.trim();
    } catch (err) {
      failed = err.name !== 'AbortError';
    } finally {
      abortRef.current = null;
      setRunning(false);
      setQuote(null);
      if (failed) setLive((l) => (l ? { ...l, failed: true } : l));
      // kept with the chat: shown from the saved list from now on
      const kept = await loadRows();
      if (!failed && kept.some((r) => r.question === asked)) setLive(null);
    }
  };

  const remove = async (id) => {
    try {
      const res = await fetch(`/api/v1/chat/side-question/${id}`, { method: 'DELETE', headers: auth() });
      if (res.ok) setRows((list) => list.filter((r) => r.id !== id));
    } catch (_) { /* stays in the list */ }
  };

  // keys inside the panel: Escape closes it, Tab stays in it. Outside the panel nothing changes (it is not modal).
  const onKeyDown = (e) => {
    if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') return;
    e.stopPropagation();
    const items = focusableIn(panelRef.current);
    if (items.length === 0) return;
    const at = items.indexOf(document.activeElement);
    e.preventDefault();
    items[(at + (e.shiftKey ? -1 : 1) + items.length) % items.length].focus();
  };

  const empty = rows.length === 0 && !live;
  return (
    <>
      {pick && (
        <button
          ref={buttonRef}
          type="button"
          className={styles.askBtn}
          style={{ top: pick.top, left: pick.left }}
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => openWith(pick)}
        >
          <MessageCircleQuestion size={15} aria-hidden="true" />
          <span>{t('Ask about this')}</span>
        </button>
      )}
      {open && (
        <div ref={panelRef} className={styles.panel} role="dialog" aria-modal="false" aria-labelledby="side-question-title" onKeyDown={onKeyDown}>
          <div className={styles.head}>
            <MessageCircleQuestion size={16} aria-hidden="true" />
            <h2 id="side-question-title" className={styles.title}>{rows.length > 0 ? t('Side questions') : t('Side question')}</h2>
            <HelpButton topic="chat#side-question" label={t('Side question')} className={styles.closeBtn} />
            <button type="button" className={styles.closeBtn} onClick={close} title={t('Close')} aria-label={t('Close')}>
              <X size={16} aria-hidden="true" />
            </button>
          </div>
          <div className={styles.list} ref={listRef} role="log" aria-live="off" aria-label={t('Side questions')} tabIndex={0}>
            {empty && <p className={styles.hint}>{t('Select text in an answer or in a document. A small button then lets you ask about it.')}</p>}
            {rows.map((r) => <Exchange key={r.id} item={r} onDelete={() => remove(r.id)} />)}
            {live && <Exchange item={live} />}
          </div>
          <div className={styles.compose}>
            {quote && <blockquote className={styles.quote} dir="auto" aria-label={t('Selected text')}>{quote.text}</blockquote>}
            <div className={styles.inputRow}>
              <textarea
                ref={inputRef}
                className={styles.input}
                rows={2}
                maxLength={2000}
                dir="auto"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); ask(); } }}
                placeholder={quote ? t('Ask a short question about the selected text…') : t('Ask a short question on the side…')}
                aria-label={quote ? t('Ask a short question about the selected text…') : t('Ask a short question on the side…')}
              />
              {running ? (
                <button type="button" className={styles.sendBtn} onClick={() => abortRef.current && abortRef.current.abort()} title={t('Stop')} aria-label={t('Stop')}>
                  <Square size={15} aria-hidden="true" />
                </button>
              ) : (
                <button type="button" className={styles.sendBtn} onClick={ask} disabled={!question.trim()} title={t('Send')} aria-label={t('Send')}>
                  <Send size={15} aria-hidden="true" />
                </button>
              )}
            </div>
            <p className={styles.note}>
              {t('Answered on this computer from the selected text and the chat on screen. Your documents are not searched again, and the chat goes on.')}
              {keptChat ? ` ${t('Side questions are kept with this chat. With your next message, StarkLLM learns of them.')}` : ''}
            </p>
          </div>
        </div>
      )}
    </>
  );
}
