// The Mac Talk-mode check (.github/scripts/mac-talk.mjs) runs on a Mac that also has the user's own StarkLLM. It may
// stop only what it started itself: nothing when it stopped in its preflight, never the user's app or another test
// copy, and it refuses an app in an Applications folder.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { pathToFileURL } = require('url');

const SCRIPTS = path.join(__dirname, '..', '..', '.github', 'scripts');
const core = () => import(pathToFileURL(path.join(SCRIPTS, 'mac-talk-core.mjs')).href);

const USERS_APP = { pid: 400, ppid: 1, command: '/Applications/StarkLLM.app/Contents/MacOS/StarkLLM' };
const USERS_ENGINE = { pid: 401, ppid: 400, command: '/Applications/StarkLLM.app/Contents/Resources/engine/python serve_native.py' };
const OTHER_COPY = { pid: 500, ppid: 1, command: '/Users/u/test/StarkLLM.app/Contents/MacOS/StarkLLM --starkllm-profile=/tmp/other' };
const OUR_APP = { pid: 600, ppid: 99, command: '/Users/u/test/StarkLLM.app/Contents/MacOS/StarkLLM --starkllm-profile=/tmp/starkllm-talk-a' };
const OUR_HELPER = { pid: 601, ppid: 600, command: '/Users/u/test/StarkLLM.app/Contents/Frameworks/StarkLLM Helper.app/Contents/MacOS/StarkLLM Helper --type=renderer' };
const OUR_ENGINE = { pid: 602, ppid: 600, command: '/Users/u/test/StarkLLM.app/Contents/Resources/engine/python serve_native.py' };
const LIST = [USERS_APP, USERS_ENGINE, OTHER_COPY, OUR_APP, OUR_HELPER, OUR_ENGINE];

test('nothing is stopped when the run started nothing, even with the same app running', async () => {
  const { toStop } = await core();
  assert.deepStrictEqual(toStop(LIST, { launched: new Set(), profile: '/tmp/starkllm-talk-a' }), []);
  assert.deepStrictEqual(toStop(LIST, {}), []);
});

test('only the launched app and the processes below it are stopped', async () => {
  const { toStop } = await core();
  assert.deepStrictEqual(toStop(LIST, { launched: new Set([600]), profile: '/tmp/starkllm-talk-a' }), [600, 601, 602]);
});

test('an engine that outlived its app counts only with the same command it had below the launch', async () => {
  const { toStop } = await core();
  const orphan = { ...OUR_ENGINE, ppid: 1 };
  const known = new Map([[602, OUR_ENGINE.command]]);
  assert.deepStrictEqual(toStop([USERS_APP, orphan], { launched: new Set([600]), known }), [602]);
  const reused = { pid: 602, ppid: 1, command: '/usr/bin/something-else' };
  assert.deepStrictEqual(toStop([USERS_APP, reused], { launched: new Set([600]), known }), []);
});

test('the user\'s StarkLLM and another test copy are seen as running, the script itself is not', async () => {
  const { runningStarkLLM, parsePs } = await core();
  const list = parsePs(` 400     1 ${USERS_APP.command}\n 700   1 node mac-talk.mjs /Users/u/test/StarkLLM.app out check\n 800 1 vim ~/StarkLLM/notes.md\n`);
  assert.deepStrictEqual(runningStarkLLM(list, 700).map((p) => p.pid), [400]);
  assert.deepStrictEqual(runningStarkLLM([OTHER_COPY]).map((p) => p.pid), [500]);
});

test('an app in an Applications folder is refused; a test build in its own folder is not', async () => {
  const { refusedApp } = await core();
  assert.ok(refusedApp('/Applications/StarkLLM.app', '/Users/u'));
  assert.ok(refusedApp('/Users/u/Applications/StarkLLM.app', '/Users/u'));
  assert.ok(refusedApp('/Users/u/test/StarkLLM', '/Users/u'));
  assert.strictEqual(refusedApp('/Users/u/test/StarkLLM.app', '/Users/u'), null);
});

test('a run that stops in its preflight ends no process and makes no folder', async () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'mac-talk-home-'));
  const app = path.join(home, 'build', 'StarkLLM.app');
  fs.mkdirSync(path.join(app, 'Contents', 'MacOS'), { recursive: true });
  fs.writeFileSync(path.join(app, 'Contents', 'MacOS', 'StarkLLM'), '');
  // a process that looks like that very app running (the user's, or another test copy); with the real path, as the
  // script resolves it (on a Mac the temporary folder is a link)
  const other = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)', path.join(fs.realpathSync(app), 'Contents', 'MacOS', 'StarkLLM')], { stdio: 'ignore' });
  const before = fs.readdirSync(os.tmpdir()).filter((n) => n.startsWith('starkllm-talk-')).length;
  try {
    const run = spawn(process.execPath, [path.join(SCRIPTS, 'mac-talk.mjs'), app, path.join(home, 'out'), 'check'], {
      env: { ...process.env, HOME: home, USERPROFILE: home }, stdio: ['ignore', 'pipe', 'pipe'],
    });
    let output = '';
    run.stdout.on('data', (d) => { output += d; });
    run.stderr.on('data', (d) => { output += d; });
    const code = await new Promise((resolve) => run.on('exit', resolve));
    assert.strictEqual(code, 1, output);
    assert.match(output, /STOPPED: .*stopped before anything was started/);
    assert.doesNotThrow(() => process.kill(other.pid, 0), 'the other StarkLLM process was ended');
    assert.strictEqual(fs.readdirSync(os.tmpdir()).filter((n) => n.startsWith('starkllm-talk-')).length, before);
  } finally {
    other.kill();
    fs.rmSync(home, { recursive: true, force: true });
  }
});

