// Find in this chat (Ctrl+F): a small bar over the conversation, with the number of hits, next and previous. The app
// loads a whole chat at once, so every message is searched; an answer that is being written is searched as it grows.
// The hits are coloured with the CSS highlights of Chromium: nothing in the messages changes.
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, X } from 'lucide-react';
import styles from './ChatFind.module.css';
import { t } from '../i18n';
import { inputDirection } from '../utils/bidi';
import { findInConversation, firstHit, isFindKey } from '../utils/chatFind';
import { scrollToElement } from '../utils/chatScroll';

const paint = (name, ranges) => {
  if (!globalThis.CSS || !CSS.highlights) return;
  if (ranges.length) CSS.highlights.set(name, new Highlight(...ranges));
  else CSS.highlights.delete(name);
};

// follow: hooks/useChatFollow.js; open, onOpen, onClose: the bar is shown by Ctrl+F or by the button of the chat
export default function ChatFind({ follow, messages, chatId, open, onOpen, onClose }) {
  const { box, hold } = follow;
  const [query, setQuery] = useState('');
  const [found, setFound] = useState({ count: 0, now: -1 });
  const hits = useRef([]);
  const seen = useRef(new WeakMap());
  const input = useRef(null);
  const before = useRef(null); // where the keyboard was: it goes back there

  const show = useCallback((k) => {
    const range = hits.current[k];
    setFound({ count: hits.current.length, now: range ? k : -1 });
    paint('chat-find-now', range ? [range] : []);
    if (!range || !box) return;
    const folded = range.startContainer.parentElement.closest('details:not([open])');
    if (folded) folded.open = true;
    const at = range.getBoundingClientRect(), view = box.getBoundingClientRect();
    if (at.top < view.top + 70 || at.bottom > view.bottom - 20) scrollToElement(box, range, { center: true });
    hold(); // an answer that grows does not pull the hit away
  }, [box, hold]);

  const search = useCallback((words) => {
    hits.current = box && words.trim() ? findInConversation(box, words, seen.current) : [];
    paint('chat-find', hits.current);
  }, [box]);

  const type = (words) => {
    setQuery(words);
    search(words);
    show(box ? firstHit(hits.current.map((r) => r.getBoundingClientRect().top), box.getBoundingClientRect().top) : -1);
  };
  const step = (by) => { const n = hits.current.length; if (n) show((found.now + by + n) % n); };

  const close = useCallback(() => {
    onClose();
    const back = before.current;
    if (back && back.isConnected && back !== document.body) back.focus({ preventScroll: true });
    else if (box) box.focus({ preventScroll: true });
  }, [box, onClose]);

  useEffect(() => {
    const onKey = (e) => {
      if (!isFindKey(e) || document.querySelector('[aria-modal="true"]')) return;
      e.preventDefault();
      if (open && input.current) { input.current.focus(); input.current.select(); } else onOpen();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onOpen]);

  useEffect(() => {
    if (!open) return undefined;
    before.current = document.activeElement;
    input.current.focus();
    input.current.select();
    return () => { paint('chat-find', []); paint('chat-find-now', []); hits.current = []; };
  }, [open]);

  // new text in the chat, another chat, the bar opened again with its old words: the hits are looked up again
  // before the page is painted, so the colours do not blink while an answer grows
  useLayoutEffect(() => {
    if (!open) return;
    search(query);
    const count = hits.current.length;
    const now = count ? Math.min(Math.max(found.now, 0), count - 1) : -1;
    paint('chat-find-now', now >= 0 ? [hits.current[now]] : []);
    if (count !== found.count || now !== found.now) setFound({ count, now });
  }, [open, messages, chatId, search]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!open) return null;
  const onKeyDown = (e) => {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return; // a word is being chosen (Japanese, Chinese)
    if (e.key === 'Enter') { e.preventDefault(); step(e.shiftKey ? -1 : 1); }
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
  };
  const words = query.trim();
  return (
    <div className={styles.bar} role="search" aria-label={t('Find in this chat')} onKeyDown={(e) => { if (e.key === 'Escape') onKeyDown(e); }}>
      <input ref={input} className={styles.input} type="text" value={query} dir={inputDirection(query)} spellCheck={false}
        placeholder={t('Find in this chat')} aria-label={t('Find in this chat')} onChange={(e) => type(e.target.value)} onKeyDown={onKeyDown} />
      <span className={styles.count} role="status">
        {!words ? '' : found.count ? t('{now} of {count}', { now: found.now + 1, count: found.count }) : t('No matches')}
      </span>
      <button type="button" className={styles.button} onClick={() => step(-1)} disabled={!found.count} title={t('Previous match')} aria-label={t('Previous match')}><ChevronUp size={18} aria-hidden="true" /></button>
      <button type="button" className={styles.button} onClick={() => step(1)} disabled={!found.count} title={t('Next match')} aria-label={t('Next match')}><ChevronDown size={18} aria-hidden="true" /></button>
      <button type="button" className={styles.button} onClick={close} title={t('Close')} aria-label={t('Close')}><X size={18} aria-hidden="true" /></button>
    </div>
  );
}
