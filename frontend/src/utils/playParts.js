import { speechParts, spokenText } from './speech.js';

// Reads a text part by part: while one part is heard, the next one is made, so the first sound does not wait for the
// whole text. partAt(n) gives the n-th part (undefined after the last one), make(text, signal) its sound as a blob,
// play(blob, signal) ends when it was heard. True when the text was read to its end, false when the user stopped it.
export async function playParts(partAt, make, play, signal) {
  const ahead = (n) => {
    const made = (async () => {
      const text = await partAt(n);
      return text === undefined || signal.aborted ? null : make(text, signal);
    })();
    made.catch(() => {});        // an error is told when it is the turn of this part
    return made;
  };
  try {
    let next = ahead(0);
    for (let n = 0; ; n += 1) {
      const sound = await next;
      if (signal.aborted) return false;
      if (!sound) return true;
      next = ahead(n + 1);
      await play(sound, signal);
      if (signal.aborted) return false;
    }
  } catch (error) {
    if (signal.aborted) return false;
    throw error;
  }
}

/** The parts of an answer that may still be written: the last part counts only when nothing more comes.
 *  latest() gives { content, writing } as it is now. */
export function partsOf(latest, signal, pause = 200) {
  return async (n) => {
    for (;;) {
      const { content, writing } = latest();
      const parts = speechParts(spokenText(content));
      if (!writing || n < parts.length - 1) return parts[n];
      await new Promise((resolve) => setTimeout(resolve, pause));
      if (signal.aborted) return undefined;
    }
  };
}

/** Whether a message is still the answer that is being read: it may have grown, or been tidied at its end. */
export function sameAnswer(content, read) {
  return typeof content === 'string' && content.startsWith(read.slice(0, 40));
}
