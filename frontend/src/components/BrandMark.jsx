import { useEffect, useState } from 'react';
import styles from './BrandMark.module.css';
import { nextShine, mayShine } from '../utils/brandMark.js';

/**
 * The StarkLLM mark: gold on the dark themes, violet on the light ones (--brand-mark in index.css). Now and then a
 * light runs across it and a small star flashes on its upper edge. Only while the window is visible and never with
 * prefers-reduced-motion; nothing moves between two runs.
 *
 * label: the name for screen readers; without it the mark is decoration.
 */
export default function BrandMark({ className = '', label = '', style }) {
  const [shining, setShining] = useState(false);

  useEffect(() => {
    let timer;
    const plan = () => {
      timer = setTimeout(() => {
        if (mayShine(document, window)) setShining(true);
        plan();
      }, nextShine());
    };
    plan();
    return () => clearTimeout(timer);
  }, []);

  return (
    <span
      className={`${styles.mark} ${className}`}
      style={style}
      {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })}
    >
      {shining && (
        <>
          <span className={styles.light} />
          {/* the star ends last and takes both away */}
          <span className={styles.star} onAnimationEnd={() => setShining(false)} />
        </>
      )}
    </span>
  );
}
