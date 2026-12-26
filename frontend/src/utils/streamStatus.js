// The engine's status notes inside a streamed answer (2.8.1; backend llm_service.status_marker, asked for with
// "stream_status" in the chat request): a small JSON object between two ASCII record separators, e.g.
// "\u001e{"status":"model_loading"}\u001e" while the model has not written its first word (MSI, 10 Dec 2026: a model
// load hung and the chat showed only the dots for 23 minutes). They are never part of the answer, and never saved.
// No imports: the tests run this file in Node.

const MARK = '\u001e';

// { text: the answer without the notes, status: the last status named, or null }
export function splitStreamStatus(raw) {
  const all = String(raw || '');
  if (!all.includes(MARK)) return { text: all, status: null }; // a normal answer: nothing to look for
  let status = null;
  let text = '';
  let at = 0;
  for (;;) {
    const open = all.indexOf(MARK, at);
    if (open < 0) { text += all.slice(at); break; }
    text += all.slice(at, open);
    const close = all.indexOf(MARK, open + 1);
    if (close < 0) break; // a note cut in two by the network: its first half waits for the rest
    try {
      const s = JSON.parse(all.slice(open + 1, close)).status;
      if (typeof s === 'string') status = s;
    } catch { /* not a note of the engine: dropped all the same */ }
    at = close + 1;
  }
  return { text, status };
}

// The reader of one streamed answer: give it each decoded piece, it gives { text, status } of the whole answer so far.
export function streamAnswer() {
  let raw = '';
  return (piece) => splitStreamStatus((raw += piece));
}

// How long the page waits while the engine only says "the model is loading" (2.10, finding S1 of
// docs/design/speed-and-routing-2.10.md): every note keeps the page from giving up, and the engine sends one every 20 s
// and asks the model a second time after its own limit, so on a slow PC the page could wait 20 minutes. After
// LOADING_LIMIT_MS of loading notes without a word (the engine's longest wait for a first word, 600 s) the answer is
// stopped like one that took too long. Time spent summarising before the answer does not count.
export const LOADING_LIMIT_MS = 600000;

// a watch for one answer: give it the last status and whether a word was written; true when the page should stop.
// watch.minutes(): whole minutes of loading so far, for the loading note (0 under a minute and when nothing loads)
export function loadingWatch(now = () => Date.now()) {
  let since = null;
  const watch = (status, wrote) => {
    if (wrote || status !== 'model_loading') { since = null; return false; }
    if (since === null) since = now();
    return now() - since >= LOADING_LIMIT_MS;
  };
  watch.minutes = () => (since === null ? 0 : Math.max(0, Math.floor((now() - since) / 60000)));
  return watch;
}
