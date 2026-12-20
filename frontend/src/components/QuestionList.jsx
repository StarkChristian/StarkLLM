// All questions of the chat in a list with a search field (ChatDots.jsx): for a very long chat, and instead of the dots
// in a narrow window. The search reads the whole question and the whole answer.
import React, { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react';
import { Pin, Search, X } from 'lucide-react';
import styles from './ChatDots.module.css';
import { t } from '../i18n';
import { count } from '../utils/locale';
import { pageDirection, textDirection } from '../utils/bidi';
import { findQuestions, foundLine, isPinnedQuestion, previewText } from '../utils/chatDots';
import { messageTime } from '../utils/messageTime';
import { useDialog } from '../hooks/useDialog';

const directionOfText = (text) => textDirection(text, pageDirection()) || pageDirection();

function Line({ msg, query, className }) {
  const parts = query ? foundLine(msg, query) : [{ text: previewText(msg, 160), hit: false }];
  const text = parts.map((p) => p.text).join('');
  if (!text) return null;
  return <span className={className} dir={directionOfText(text)}>{parts.map((p, i) => (p.hit ? <mark key={i}>{p.text}</mark> : p.text))}</span>;
}

const Rows = React.memo(function Rows({ found, messages, pins, current, query, onPick }) {
  let day = null;
  return found.map((item) => {
    const msg = messages[item.index];
    const at = messageTime(msg);
    const newDay = at.day !== day;
    day = at.day;
    const pinned = isPinnedQuestion(item, pins);
    return (
      <React.Fragment key={item.key}>
        {newDay && at.day && <h3 className={styles.day}>{at.longDay}</h3>}
        <button type="button" className={`${styles.row} ${pinned ? styles.pinned : ''}`}
          aria-current={item.key === current ? 'true' : undefined} onClick={(e) => onPick(item, e.detail === 0)}>
          <Line msg={msg} query={query} className={styles.question} />
          <Line msg={messages[item.answer]} query={query} className={styles.answer} />
          {pinned && <><Pin size={12} aria-hidden="true" /><span className="sr-only">{t('Pinned')}</span></>}
        </button>
      </React.Fragment>
    );
  });
});

export default function QuestionList({ questions, messages, pins, current, fromEnd, onPick, onClose }) {
  const ref = useRef(null);
  const rows = useRef(null);
  const [query, setQuery] = useState('');
  const late = useDeferredValue(query);
  const found = useMemo(() => findQuestions(questions, messages, late), [questions, messages, late]);
  useDialog(ref, { onClose });

  // the list opens at the question the reader is at
  useEffect(() => {
    const row = rows.current && rows.current.querySelector('[aria-current]');
    if (!row) return undefined;
    let frame = 0;
    // right below the day; again in the next pictures: rows out of sight have a guessed height until they were drawn
    const show = (more) => {
      if (!rows.current) return;
      rows.current.scrollTop = row.offsetTop - rows.current.firstElementChild.offsetHeight;
      if (more) frame = requestAnimationFrame(() => show(more - 1));
    };
    show(3);
    return () => cancelAnimationFrame(frame);
  }, []);
  useEffect(() => {
    const outside = (e) => { if (ref.current && !ref.current.contains(e.target) && !e.target.closest('[data-question-list]')) onClose(); };
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, [onClose]);

  const move = (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const all = [ref.current.querySelector('input'), ...rows.current.querySelectorAll('button')];
    const next = all[all.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1)];
    if (next) { e.preventDefault(); next.focus(); }
  };

  return (
    <div ref={ref} className={`${styles.panel} ${fromEnd ? styles.fromEnd : ''}`} role="dialog" aria-labelledby="chat-questions-title" onKeyDown={move}>
      <div className={styles.panelHead}>
        <h2 id="chat-questions-title">{t('Questions in this chat')} <span>({count(questions.length)})</span></h2>
        <button type="button" className={styles.close} onClick={onClose} title={t('Close')} aria-label={t('Close')}><X size={17} aria-hidden="true" /></button>
      </div>
      <div className={styles.search}>
        <Search size={15} aria-hidden="true" />
        <input type="search" data-autofocus value={query} onChange={(e) => setQuery(e.target.value)} dir={query ? directionOfText(query) : undefined}
          placeholder={t('Search questions and answers')} aria-label={t('Search questions and answers')} />
      </div>
      <div className="sr-only" role="status">{late.trim() ? t('Found: {count}', { count: found.length }) : ''}</div>
      <div className={styles.rows} ref={rows}>
        <Rows found={found} messages={messages} pins={pins} current={current} query={late.trim()} onPick={onPick} />
        {!found.length && <p className={styles.none}>{t('No question found')}</p>}
      </div>
    </div>
  );
}
