import { useEffect, useState } from 'react';
import styles from './BrandMark.module.css';
import { SHINE_EVERY_MS, mayShine } from '../utils/brandMark.js';

/**
 * The StarkLLM mark: gold on the dark themes, violet on the light ones (--brand-mark in index.css), with a short
 * light across it every few seconds. The light runs only while the window is visible and never with
 * prefers-reduced-motion. Nothing moves between two runs.
 *
 * label: the name for screen readers; without it the mark is decoration.
 */
export default function BrandMark({ className = '', label = '', style }) {
  const [shining, setShining] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => { if (mayShine(document, window)) setShining(true); }, SHINE_EVERY_MS);
    return () => clearInterval(timer);
  }, []);

  return (
    <span
      className={`${styles.mark} ${className}`}
      style={style}
      {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })}
    >
      {shining && <span className={styles.light} onAnimationEnd={() => setShining(false)} />}
    </span>
  );
}
