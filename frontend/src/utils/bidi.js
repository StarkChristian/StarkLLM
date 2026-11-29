// Mixed directions (§53): in the Arabic and Persian UI a file name, a sender, an ID, a path, a model name, an e-mail
// address or an amount is a left-to-right island in right-to-left text. Without isolation the browser's bidi
// algorithm moves its neutral ends: "01-ornek-elektrik-faturasi.png · Elif Yıldız" was shown as
// "ornek-elektrik-faturasi.png · Elif Yıldız-01", "A.S." as ".A.S", "tax-…-09" as "tax--09".
//
//  * In JSX such a value goes into <bdi> (or an element with dir="auto"): it takes its own direction and does not
//    mix with the text around it.
//  * In a string (a t() placeholder, a title attribute, a joined line) it is wrapped in FIRST STRONG ISOLATE ...
//    POP DIRECTIONAL ISOLATE, the plain-text form of <bdi>: invisible, and harmless in left-to-right text.
//  * Text of a document (the source viewer, the passages of an answer) is not the UI: every paragraph takes the
//    direction of its own first letters (dir="auto" with unicode-bidi: plaintext), so an English letter stays
//    left to right in the Arabic UI and an Arabic letter right to left in the English UI.
// Pure, no React: node tests it (tests/bidi.test.mjs).

export const FSI = '⁨';
export const PDI = '⁩';

const ISOLATED = /^⁨[\s\S]*⁩$/;

/** "Elif Yıldız" -> FSI + "Elif Yıldız" + PDI; empty stays empty, an isolated text is not wrapped twice. */
export function isolate(value) {
  if (value === null || value === undefined) return '';
  const s = String(value);
  if (!s || ISOLATED.test(s)) return s;
  return `${FSI}${s}${PDI}`;
}

/** The parts of a line, each isolated, joined: joinIsolated(['a.png', 'Elif'], ' · '). Empty parts are left out. */
export function joinIsolated(parts, separator = ' · ') {
  return (parts || []).filter((p) => p !== null && p !== undefined && String(p) !== '').map(isolate).join(separator);
}
