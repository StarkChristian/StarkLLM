// The dots at the side of the chat (issue #711, sample A of design/chat-dots-2026 with the list of sample C): one per
// question. Pointing at one swells it and its neighbours and shows the question with the start of the answer; a click
// goes there. A small button above them opens all questions in a list with a search (QuestionList.jsx); in a narrow
// window only that button is left, so nothing ever covers the text. What is shown where: utils/chatDots.js.
import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronDown, ChevronUp, List, Pin } from 'lucide-react';
import styles from './ChatDots.module.css';
import QuestionList from './QuestionList';
import HintButton from './HoverHint';
import { t } from '../i18n';
import { count } from '../utils/locale';
import { pageDirection, textDirection } from '../utils/bidi';
import { lessMotion, messageElement } from '../utils/chatScroll';
import { messageTime } from '../utils/messageTime';
import {
  DOT_STEP, MIN_QUESTIONS, MIN_SPACE, dotForKey, dotScale, dotsThatFit, firstAround, firstShowing, isPinnedQuestion, keepFirst, previewText,
  questionAt, questionsOf,
} from '../utils/chatDots';

const READ_LINE = 90;       // a question this far below the top edge is the one the reader is at
const LIST_BUTTON = 40;     // the button above the dots, with its space
const CLOSE_MS = 220;       // time to move the pointer from a dot into the small window
const RELEASE = ['wheel', 'touchmove', 'pointerdown', 'keydown'];
const directionOfText = (text) => textDirection(text, pageDirection()) || pageDirection();

function Preview({ item, at, messages, pinned, isGenerating, touch, place, onGo, onEnter, onLeave }) {
  const ref = useRef(null);
  const msg = messages[item.index];
  const question = previewText(msg);
  const last = item.answer < 0 || item.answer === messages.length - 1;
  const answer = previewText(messages[item.answer]) || (last && isGenerating ? t('StarkLLM is writing the answer…') : '');
  const when = messageTime(msg);
  // beside its dot, inside the conversation; the arrow points at the dot
  useLayoutEffect(() => {
    const el = ref.current;
    const top = Math.max(10, Math.min(place - 40, el.parentElement.clientHeight - el.offsetHeight - 10));
    el.style.top = `${top}px`;
    el.style.setProperty('--arrow', `${Math.max(16, Math.min(place - top, el.offsetHeight - 16))}px`);
  }, [place, question, answer]);
  return (
    <div ref={ref} id="chat-dot-preview" role="tooltip" data-dots className={styles.preview} onClick={onGo} onPointerEnter={onEnter} onPointerLeave={onLeave}>
      <div className={styles.head}>
        <span>{t('Question {i} of {n}', at)}</span>
        {when.day && <span>{when.shortDay} <bdi>{when.time}</bdi></span>}
        {pinned && <span className={styles.pin}><Pin size={12} aria-hidden="true" /> {t('Pinned')}</span>}
      </div>
      <div className={styles.question} dir={directionOfText(question)}>{question}</div>
      {answer && <div className={styles.answer} dir={directionOfText(answer)}>{answer}</div>}
      {touch && <div className={styles.again}>{t('Tap again to go there')}</div>}
    </div>
  );
}

// the conversation has one child for each message, in their order (ChatArea.jsx); the message itself is inside it
const rowOf = (box, item) => { const row = box.children[item.index]; return row ? row.firstElementChild || row : null; };

// the height for the dots, whether the space beside the text is too small for them, and the app's bar if it is shown
function measure(box, questions) {
  const row = rowOf(box, questions[0]);
  const outer = box.getBoundingClientRect();
  const inner = row ? row.getBoundingClientRect() : outer;
  const free = pageDirection() === 'rtl' ? outer.right - inner.right : inner.left - outer.left;
  const bar = document.querySelector('.app-topbar');
  return { height: box.clientHeight, folded: free < MIN_SPACE, bar: bar && bar.getClientRects().length ? bar : null };
}

