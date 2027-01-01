// What mac-talk.mjs decides about processes and paths, without touching anything (so it can be tested anywhere).
// The rule: the run stops only processes it started itself (the test app it launched) and their children, or
// processes whose command line names its own test folder. Nothing else, ever: not the user's own StarkLLM, not
// another test copy, and nothing at all when it launched nothing.

/** `ps -axww -o pid=,ppid=,command=` as [{ pid, ppid, command }]. */
export function parsePs(text) {
  return String(text || '').split('\n').map((l) => l.trim()).filter(Boolean).map((l) => {
    const m = /^(\d+)\s+(\d+)\s+(.*)$/.exec(l);
    return m ? { pid: Number(m[1]), ppid: Number(m[2]), command: m[3] } : null;
  }).filter(Boolean);
}

/** The pids in `roots` that are in the list, and every process below them. */
export function descendants(list, roots) {
  const alive = new Set(list.map((p) => p.pid));
  const found = new Set([...roots].filter((pid) => alive.has(pid)));
  let grew = true;
  while (grew) {
    grew = false;
    for (const p of list) if (found.has(p.ppid) && !found.has(p.pid)) { found.add(p.pid); grew = true; }
  }
  return found;
}

/**
 * The processes this run may stop: [] when it launched nothing. `known` holds { pid: command } of processes seen
 * below its own launch earlier (an engine that outlives its app); one counts only while its command is still the same.
 */
export function toStop(list, { launched = new Set(), known = new Map(), profile = '', self = 0 } = {}) {
  if (!launched.size) return [];
  const mine = descendants(list, launched);
  for (const p of list) {
    if (known.get(p.pid) === p.command) mine.add(p.pid);
    if (profile && p.command.includes(`--starkllm-profile=${profile}`)) mine.add(p.pid);
  }
  mine.delete(self);
  return [...mine].sort((a, b) => a - b);
}

/** A StarkLLM app, helper or engine that runs now (any copy); never this script itself. */
export function runningStarkLLM(list, self = 0) {
  return list.filter((p) => p.pid !== self && !p.command.includes('mac-talk.mjs')
    && (/\/Contents\/MacOS\/StarkLLM( Dev)?( |$)/.test(p.command) || /StarkLLM( Dev)? Helper/.test(p.command) || p.command.includes('serve_native.py')));
}

/** Why this app may not be used for the run, or null: only a test build outside the Applications folders. */
export function refusedApp(realPath, home) {
  const p = String(realPath || '').replace(/\/+$/, '');
  if (!/\.app$/.test(p)) return 'not an app (.app)';
  const apps = ['/Applications', `${String(home || '').replace(/\/+$/, '')}/Applications`];
  if (apps.some((dir) => p === dir || p.startsWith(`${dir}/`))) return 'an installed app in an Applications folder (the user\'s own); use the test build from its own folder';
  return null;
}

/** In the page: the Talk button of the message box, the one with the sound-wave icon (its bars, so in every language). */
export const TALK_BUTTON = `[...document.querySelectorAll('button')].find((b) => b.querySelector('path[d="M10 3v18"]') && b.querySelector('path[d="M6 6v11"]'))`;

/** In the page: the gear of the Talk panel , which opens and closes the "Talk settings". */
export const TALK_GEAR = 'button[aria-expanded][aria-controls]';

/** In the page: the open Talk panel: the section with the step's line and the gear (the checkboxes are behind the gear). */
export const PANEL = `[...document.querySelectorAll('section')].find((s) => s.querySelector('p[aria-live]') && s.querySelector('${TALK_GEAR}'))`;

/**
 * In the page: opens the Chat page when the message box is not shown (the app may start on the Dashboard), with the
 * Chat item of the sidebar (data-tour="chat", the same in every language). Gives 'here', 'opened' or 'no chat item'.
 */
export const TO_CHAT = `(() => { if (${TALK_BUTTON}) return 'here'; const b = document.querySelector('nav button[data-tour="chat"]'); if (!b) return 'no chat item'; b.click(); return 'opened'; })()`;

/**
 * In the page: skips the guided tour when it is open (its card, named by the heading #tour-title, lies over the page),
 * with the card's x button (its aria-label is "Skip" in the page's language). Gives 'none', 'closed' or 'no skip'.
 */
export const CLOSE_TOUR = `(() => { const h = document.getElementById('tour-title'); if (!h) return 'none'; const card = h.closest('[role=dialog]'); const x = card && card.querySelector('button[aria-label]'); if (!x) return 'no skip'; x.click(); return 'closed'; })()`;
