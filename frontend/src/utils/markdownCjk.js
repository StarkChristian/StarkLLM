// **bold** in Chinese and Japanese (2.7.0 rc6 §54, ja-01 showed "**月額75ポンド（£75.00）**は…" with its stars).
//
// CommonMark decides whether ** can open or close by the characters on both sides ("flanking"): a closing ** after
// punctuation must be followed by a space or punctuation. Chinese and Japanese put no spaces between words, so
// "（£75.00）**は" or "、**重要**です" never close or open, and the stars stay in the text. This is the known CJK problem
// of CommonMark (see the proposal behind markdown-it-cjk-friendly). The rule here is the small core of that idea,
// written for this app without a new dependency: a Chinese, Japanese or Korean character (with their punctuation such
// as 「」、。（）) next to the stars counts like a space for the side it is on. Latin text is not changed at all.
//
// It works on the parser's own state class, for the markdown-it instances it is given (not for every instance).

// Han, kana, Hangul, CJK punctuation and symbols, full-width forms
const CJK = /[⺀-⿟　-〿぀-ヿ㄀-ㄯ㄰-㆏ㆠ-ㇿ㈀-䶿一-鿿ꥠ-꥿가-퟿豈-﫿︰-﹏＀-￯]/;

export const isCjk = (code) => code > 0x2E7F && CJK.test(String.fromCharCode(code));

export function cjkEmphasis(md) {
  const { isWhiteSpace, isPunctChar, isMdAsciiPunct } = md.utils;
  const Base = md.inline.State;
  class CjkState extends Base {
    scanDelims(start, canSplitWord) {
      const res = super.scanDelims(start, canSplitWord);
      const lastChar = start > 0 ? this.src.charCodeAt(start - 1) : 0x20;
      const pos = start + res.length;
      const nextChar = pos < this.posMax ? this.src.charCodeAt(pos) : 0x20;
      const lastCjk = isCjk(lastChar);
      const nextCjk = isCjk(nextChar);
      if (!lastCjk && !nextCjk) return res; // no CJK next to the stars: markdown-it's own answer, unchanged
      const lastPunct = isMdAsciiPunct(lastChar) || isPunctChar(String.fromCharCode(lastChar));
      const nextPunct = isMdAsciiPunct(nextChar) || isPunctChar(String.fromCharCode(nextChar));
      const lastSpace = isWhiteSpace(lastChar);
      const nextSpace = isWhiteSpace(nextChar);
      // the CommonMark rule, with a CJK character on the other side counting like a space
      const leftFlanking = !nextSpace && (!nextPunct || lastSpace || lastPunct || lastCjk);
      const rightFlanking = !lastSpace && (!lastPunct || nextSpace || nextPunct || nextCjk);
      const canOpen = leftFlanking && (canSplitWord || !rightFlanking || lastPunct);
      const canClose = rightFlanking && (canSplitWord || !leftFlanking || nextPunct);
      return { can_open: canOpen, can_close: canClose, length: res.length };
    }
  }
  md.inline.State = CjkState;
  return md;
}