// a page as the script sees it: the Dashboard (no message box) or the Chat page, with or without the sidebar
function page({ chat, nav = true }) {
  const clicks = [];
  const talk = { querySelector: (s) => (s === 'path[d="M10 3v18"]' || s === 'path[d="M6 6v11"]' ? {} : null) };
  const other = { querySelector: () => null };
  const item = { click: () => clicks.push('chat') };
  const document = {
    querySelectorAll: (s) => (s === 'button' ? (chat ? [other, talk] : [other]) : []),
    querySelector: (s) => (nav && s === 'nav button[data-tour="chat"]' ? item : null),
  };
  return { document, clicks };
}

test('the check goes to the Chat page first when the app starts on the Dashboard', async () => {
  const { TO_CHAT } = await core();
  const run = (p) => new Function('document', `return ${TO_CHAT};`)(p.document);
  const dashboard = page({ chat: false });
  assert.strictEqual(run(dashboard), 'opened');
  assert.deepStrictEqual(dashboard.clicks, ['chat']);
  const chat = page({ chat: true });
  assert.strictEqual(run(chat), 'here');
  assert.deepStrictEqual(chat.clicks, []);
  assert.strictEqual(run(page({ chat: false, nav: false })), 'no chat item');
});

test('the Talk button is found by its icon, in every language', async () => {
  const { TALK_BUTTON } = await core();
  const find = (p) => new Function('document', `return ${TALK_BUTTON};`)(p.document);
  assert.ok(find(page({ chat: true })));
  assert.strictEqual(find(page({ chat: false })), undefined);
});

test('the open Talk panel is found by its step line and its gear, as TalkPanel.jsx draws them', async () => {
  const { PANEL, TALK_GEAR } = await core();
  const section = (...has) => ({ querySelector: (s) => (has.includes(s) ? {} : null) });
  const find = (...sections) => new Function('document', `return ${PANEL};`)({ querySelectorAll: (s) => (s === 'section' ? sections : []) });
  const panel = section('p[aria-live]', TALK_GEAR);
  assert.strictEqual(find(section('p[aria-live]'), section(TALK_GEAR), panel), panel);
  assert.strictEqual(find(section('p[aria-live]')), undefined, 'closed');
  const jsx = fs.readFileSync(path.join(__dirname, '..', '..', 'frontend', 'src', 'components', 'TalkPanel.jsx'), 'utf8');
  assert.match(jsx, /<section [^>]*aria-label=\{t\('Talk'\)\}/);
  assert.match(jsx, /<p aria-live=/);
  assert.match(jsx, /<button ref=\{gear\}[^>]*aria-expanded=\{optionsOpen\} aria-controls=/);
});

test('a guided tour that is still open is skipped before the Talk button is clicked', async () => {
  const { CLOSE_TOUR } = await core();
  const run = (document) => new Function('document', `return ${CLOSE_TOUR};`)(document);
  const clicks = [];
  const skip = { click: () => clicks.push('skip') };
  const card = { querySelector: (s) => (s === 'button[aria-label]' ? skip : null) };
  const title = { closest: (s) => (s === '[role=dialog]' ? card : null) };
  assert.strictEqual(run({ getElementById: (id) => (id === 'tour-title' ? title : null) }), 'closed');
  assert.deepStrictEqual(clicks, ['skip']);
  assert.strictEqual(run({ getElementById: () => null }), 'none');
});

test('the test copy turns the tour off together with the English texts', () => {
  const script = fs.readFileSync(path.join(SCRIPTS, 'mac-talk.mjs'), 'utf8');
  assert.match(script, /localStorage\.setItem\('starkllm_tour_off', '1'\)/);
  const tour = fs.readFileSync(path.join(__dirname, '..', '..', 'frontend', 'src', 'utils', 'tour.js'), 'utf8');
  assert.match(tour, /OFF_KEY = 'starkllm_tour_off'/, 'the key the script sets is the one the app reads');
  const card = fs.readFileSync(path.join(__dirname, '..', '..', 'frontend', 'src', 'components', 'GuidedTour.jsx'), 'utf8');
  assert.match(card, /id="tour-title"/);
  assert.match(card, /className=\{styles\.close\}.*aria-label=/);
});
