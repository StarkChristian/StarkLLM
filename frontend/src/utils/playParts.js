// Reads a text part by part: while one part is heard, the next one is made, so the first sound does not wait for the
// whole text. make(text, signal) gives the sound as a blob, play(blob, signal) ends when it was heard. True when the
// text was read to its end, false when the user stopped it.
export async function playParts(parts, make, play, signal) {
  const ahead = (text) => {
    const made = text === undefined ? null : make(text, signal);
    if (made) made.catch(() => {});        // an error is told when it is the turn of this part
    return made;
  };
  try {
    let next = ahead(parts[0]);
    for (let n = 0; n < parts.length; n += 1) {
      const sound = await next;
      if (signal.aborted) return false;
      next = ahead(parts[n + 1]);
      await play(sound, signal);
      if (signal.aborted) return false;
    }
    return true;
  } catch (error) {
    if (signal.aborted) return false;
    throw error;
  }
}
