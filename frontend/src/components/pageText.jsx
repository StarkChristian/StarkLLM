import React from 'react';
import styles from './WebTaskCard.module.css';

// Text that a web page wrote, shown in the cards of web tasks (WebTaskCard.jsx, AgentConfirmCard.jsx).
// Characters that cannot be seen or turn the direction are shown by their number: what the page wrote cannot look like
// something else
const ZWNJ = String.fromCharCode(0x200c); // belongs to Persian words
const HIDDEN = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu;
export const shown = (s) => String(s || '').replace(HIDDEN, (c) => (c === ZWNJ || c === String.fromCharCode(10) ? c : `[U+${c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')}]`));
// a text of the page, kept apart from the sentence around it
export const Page = ({ children }) => <bdi className={styles.pageText}>{shown(children)}</bdi>;
export const hostOf = (url) => { try { return new URL(url).hostname; } catch { return ''; } };
// a sentence with one text of the page in it ("StarkLLM wants to click “{label}” …")
export function Sentence({ text, mark, value }) {
  const [a, ...b] = String(text).split(mark);
  return <>{a}<Page>{value}</Page>{b.join(mark)}</>;
}
