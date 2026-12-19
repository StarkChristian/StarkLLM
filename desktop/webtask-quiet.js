// Web tasks: when is a page ready to be read? (moved out of webtask-page.js; runs in the app, not in the page)

// Wait until the page has been built: probe() is quiet() of the page script. Done when three looks in a row are the same,
// nothing says it is busy, and the page has something to read; at the latest after `max` ms (a page that stays empty
// is read as it is). A page that cannot say (no answer, an error) is read at once: waiting would not help. Measured with n8n 3.5 (8 Dec 2026): at the end of the load its list and its canvas are an empty
// frame, so the web task read "no text, no elements"; about a second later the whole page is there. A workflow opened from
// the list (a change of the app's own address, no load) shows only its header for a moment (37 characters, 15 elements,
// the same in two looks 110 ms apart) before the canvas: so three looks, half a second of quiet, not two.
async function untilQuiet(probe, { max = 6000, every = 250, sleep = (ms) => new Promise((r) => setTimeout(r, ms)), now = () => Date.now() } = {}) {
  const until = now() + max;
  let last = null;
  let looks = 0;
  let still = 0; // looks in a row that saw the same page
  for (;;) {
    let q = null;
    try { q = await probe(); } catch { q = null; }
    looks++;
    if (!q || typeof q !== 'object') return { quiet: false, looks };
    const filled = Boolean(q && (q.text > 0 || q.elements > 0));
    const same = Boolean(last && q.size === last.size && q.text === last.text && q.elements === last.elements);
    still = same ? still + 1 : 0;
    if (!q.busy && filled && still >= 2 && q.ready !== 'loading') return { quiet: true, looks, ...q };
    if (now() >= until) return { quiet: false, looks, ...q };
    last = q;
    await sleep(every);
  }
}

module.exports = { untilQuiet };
