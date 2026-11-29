import { useId } from 'react';
import { KNOT } from './knotGeometry.js';
import styles from './KnotSpinner.module.css';

const LOOP_S = 1.7;   // one lap of the light, seconds

// The light is one dash pattern (period 1000 along the closed curve). A piece of the over strand starts at s0 on the
// curve, and the short bright head is centred on the long tail: both are the same animation shifted in time. (A
// shift through var() inside @keyframes does not animate in Chromium, so the shift is a negative delay.)
const at = (shift) => ({ animationDuration: `${LOOP_S}s`, animationDelay: `${(((shift % 1000) + 1000) % 1000) / 1000 * LOOP_S - LOOP_S}s` });
const HEAD_SHIFT = (110 - 300) / 2;

/**
 * The StarkLLM mark F (trefoil band knot) as a loading indicator: a light runs along the band and passes under
 * at each crossing, like the band itself. Used where the app waits for the engine or a model.
 * With prefers-reduced-motion the knot stands still.
 *
 * label: when given, the spinner is a live status with that text for screen readers; without it, it is decoration
 * (the text next to it says what is happening).
 */
export default function KnotSpinner({ size = 32, label, className = '' }) {
  const cut = `knot-cut-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  const masked = `url(#${cut})`;
  const a11y = label ? { role: 'status', 'aria-label': label } : { 'aria-hidden': true };
  return (
    <span className={`${styles.knot} ${className}`} style={{ width: size, height: size }} {...a11y}>
      <svg viewBox="0 0 48 48" width={size} height={size} focusable="false" aria-hidden="true">
        <defs>
          <mask id={cut} maskUnits="userSpaceOnUse" x="0" y="0" width="48" height="48">
            <rect width="48" height="48" fill="#fff" />
            {KNOT.cuts.map((d) => <path key={d} d={d} fill="none" stroke="#000" strokeWidth={KNOT.cutWidth} />)}
          </mask>
        </defs>
        <g className={styles.track} strokeWidth={KNOT.width}>
          <path d={KNOT.full} mask={masked} />
          {KNOT.overs.map((o) => <path key={o.d} d={o.d} />)}
        </g>
        <g className={styles.run} strokeWidth={KNOT.width}>
          <path d={KNOT.full} pathLength="1000" mask={masked} className={styles.tail} style={at(0)} />
          <path d={KNOT.full} pathLength="1000" mask={masked} className={styles.head} style={at(HEAD_SHIFT)} />
          {KNOT.overs.map((o) => (
            <g key={o.d}>
              <path d={o.d} pathLength={o.len} className={styles.tail} style={at(o.s0)} />
              <path d={o.d} pathLength={o.len} className={styles.head} style={at(o.s0 + HEAD_SHIFT)} />
            </g>
          ))}
        </g>
      </svg>
    </span>
  );
}