const Dots = React.memo(function Dots({ questions, messagesRef, pins, box, goTo, isGenerating, buttons }) {
  const total = questions.length;
  const [space, setSpace] = useState(null);
  const [current, setCurrent] = useState(total - 1);
  const [first, setFirst] = useState(0);
  const [hot, setHot] = useState(null);             // { index, at, touch }: the dot that is pointed at or has the focus
  const [listOpen, setListOpen] = useState(false);
  const held = useRef(null);                        // the question one went to, until the reader scrolls
  const timer = useRef(0);
  const dots = useRef(null);
  const focusOn = useRef(-1);
  const pointer = useRef('mouse');
  const wheel = useRef(0);

  useEffect(() => {
    if (!box) return undefined;
    const look = () => setSpace((old) => {
      const now = measure(box, questions);
      return old && old.height === now.height && old.folded === now.folded && old.bar === now.bar ? old : now;
    });
    look();
    const seen = new ResizeObserver(look);
    seen.observe(box);
    return () => seen.disconnect();
  }, [box, questions]);

  const fit = space ? dotsThatFit(space.height - 24 - LIST_BUTTON, total) : 0;

  // where the reader is: looked at once per drawn frame while the conversation moves, with a few comparisons
  useEffect(() => {
    if (!box) return undefined;
    let frame = 0;
    const look = () => {
      frame = 0;
      const kept = held.current ? questions.findIndex((q) => q.key === held.current) : -1;
      if (kept >= 0) { setCurrent(kept); return; }
      if (box.scrollHeight - box.clientHeight - box.scrollTop <= 4) { setCurrent(questions.length - 1); return; }
      const line = box.getBoundingClientRect().top + READ_LINE;
      const topOf = (k) => { const row = rowOf(box, questions[k]); return row ? row.getBoundingClientRect().top : Infinity; };
      setCurrent(questionAt(questions.length, topOf, line));
    };
    const later = () => { if (!frame) frame = requestAnimationFrame(look); };
    const release = () => { held.current = null; };
    later();
    box.addEventListener('scroll', later, { passive: true });
    RELEASE.forEach((e) => document.addEventListener(e, release, { passive: true, capture: true }));
    return () => {
      cancelAnimationFrame(frame);
      box.removeEventListener('scroll', later);
      RELEASE.forEach((e) => document.removeEventListener(e, release, { capture: true }));
    };
  }, [box, questions]);

  const stay = useCallback(() => clearTimeout(timer.current), []);
  const leave = useCallback(() => { clearTimeout(timer.current); timer.current = setTimeout(() => setHot(null), CLOSE_MS); }, []);

  // the dots follow the reader, but stand still under the pointer
  const pointedAt = hot !== null;
  useEffect(() => { if (!pointedAt) setFirst(firstAround(current, fit, total)); }, [current, fit, total, pointedAt]);
  // a dot that is gone under the pointer (the wheel moved the dots) tells nobody that the pointer left
  useEffect(() => {
    if (!pointedAt) return undefined;
    const over = (e) => {
      const onDot = dots.current && dots.current.contains(document.activeElement) && document.activeElement.matches(':focus-visible');
      if (!onDot && !e.target.closest('[data-dots]')) leave();
    };
    document.addEventListener('pointerover', over);
    return () => document.removeEventListener('pointerover', over);
  }, [pointedAt, leave]);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => {
    if (focusOn.current < 0) return;
    const el = dots.current && dots.current.querySelector(`[data-dot="${focusOn.current}"]`);
    focusOn.current = -1;
    if (el) el.focus({ preventScroll: true });
  });

  const closeList = useCallback(() => setListOpen(false), []);
  const go = useCallback((item, byKeyboard) => {
    clearTimeout(timer.current);
    setHot(null);
    setListOpen(false);
    // a moment later: the list that closes first gives the focus back to its button (useDialog.js)
    setTimeout(() => {
      held.current = item.key;
      if (!goTo(item.key)) return;
      const el = messageElement(box, item.key);
      setCurrent(questions.indexOf(item));
      el.classList.add(styles.arrived);
      setTimeout(() => el.classList.remove(styles.arrived), 1600);
      if (byKeyboard) { el.tabIndex = -1; el.focus({ preventScroll: true }); }
    }, 30);
  }, [box, goTo, questions]);

  if (!space) return null;

  const label = t('Questions in this chat');
  const folded = space.folded || fit < 1;
  const now = Math.min(current, total - 1);
  const listButton = (className) => (
    <HintButton beside data-question-list className={`${styles.listButton} ${className}`} onClick={() => { setHot(null); setListOpen((o) => !o); }}
      name={label} text={t('Shows all your questions. Choose one to jump to it.')} aria-haspopup="dialog" aria-expanded={listOpen}><List size={folded ? 18 : 16} aria-hidden="true" /></HintButton>
  );
  const list = listOpen && (
    <QuestionList questions={questions} messages={messagesRef.current} pins={pins} current={questions[now].key} fromEnd={folded} onPick={go} onClose={closeList} />
  );
  if (folded) {
    const place = space.bar || buttons;
    return <>{place && createPortal(listButton(`${styles.folded} ${space.bar ? styles.inBar : ''}`), place)}{list}</>;
  }

  const from = keepFirst(first, fit, total);
  const cut = fit < total;
  const hotIndex = hot && hot.index < total ? hot.index : -1;
  const wave = !lessMotion();
  const drawn = (index) => index >= from && index < from + fit;
  const tabStop = drawn(hotIndex) ? hotIndex : drawn(now) ? now : from;
  const pointAt = (e) => {
    if (e.pointerType === 'touch') return;
    const y = (e.clientY - dots.current.getBoundingClientRect().top) / DOT_STEP;
    const index = from + Math.floor(y);
    if (!drawn(index)) return;
    stay();
    setHot({ index, at: from + y - 0.5 });
  };
  // hot without a dot: the dots stand still while the reader looks for one
  const scroll = (by) => { stay(); setHot({ index: -1 }); setFirst((f) => keepFirst(f + by, fit, total)); };
  const turn = (e) => {
    wheel.current += e.deltaMode === 1 ? e.deltaY * DOT_STEP : e.deltaY;
    const steps = Math.trunc(wheel.current / DOT_STEP);
    if (!steps) return;
    wheel.current -= steps * DOT_STEP;
    scroll(steps);
  };
  const keys = (e) => {
    if (e.key === 'Escape' && hotIndex >= 0) { e.stopPropagation(); stay(); setHot(null); return; }
    const on = e.target.closest('[data-dot]');
    const to = on ? dotForKey(e.key, Number(on.dataset.dot), total) : null;
    if (to === null) return;
    e.preventDefault();
    stay();
    focusOn.current = to;
    setFirst(firstShowing(from, to, fit, total));
    setHot({ index: to, at: to });
  };
  const press = (index, e) => {
    const byKeyboard = e.detail === 0;
    // a finger cannot point: the first tap shows the small window, the second goes there
    if (!byKeyboard && pointer.current === 'touch' && hotIndex !== index) { stay(); setHot({ index, at: index, touch: true }); return; }
    go(questions[index], byKeyboard);
  };
  const more = (n, name, Icon, by) => (
    <button type="button" tabIndex={-1} className={styles.more} disabled={!n} onClick={() => scroll(by)} title={name} aria-label={name}>
      <Icon size={12} aria-hidden="true" />{count(n)}
    </button>
  );
  const below = total - from - fit;
  const rows = LIST_BUTTON + (fit + (cut ? 2 : 0)) * DOT_STEP;
  const firstTop = (space.height - rows) / 2 + LIST_BUTTON + (cut ? DOT_STEP : 0);
  const hotItem = drawn(hotIndex) ? questions[hotIndex] : null;

  return (
    <>
      <nav data-dots className={styles.strip} aria-label={label} onKeyDown={keys} onWheel={turn} onPointerLeave={leave} onPointerDown={(e) => { pointer.current = e.pointerType; }}>
        {listButton('')}
        {cut && more(from, t('Earlier questions: {count}', { count: from }), ChevronUp, 2 - fit)}
        <ul className={styles.dots} ref={dots} onPointerMove={pointAt}>
          {questions.slice(from, from + fit).map((item, k) => {
            const index = from + k;
            const pinned = isPinnedQuestion(item, pins);
            const size = dotScale({ index, hot: hotIndex, at: hot ? hot.at : -1, current: index === now, pinned, wave, first: from, fit, total });
            const name = `${t('Question {i} of {n}', { i: index + 1, n: total })}. ${previewText(messagesRef.current[item.index], 120)}`;
            return (
              <li key={item.key}>
                <button type="button" data-dot={index} tabIndex={index === tabStop ? 0 : -1}
                  className={`${styles.dot} ${pinned ? styles.pinned : ''} ${index === hotIndex ? styles.hot : ''}`}
                  aria-label={pinned ? `${name}. ${t('Pinned')}` : name} aria-current={index === now ? 'true' : undefined}
                  aria-describedby={index === hotIndex ? 'chat-dot-preview' : undefined} onClick={(e) => press(index, e)} onBlur={leave}
                  onFocus={(e) => { if (e.target.matches(':focus-visible') && hotIndex !== index) { stay(); setHot({ index, at: index }); } }}>
                  <span style={{ '--dot': size.toFixed(2) }} />
                </button>
              </li>
            );
          })}
        </ul>
        {cut && more(below, t('Later questions: {count}', { count: below }), ChevronDown, fit - 2)}
      </nav>
      {hotItem && !listOpen && (
        <Preview item={hotItem} at={{ i: hotIndex + 1, n: total }} messages={messagesRef.current} pinned={isPinnedQuestion(hotItem, pins)}
          isGenerating={isGenerating} touch={hot.touch} place={firstTop + (hotIndex - from + 0.5) * DOT_STEP}
          onGo={() => go(hotItem, false)} onEnter={stay} onLeave={leave} />
      )}
      {list}
    </>
  );
});

// messages is another list for every word of a growing answer. The dots get only what changes when a question, an
// answer or a pin is new, so they cost nothing while one types or an answer is written.
export default function ChatDots({ messages, headings, pinned, box, goTo, isGenerating, buttons }) {
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const questions = useRef([]);
  questions.current = questionsOf(messages, headings, questions.current);
  const pins = useMemo(() => new Set(((pinned && pinned.messages) || []).map((m) => m.id)), [pinned]);
  if (questions.current.length < MIN_QUESTIONS) return null;
  return <Dots questions={questions.current} messagesRef={messagesRef} pins={pins} box={box} goTo={goTo} isGenerating={isGenerating} buttons={buttons} />;
}
