// A button that explains itself: an icon alone does not say what it does, and the browser's own title text comes late,
// is small and cannot be reached by keyboard. Pointing at the button for a moment, reaching it with Tab or a long press
// with a finger shows its name, one simple sentence and the shortcut, in the colours of the chosen theme.
//
//   <HintButton name={t('Export chat')} text={t('Saves this chat …')} shortcut="Ctrl+F" beside className=… onClick=…>
//
// beside: the hint opens at the side with more room (buttons at the edge of the page); without it above the button.
// The name is also the button's accessible name; the sentence is its description while the hint is shown.
// A description the caller gives (aria-describedby) stays, and the sentence is added to it.
import React, { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import styles from './HoverHint.module.css';
import { hintPlace } from '../utils/hintPlace';

const WAIT = 150;       // pointing at the button; a hint that is open already moves on at once
const LINGER = 140;     // time to move the mouse from the button onto the hint
const PRESS = 500;      // a long press with a finger
let closeOpen = null;   // only one hint at a time
let byTab = false;      // the focus came with Tab, not with a click or from a dialog that closed
if (typeof document !== 'undefined') {
  document.addEventListener('keydown', (e) => { byTab = e.key === 'Tab'; }, true);
  document.addEventListener('pointerdown', () => { byTab = false; }, true);
}

function Bubble({ id, anchor, name, text, shortcut, beside, onEnter, onLeave }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const el = ref.current;
    const put = () => {
      const place = hintPlace(anchor.getBoundingClientRect(), { width: el.offsetWidth, height: el.offsetHeight }, { width: window.innerWidth, height: window.innerHeight }, beside);
      el.dataset.side = place.side;
      el.style.left = `${place.left}px`;
      el.style.top = `${place.top}px`;
      el.style.setProperty('--arrow', `${place.arrow}px`);
    };
    put();
    window.addEventListener('resize', put);
    return () => window.removeEventListener('resize', put);
  });
  // a click in the hint is not a click on what lies around the button (events of a portal go up the React tree)
  return createPortal(
    <div ref={ref} role="tooltip" className={styles.hint} onPointerEnter={onEnter} onPointerLeave={onLeave} onClick={(e) => e.stopPropagation()}>
      <div className={styles.name}><span>{name}</span>{shortcut && <kbd dir="ltr">{shortcut}</kbd>}</div>
      {text && <div id={id} className={styles.text}>{text}</div>}
    </div>, document.body);
}

// onPointerEnter and onFocus of the caller still run (the record button looks for the speech model with them)
export default function HintButton({ name, text, shortcut, beside = false, children, onClick, onPointerEnter, onFocus, ...rest }) {
  const id = useId();
  const [anchor, setAnchor] = useState(null);
  const timer = useRef(0);
  const used = useRef(false);      // clicked: quiet until the mouse has left
  const pressed = useRef(false);   // a long press showed the hint: lifting the finger is not a click

  const close = useCallback(() => { clearTimeout(timer.current); setAnchor(null); }, []);
  const show = (el) => {
    if (!el.isConnected || el.getAttribute('aria-expanded') === 'true') return;
    if (closeOpen && closeOpen !== close) closeOpen();
    closeOpen = close;
    setAnchor(el);
  };
  const later = (fn, ms) => { clearTimeout(timer.current); timer.current = setTimeout(fn, ms); };
  const leave = (e) => { if (e.pointerType !== 'touch') later(close, LINGER); };

  useEffect(() => () => { clearTimeout(timer.current); if (closeOpen === close) closeOpen = null; }, [close]);
  // the button opened its own menu (the "+" of the message box opens on pointing): the menu takes the place of the hint
  const expanded = rest['aria-expanded'] === true;
  useEffect(() => { if (expanded) close(); }, [expanded, close]);
  useEffect(() => {
    if (!anchor) return undefined;
    const key = (e) => {
      if (['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) return;
      if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); }
      close();
    };
    const down = (e) => { if (!anchor.contains(e.target)) close(); };
    const scroll = (e) => { if (e.target.contains && e.target.contains(anchor)) close(); };
    document.addEventListener('keydown', key, true);
    document.addEventListener('pointerdown', down, true);
    document.addEventListener('scroll', scroll, true);
    return () => {
      document.removeEventListener('keydown', key, true);
      document.removeEventListener('pointerdown', down, true);
      document.removeEventListener('scroll', scroll, true);
      if (closeOpen === close) closeOpen = null;
    };
  }, [anchor, close]);

  return (
    <button type="button" {...rest} aria-label={name}
      aria-describedby={[rest['aria-describedby'], anchor && text ? id : null].filter(Boolean).join(' ') || undefined}
      onPointerEnter={(e) => {
        if (onPointerEnter) onPointerEnter(e);
        if (e.pointerType === 'touch' || used.current) return;
        const el = e.currentTarget;
        later(() => show(el), closeOpen ? 0 : WAIT);
      }}
      onPointerLeave={(e) => { used.current = false; leave(e); }}
      onPointerDown={(e) => {
        pressed.current = false;
        if (e.pointerType !== 'touch') return;
        const el = e.currentTarget;
        later(() => { pressed.current = true; show(el); }, PRESS);
      }}
      onPointerUp={(e) => { if (e.pointerType === 'touch' && !pressed.current) clearTimeout(timer.current); }}
      onPointerCancel={() => { if (!pressed.current) clearTimeout(timer.current); }}
      onContextMenu={(e) => { if (pressed.current) e.preventDefault(); }}
      onFocus={(e) => { if (onFocus) onFocus(e); if (byTab) show(e.currentTarget); }}
      onBlur={close}
      onClick={(e) => {
        if (pressed.current && e.detail !== 0) { pressed.current = false; e.preventDefault(); e.stopPropagation(); return; }
        used.current = e.detail !== 0;
        close();
        if (onClick) onClick(e);
      }}>
      {children}
      {anchor && <Bubble id={id} anchor={anchor} name={name} text={text} shortcut={shortcut} beside={beside}
        onEnter={() => clearTimeout(timer.current)} onLeave={leave} />}
    </button>
  );
}
