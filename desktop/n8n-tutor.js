// The n8n tutor in the app (docs/n8n-tutor.md): the page driver over the web task's own browser, and the chat card's
// question "can this be shown in the n8n editor?". The steps themselves are in n8n-tutor-core.js.
//
// webtask.js starts it in place of the AI loop when the chat asked for it ('webtask:start' with opts.tutor): the same
// task, tab, frame, pointer, "Take over" and hand-off as every web task, in the tab of the local tool the user allowed.
const { runTutor, offerFor } = require('./n8n-tutor-core');
const { TUTOR_SCRIPT } = require('./n8n-tutor-page');

// browser: electronBrowser of webtask.js (open, click, type); look(code): a script in the task's page, in the reader's
// isolated world, after the web task's page script (webtask.js inPage)
// signal: "Take over" and "Stop" also count while the pointer is on its way, before the click or the typing
function pageOf({ browser, look, signal = {} }) {
  const acts = { stop: () => Boolean(signal.stopped || signal.paused) };
  const call = (expr) => look(`${TUTOR_SCRIPT}\n${expr};`);
  const json = (x) => JSON.stringify(x === undefined ? null : x);
  return {
    open: (url) => browser.open(url),
    url: () => browser.address(),
    state: (signinId) => call(`window.__starkllmTutor.state(${json(signinId)})`),
    find: (target, text) => call(`window.__starkllmTutor.find(${json(target)}, ${json(text)})`),
    count: async (target, text) => Number(await call(`window.__starkllmTutor.count(${json(target)}, ${json(text)})`)) || 0,
    text: async (target, text) => String((await call(`window.__starkllmTutor.text(${json(target)}, ${json(text)})`)) || ''),
    value: async (target, text) => { const v = await call(`window.__starkllmTutor.value(${json(target)}, ${json(text)})`); return typeof v === 'string' ? v : null; },
    click: (n) => browser.click(n, acts),
    type: (n, value, enter) => browser.type(n, value, enter, acts),
  };
}

// opts: what webtask.js gives a task (runTask's options), with tutor, look and lang
function run(opts) {
  const fast = Boolean(process.env.STARKLLM_FAST_STEPS);
  return runTutor({
    tutor: opts.tutor, localTool: opts.localTool, lang: opts.tutor && opts.tutor.lang, page: pageOf(opts),
    ask: opts.ask, emit: opts.emit, signal: opts.signal, pace: fast ? 0 : 1200,
  });
}

// 'n8n:tutor-offer': the tool card of create_workflow_simple asks before it runs. An offer only when the tutor has
// designed steps for what the call builds and the user allowed n8n's address for the browser (Settings > Privacy &
// network > Local tools on this PC); otherwise the card runs as before.
function register(ipcMain, { fromApp, address }) {
  ipcMain.handle('n8n:tutor-offer', async (event, args, asked) => {
    if (!fromApp(event)) return { error: 'not-allowed' };
    try {
      const { featureOn } = require('./platform-features');
      const { getShared } = require('./netguard');
      if (!featureOn('webTasks') || getShared().isOffline() || getShared().isConfidential()) return { offer: null };
      let base = '';
      try { base = new URL(String(address() || '')).origin; } catch { return { offer: null }; }
      if (!require('./webtask').localFor(`${base}/`)) return { offer: null };
      const offer = offerFor(args, String(asked || '').slice(0, 2000));
      return { offer: offer ? { ...offer, base } : null };
    } catch {
      return { offer: null };
    }
  });
}

module.exports = { run, register, pageOf };
