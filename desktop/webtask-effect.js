// What a step of a web task causes (docs/web-tasks.md): the first request that changes something on a site is held until
// the user said yes, whatever the words on the button are. Not held: reading (GET, searches, prices, statistics), what the
// page did by itself before the step, and steps the user already said yes to. No Electron here: webtask.js connects it
// with the network layer (netguard.js, attachSession "hold").
const { readsOnly, sameSite, plainHost } = require('./webtask-rules');

const SAFE = new Set(['GET', 'HEAD', 'OPTIONS']);
const hostOf = (url) => { try { return plainHost(new URL(url).hostname); } catch (e) { return ''; } };
const pathOf = (url) => { try { return new URL(url).pathname; } catch (e) { return ''; } };

function bodyOf(details) {
  let out = '';
  for (const part of details.uploadData || []) {
    if (part && part.bytes && out.length < 200000) out += Buffer.from(part.bytes).toString('utf8').slice(0, 200000);
  }
  return out;
}

function createHold() {
  let step = null;
  const idle = new Map(); // wcId -> requests the page makes by itself

  // step: { wcId, host, level: 'all' | 'navigation', pays (the page asks for a card), wide (a price is
  // beside the button: also other sites), decide(request) -> Promise<boolean> }
  function begin(s) {
    const mine = { ...s, answer: null, refused: false, asked: false, busy: 0 };
    step = mine;
    return {
      // waits for a question that is open
      settled: async () => { while (mine.busy > 0) { try { await mine.answer; } catch (e) { /* a no */ } await new Promise((r) => setImmediate(r)); } return { asked: mine.asked, refused: mine.refused }; },
      end() { if (step === mine) step = null; },
    };
  }

  // null: goes on; otherwise a promise of true (goes on) or false (cancelled)
  function check(details) {
    const method = String(details.method || 'GET').toUpperCase();
    if (SAFE.has(method) || details.resourceType === 'ping' || details.resourceType === 'cspReport') return null;
    const navigation = details.resourceType === 'mainFrame' || details.resourceType === 'subFrame';
    const key = `${method} ${hostOf(details.url)}${pathOf(details.url)}`;
    // a worker of the page has no window of its own
    const mine = step && (details.webContentsId === step.wcId || details.webContentsId === undefined || details.webContentsId < 0) ? step : null;
    if (!mine) {
      if (!navigation && details.webContentsId !== undefined) {
        const seen = idle.get(details.webContentsId) || new Set();
        if (seen.size < 500) seen.add(key);
        idle.set(details.webContentsId, seen);
      }
      return null;
    }
    const host = hostOf(details.url);
    if (!navigation) {
      if (mine.level !== 'all') return null;
      if (!mine.pays && ((!mine.wide && !sameSite(host, mine.host)) || readsOnly({ url: details.url, body: bodyOf(details) }))) return null;
      if (!mine.pays && (idle.get(mine.wcId) || new Set()).has(key)) return null;
    }
    if (mine.refused) return Promise.resolve(false);
    if (!mine.answer) {
      mine.asked = true;
      mine.answer = Promise.resolve().then(() => mine.decide({ host, method, path: pathOf(details.url).slice(0, 200), navigation })).then((ok) => ok === true, () => false);
    }
    mine.busy++;
    return mine.answer.then((ok) => { mine.refused = !ok; return ok; }).finally(() => { mine.busy--; });
  }

  return { begin, check, forget: (wcId) => idle.delete(wcId) };
}

module.exports = { createHold };
