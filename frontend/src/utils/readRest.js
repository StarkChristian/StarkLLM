// Talk mode reads the whole answer the chat shows (utils/speakable.js), never a shortened one. A long answer is read
// up to about FIRST_WORDS words; then the voice asks "Shall I read the rest?" and the panel offers "Read the rest",
// which goes on where it stopped. A rest of fewer than LEAST_REST words is read at once.

export const FIRST_WORDS = 120;   // about 45 to 60 seconds of speech
export const LEAST_REST = 30;

const CJK = /[\u3040-\u30ff\u3400-\u9fff]/gu;

/** How many words a text has ("412,00" is one); in Chinese and Japanese two signs count as one word. */
export function wordsOf(text) {
  const value = String(text || '');
  const signs = (value.match(CJK) || []).length;
  return Math.ceil(signs / 2) + (value.replace(CJK, ' ').match(/\S*[\p{L}\p{N}]\S*/gu) || []).length;
}

/**
 * The parts to read now, from part `from` of the answer on. all(n): the n-th part of the whole answer, as
 * utils/playParts.js partsOf gives it (it waits while that part is still being written). left(n): the words of the
 * answer from part n on, as far as it is written now, and whether more is still being written.
 * Returns { at, stop }: at(n) for playParts; once about `words` words were read and a longer rest is left, at() gives
 * nothing more and stop.at is the part where the rest begins (null when the answer was read to its end).
 */
export function firstPart(all, from, left, words = FIRST_WORDS, least = LEAST_REST) {
  const stop = { at: null };
  const asked = new Map();      // playParts and the first look ask for the same part: it is counted once
  let said = 0;
  const at = (n) => {
    if (!asked.has(n)) {
      asked.set(n, (async () => {
        const part = await all(from + n);
        if (part === undefined || stop.at != null) return undefined;
        if (said >= words) {
          const rest = left(from + n);
          if (rest.writing || rest.words > least) { stop.at = from + n; return undefined; }
        }
        said += wordsOf(part);
        return part;
      })());
    }
    return asked.get(n);
  };
  return { at, stop };
}
