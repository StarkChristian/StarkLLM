// The guided tour (2.8.1): eight short spotlight steps after the first-start system check, and again from the help
// centre. Each step lights up the part of the window it explains (data-tour="..."); when that part is not on the
// page, the step is shown in the middle. Keyboard: the focus stays in the card, Escape skips, the arrow keys go
// back and forth (mirrored in Arabic and Persian). Steps and storage: utils/tour.js.
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import DialogBox from './DialogBox';
import styles from './GuidedTour.module.css';
import { t } from '../i18n';
import { TOUR_STEPS, tourStep, cardPosition } from '../utils/tour';

function stepText(id) {
  switch (id) {
    case 'chat': return [t('Chat with your documents'), t('Ask a question in your own words. StarkLLM answers from your documents, here on this computer, and shows where each answer comes from.')];
    case 'documents': return [t('Add documents'), t('Add letters, scans, photos or PDFs: with Add a letter or document on the Dashboard, with + in the chat, or by dropping files on the window. They are read on this computer.')];
    case 'workspaces': return [t('Workspaces'), t('A workspace keeps the documents and chats of one topic together, for example taxes or the flat. Switch workspaces or create a new one in the sidebar.')];
    case 'privacy': return [t('The privacy switch'), t('Connected, Offline or Confidential: you decide what may leave this computer. Offline sends nothing to the internet. Confidential also stops tasks in project folders and copying to the clipboard.')];
    case 'inbox': return [t('Deadlines and inbox'), t('The Inbox gathers the letters StarkLLM has read, with sender, dates and amounts. Deadlines found in them are listed there and on the Dashboard, so none is missed.')];
    case 'web-tasks': return [t('Web tasks'), t('In the desktop app, StarkLLM can do a task on websites for you in its own browser window. It asks before any click that buys, books, pays, sends or deletes, and you can take over at any time.')];
    case 'phone': return [t('Your phone'), t('Pair the StarkLLM app for Android in Settings > Phone. Then you can ask about your documents and send photos of letters from your phone, encrypted to this computer.')];
    default: return [t('Settings and themes'), t('Settings has everything else: themes, language, privacy and backups. Help is always one click away: the ? button on every page, or F1.')];
  }
}

// the element a step lights up, when it is visible in the window
function findTarget(name) {
  const el = document.querySelector(`[data-tour="${name}"]`);
  if (!el || !el.getClientRects().length) return null;
  const r = el.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) return null;
  return el;
}

export default function GuidedTour({ onClose }) {
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState(null);
  const [pos, setPos] = useState(null);
  const cardRef = useRef(null);
  const nextRef = useRef(null);
  const step = TOUR_STEPS[index];
  const total = TOUR_STEPS.length;
  const last = index === total - 1;
  const [title, text] = stepText(step.id);

  const measure = useCallback(() => {
    const el = findTarget(step.target);
    if (el) el.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
    const r = el ? el.getBoundingClientRect() : null;
    const box = r ? { left: r.left, top: r.top, width: r.width, height: r.height, right: r.right, bottom: r.bottom } : null;
    setRect(box);
    const card = cardRef.current?.getBoundingClientRect() || { width: 360, height: 220 };
    const pad = 6;
    const lit = box && { left: box.left - pad, top: box.top - pad, width: box.width + 2 * pad, height: box.height + 2 * pad, right: box.right + pad, bottom: box.bottom + pad };
    setPos(cardPosition(lit, { width: card.width, height: card.height }, { width: window.innerWidth, height: window.innerHeight }));
  }, [step.target]);

  useLayoutEffect(() => { measure(); }, [measure, index]);
  useEffect(() => {
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);
    return () => { window.removeEventListener('resize', measure); window.removeEventListener('scroll', measure, true); };
  }, [measure]);
  // the focus stays on the forward button from step to step (Back disappears on the first step); a moment later, so
  // the help centre that started the tour has given its focus back first (useDialog does that after it closed)
  useEffect(() => {
    const timer = setTimeout(() => nextRef.current?.focus({ preventScroll: true }), 40);
    return () => clearTimeout(timer);
  }, [index]);

  const go = (direction) => setIndex((i) => tourStep(i, total, direction));
  const onKeyDown = (e) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    if (e.target.closest?.('input, textarea')) return;
    const rtl = document.documentElement.dir === 'rtl';
    const forward = (e.key === 'ArrowRight') !== rtl;
    e.preventDefault();
    if (forward && !last) go(1);
    if (!forward) go(-1);
  };

  const pad = 6;
  return (
    <div className={styles.layer}>
      {/* the dark veil with a hole where the step's element is (no hole: the whole window is veiled) */}
      <div className={`${styles.veil} ${rect ? styles.veilClear : ''}`} aria-hidden="true" />
      {rect && (
        <div className={styles.spot} aria-hidden="true"
          style={{ left: rect.left - pad, top: rect.top - pad, width: rect.width + 2 * pad, height: rect.height + 2 * pad }} />
      )}
      <DialogBox innerRef={cardRef} className={styles.card} onClose={() => onClose('skip')} labelledBy="tour-title"
        aria-describedby="tour-text" onKeyDown={onKeyDown}
        style={pos ? { left: pos.left, top: pos.top } : { left: 8, top: 8, opacity: 0 }}>
        <div className={styles.cardHead}>
          <span className={styles.count} aria-live="polite">{t('Step {n} of {total}', { n: index + 1, total })}</span>
          <button type="button" className={styles.close} onClick={() => onClose('skip')} title={t('Skip')} aria-label={t('Skip')}>
            <X size={16} aria-hidden="true" />
          </button>
        </div>
        <h2 id="tour-title" className={styles.title}>{title}</h2>
        <p id="tour-text" className={styles.text}>{text}</p>
        <div className={styles.dots} aria-hidden="true">
          {TOUR_STEPS.map((s, i) => <span key={s.id} className={`${styles.dot} ${i === index ? styles.dotActive : ''}`} />)}
        </div>
        <div className={styles.buttons}>
          <button type="button" className="btn-secondary" onClick={() => onClose('skip')}>{t('Skip')}</button>
          <span className={styles.grow} />
          {index > 0 && <button type="button" className="btn-secondary" onClick={() => go(-1)}>{t('Back')}</button>}
          {last
            ? <button type="button" ref={nextRef} className="btn-primary" data-autofocus onClick={() => onClose('done')}>{t('Done')}</button>
            : <button type="button" ref={nextRef} className="btn-primary" data-autofocus onClick={() => go(1)}>{t('Next')}</button>}
        </div>
        <button type="button" className={styles.link} onClick={() => onClose('never')}>{t("Don't show again")}</button>
      </DialogBox>
    </div>
  );
}
