// Questions the main process asks itself, in a dialog of Windows: a tool server is added, a .mcpb bundle, an advanced or a
// changing connection is installed, changed tools are used again, a tool that can run programs, send or delete is called, a
// command of the terminal runs. The page shows its own card or form too; what is shown here is what runs, in full, and only
// this answer counts. One question at a time, the next one waits; no answer means no.
const crypto = require('crypto');
const i18n = require('./i18n');
const { visibleCommand } = require('./terminal-core');

const MAX_SHOWN = 1400;
const MAX_LINES = 22;

// Control characters and characters that turn the direction or are invisible are shown by their number, so that the text
// on the screen is the text that runs.
const HIDDEN = [[0x00, 0x08], [0x0b, 0x1f], [0x7f, 0x9f], [0xad, 0xad], [0x34f, 0x34f], [0x61c, 0x61c], [0x115f, 0x1160], [0x17b4, 0x17b5], [0x180b, 0x180e],
  [0x200b, 0x200f], [0x2028, 0x202e], [0x2060, 0x206f], [0x3164, 0x3164], [0xfe00, 0xfe0f], [0xfeff, 0xfeff], [0xffa0, 0xffa0], [0xfff0, 0xfffb]];
function plain(text) {
  let out = '';
  for (const c of String(text == null ? '' : text).replace(/\r\n/g, '\n')) {
    const n = c.codePointAt(0);
    const hidden = n >= 0xe0000 || HIDDEN.some(([a, b]) => n >= a && n <= b);
    out += hidden ? `[U+${n.toString(16).toUpperCase().padStart(4, '0')}]` : c;
  }
  return out;
}

// a size in MB as the language writes numbers: 850 MB, 1.2 GB (1,2 GB)
function sizeText(mb) {
  const n = Number(mb) || 0;
  const big = n >= 1000;
  const value = new Intl.NumberFormat(i18n.language(), { maximumFractionDigits: big ? 1 : 0 }).format(big ? n / 1024 : n);
  return `${value} ${big ? 'GB' : 'MB'}`;
}

// Our own texts keep the joiner Persian writes inside words (U+200C, as in the plural "-ha"), but only between two
// letters of the Arabic script and only in the translation itself, never in a value filled into it. Before the values go
// in, each such joiner becomes a mark that no other text can contain (random for each start), and the mark becomes U+200C
// again only after every hidden character of the values was turned into its number.
const OWN_JOINER = /(?<=[\p{Script=Arabic}&&\p{L}])\u200c(?=[\p{Script=Arabic}&&\p{L}])/gv;
const JOINER_MARK = `\u27e6${crypto.randomBytes(12).toString('hex')}\u27e7`;
const t = (text, values) => i18n.format(i18n.t(text).replace(OWN_JOINER, JOINER_MARK), values);
const ownText = (text) => String(text).split(JOINER_MARK).join('\u200c');

// an address on the internet (Nextcloud on the user's own server): said in so many words before the install
const INTERNET_LINE = () => t('This address is on the internet, not in your home network. The program connects to it there, only with https.');

const oneLine = (text, max = 120) => {
  const s = plain(text).replace(/[\n\t]+/g, ' ');
  return s.length > max ? `${s.slice(0, max)}…` : s;
};

// a program and its arguments as one command line; arguments with spaces or quotes are quoted
// whether the command runs walled off (desktop/terminal-box.js); absent (the wall switched off) adds nothing; outside:
// this computer has the wall, but this command cannot run in it
function wallLines(walled, network, outside = false, settings = false) {
  if (walled === false && outside) return [t('Not walled off: runs with your full rights'), t('This command runs with your full rights, outside the closed box.')];
  if (walled === false) {
    return [t('Not walled off on this computer'), t('This computer cannot wall off commands. The command can reach your other files and the internet, like a program you start yourself.')];
  }
  if (walled !== true) return [];
  return network
    ? [t('Runs walled off: only this folder, with internet'), t('This command can change only the files in this folder. It can use the internet, because you said yes for this command.'),
      ...(settings ? [t('With the internet, this command can also read Windows settings and your environment variables.')] : [])]
    : [t('Runs walled off: only this folder, no internet'), t('This command can change only the files in this folder. It cannot see your other files or use the internet.')];
}

function commandLine(command, args = []) {
  return [command, ...args].map((v) => {
    const a = String(v);
    if (/[\r\n\t]/.test(a)) return JSON.stringify(a); // a line break cannot look like another line of the question
    return a === '' || /[\s"']/.test(a) ? `"${a.replace(/"/g, '\\"')}"` : a; // Windows paths keep their single backslashes
  }).join(' ');
}

// the text that fits into a message box, and whether something is left out
function clip(text) {
  const lines = text.split('\n');
  let s = lines.slice(0, MAX_LINES).join('\n');
  if (s.length > MAX_SHOWN) s = s.slice(0, MAX_SHOWN);
  return { shown: s, rest: text.length - s.length };
}

const MAX_WAITING = 4; // questions that wait for the one that is open
const WATCH_MS = 250; // how often an open dialog checks that its question still matters

class BusyError extends Error {
  constructor() {
    super('another question is open');
    this.code = 'STARKLLM_BUSY';
  }
}

// dialog: Electron's; parent() -> the window; showText(text): shows a long text in a window of its own, ends when it is closed
// and answers true; anything else: it was not shown, and then the answer to the question is no
function createConfirm({ dialog, parent = () => null, showText = null }) {
  let last = Promise.resolve();
  let waiting = 0;

  // One question at a time: the next one waits for its turn. wanted(): whether the question still matters then. Too many
  // at once: BusyError (nobody was asked, so it is not a no).
  function ask(question, wanted = () => true) {
    if (waiting > MAX_WAITING) return Promise.reject(new BusyError());
    waiting += 1;
    const answer = last.then(() => (wanted() ? show(question, wanted) : false)).finally(() => { waiting -= 1; });
    last = answer.catch(() => {});
    return answer;
  }

  // The window comes to the front first: a dialog behind other windows looked like a click that did nothing (2.8.0-p1).
  function front(win) {
    if (!win || win.isDestroyed()) return;
    try {
      if (win.isMinimized()) win.restore();
      if (!win.isVisible()) win.show();
      win.focus();
      if (win.flashFrame) win.flashFrame(true);
    } catch { /* the window is closing */ }
  }

  // One message box. It is closed (a no) when its question no longer matters, for example when its task was stopped:
  // an open dialog nobody waits for would hold up every later question.
  async function box(win, opts, wanted) {
    const stop = new AbortController();
    const watch = setInterval(() => { if (!wanted()) stop.abort(); }, WATCH_MS);
    const closed = new Promise((resolve) => stop.signal.addEventListener('abort', () => resolve({ response: opts.cancelId, checkboxChecked: false })));
    front(win);
    try {
      const withSignal = { ...opts, signal: stop.signal };
      const shown = win && !win.isDestroyed() ? dialog.showMessageBox(win, withSignal) : dialog.showMessageBox(withSignal);
      return await Promise.race([shown, closed]);
    } finally {
      clearInterval(watch);
      try { if (win && !win.isDestroyed() && win.flashFrame) win.flashFrame(false); } catch { /* closing */ }
    }
  }

  // { message, intro, body, button, warning, checkbox } -> true (yes) or false
  async function show({ message, intro = '', body = '', button, warning = '', checkbox = '' }, wanted = () => true) {
    const full = ownText(plain(body));
    const { shown, rest } = clip(full);
    const more = rest > 0 && showText;
    const detail = ownText([warning, intro, shown + (rest > 0 ? `\n${t('({n} more characters: choose "Show everything")', { n: rest })}` : '')].filter(Boolean).join('\n\n'));
    for (let i = 0; i < 20; i++) {
      const win = parent();
      const opts = {
        type: 'warning', title: 'StarkLLM', message: ownText(message), detail, noLink: true,
        buttons: [button, t('Cancel'), ...(more ? [t('Show everything')] : [])].map(ownText),
        defaultId: 1, cancelId: 1, // Enter and Escape mean no
        ...(checkbox ? { checkboxLabel: ownText(checkbox), checkboxChecked: false } : {})
      };
      const r = await box(win, opts, wanted);
      if (!wanted()) return false;
      if (r.response === 2 && more) {
        if (await showText(full, ownText(message)) === true) continue;
        const failed = { type: 'error', title: 'StarkLLM', message: ownText(message), detail: ownText(t('The text could not be shown in full, so the answer is no.')), buttons: ['OK'], noLink: true };
        await (win && !win.isDestroyed() ? dialog.showMessageBox(win, failed) : dialog.showMessageBox(failed));
        return false;
      }
      if (r.response !== 0) return false;
      if (checkbox && r.checkboxChecked !== true) continue; // the tick is missing: asked again
      return true;
    }
    return false;
  }

  const variables = (env) => {
    const list = Object.entries(env || {});
    return list.length ? `\n${t('Variables')}:\n${list.map(([k, v]) => `${k}=${/[\r\n]/.test(String(v)) ? JSON.stringify(String(v)) : v}`).join('\n')}` : '';
  };

  return {
    ask,
    addServer: (entry) => ask({
      message: t('Add this tool server?'),
      intro: entry.transport === 'http'
        ? t('StarkLLM will connect to this server on this computer and can use its tools. Add it only if you entered it yourself and know it.')
        : t('StarkLLM will start this program with your rights, now and each time StarkLLM starts. Add it only if you entered it yourself and know it.'),
      body: entry.transport === 'http' ? `${oneLine(entry.name)}\n${entry.url}` : `${oneLine(entry.name)}\n\n${t('Command')}:\n${commandLine(entry.command, entry.args)}${variables(entry.env)}`,
      button: t('Add')
    }),
    installBundle: ({ name, version, author, command, args, env, sha256 }) => ask({
      message: t('Install {name}?', { name: oneLine(`${name} ${version || ''}`.trim()) }),
      intro: t('StarkLLM will unpack this bundle and start its program with your rights, now and each time StarkLLM starts. Install it only if you trust where it comes from.'),
      body: `${author ? `${oneLine(author)}\n` : ''}SHA-256 ${sha256}\n\n${t('Command')}:\n${commandLine(command, args)}${variables(env)}`,
      button: t('Install')
    }),
    installAdvanced: ({ name, publisher, pkg, args, env }) => ask({
      message: t('Install {name}?', { name: oneLine(name) }),
      intro: t('This connection is for advanced users: it can run code or change things on this computer.'),
      body: `${publisher ? `${publisher}\n` : ''}${pkg || ''}${(args || []).length ? `\n${t('Command')}: ${commandLine('…', args)}` : ''}${variables(env)}`,
      button: t('Install')
    }),
    // every other entry of the Connections page: who made it, what is downloaded from where, what it may see
    installEntry: ({ name, publisher, pkg, source, builtin, address, folders = [], setupSource = '', sizeMb = null, internet = false }) => ask({
      message: t('Install {name}?', { name: oneLine(name) }),
      intro: builtin ? t('{name} is part of StarkLLM. Its tools stay off until you turn them on, and StarkLLM asks before they are used.', { name: oneLine(name) })
        : t('{name} comes from {publisher}, not from StarkLLM. Its tools stay off until you turn them on, and StarkLLM asks before they are used.', { name: oneLine(name), publisher: oneLine(publisher || '?') }),
      body: [pkg && source ? t('Download: {package} from {host}', { package: oneLine(pkg), host: source })
        : builtin ? '' : t('Nothing is downloaded: StarkLLM connects to the address below.'),
      // a setup that fetches models (Docling), and how much: said before anything is downloaded
      setupSource ? t('Then the models it needs, from {host}', { host: setupSource }) : '',
      sizeMb ? t('Download about {download}; about {disk} on this computer', { download: sizeText(sizeMb.download), disk: sizeText(sizeMb.disk) }) : '',
      address ? `${t('Address')}: ${fieldText(address)}` : '',
      internet ? INTERNET_LINE() : '',
      folders.length ? `${t('Folders')}:\n${folders.map((f) => fieldText(f)).join('\n')}` : ''].filter(Boolean).join('\n'),
      button: t('Install')
    }),
    installWritable: ({ name, folders, args, env, internet = false }) => ask({
      message: t('Allow {name} to change things?', { name: oneLine(name) }),
      intro: t('This connection was set to change things, not only to read. Allow it only if you chose this yourself.'),
      body: `${internet ? `${INTERNET_LINE()}\n` : ''}${folders.length ? `${t('Folders')}:\n${folders.map((f) => fieldText(f)).join('\n')}` : ''}${(args || []).length ? `\n${t('Command')}: ${commandLine('…', args)}` : ''}${variables(env)}`,
      button: t('Allow')
    }),
    // a connection of an older version, which did not ask for its folder (connection-folder.js)
    chooseFolder: ({ name, writes }) => ask({
      message: t('Choose the folder for {name}', { name: oneLine(name) }),
      intro: t('This connection comes from an older version of StarkLLM and has no folder yet. It sees only the folder you choose now and the folders inside it.'),
      body: writes ? t('You allowed this connection to change things: it may also change files in this folder.') : '',
      button: t('Choose folder…')
    }),
    acceptTools: ({ server, tools }) => ask({
      message: t('Use the changed tools of {server}?', { server: oneLine(server) }),
      intro: t('These tools changed since you last looked at them. They stay off until you turn them on.'),
      // the description and the inputs, and what they were (when that was kept)
      body: tools.map((x) => [`${fieldText(x.name)}:`, ...(x.before ? [`    ${t('Before')}: ${fieldText(x.before.description)}`, `    ${t('Before')}: ${fieldText(x.before.schema)}`] : []),
        `    ${t('Now')}: ${fieldText(x.description)}`, `    ${t('Now')}: ${fieldText(x.schema)}`].join('\n')).join('\n\n'),
      button: t('Allow')
    }),
    useCloudModel: ({ model, host }) => ask({
      message: t('Use this cloud model for tasks?'),
      intro: t('The AI model {model} does not run on this computer: it runs at {host}. Everything it works with is sent there: the pages it reads, and with a project folder your files and the output of commands.', { model: oneLine(model), host: oneLine(host) }),
      body: `${fieldText(model)}\n-> ${fieldText(host)}`,
      button: t('Allow')
    }),
    useSignIns: ({ task }) => ask({
      message: t('Let this scheduled task use your sign-ins?'),
      intro: t('It then opens pages the way you see them when you are signed in in Lucy by StarkLLM, also when you are not there. It only looks.'),
      body: String(task || ''),
      button: t('Allow')
    }),
    // a tool on this PC for StarkLLM's browser (local-allow.js): the address as the browser will use it
    allowLocalTool: ({ origin }) => ask({
      message: t('Allow this local tool for Lucy by StarkLLM?'),
      intro: t('Lucy by StarkLLM will be able to open this address on this computer, and the AI model can work there in a task that names it. It can change and delete things there and start what this tool can start; StarkLLM asks you before such a click. Add only tools that you run yourself.'),
      body: fieldText(origin),
      button: t('Allow')
    }),
    // a permission that lets Lucy do more than before (permissions.js): the place, what kind of action and the new level
    loosenPermission: ({ where, cls, level }) => ask({
      message: t('Let Lucy do more here?'),
      intro: t('Lucy by StarkLLM will be allowed to do more here than before. Say yes only if you changed this yourself just now in Settings.'),
      body: `${fieldText(oneLine(where))}\n${{ read: t('Look and read'), prepare: t('Fill in and prepare'), outward: t('Send, pay and delete') }[cls] || ''}: ${{ allow: t('Allow'), ask: t('Ask first'), never: t('Never') }[level] || ''}`,
      button: t('Allow')
    }),
    // what the settings page asks for, but a script in it must not decide alone (backup, protection, phones)
    newBackupPassphrase: ({ folder }) => ask({
      message: t('Use a new passphrase for the automatic backup?'),
      intro: t('Whoever knows it can open the backups. Say yes only if you typed it yourself just now in Settings.'),
      body: fieldText(folder || ''),
      button: t('Allow')
    }),
    forgetKey: () => ask({
      message: t('Remove the key of the protection from this computer?'),
      intro: t('Say yes only if protection was turned off. While it is on, your data could not be opened without this key.'),
      button: t('Remove')
    }),
    phone: ({ what, name = '' }) => ask({
      message: t('Allow this for phones?'),
      intro: {
        pair: t('A new phone can be paired with this computer. It can then read your chats and documents.'),
        manage: t('The phone {name} may start a backup and switch StarkLLM to fully offline.', { name: oneLine(name) }),
        away: t('Phones that are paired can reach this computer away from home, over the internet.'),
        router: t('StarkLLM opens a port on your home router for paired phones.')
      }[what],
      body: t('Say yes only if you chose this yourself just now in Settings.'),
      button: t('Allow')
    }),
    useFolder: ({ folder, real }) => ask({
      message: t('Use this project folder again?'),
      intro: t('It was chosen earlier. The task assistant can read and change files in it and run commands there.'),
      body: real && real !== folder ? `${fieldText(folder)}\n-> ${fieldText(real)}` : fieldText(folder),
      button: t('Allow')
    }),
    changeFile: ({ file, folder, diff, created, again, source }, wanted) => ask(source ? {
      message: t('Change source files in this folder?'),
      intro: t('The task assistant wants to change program code in the folder {folder}, first the file below. Further source files are then changed in this task after your yes in the chat.', { folder: oneLine(folder, 300) }),
      body: `${fieldText(file)}\n\n${String(diff || '')}`,
      button: t('Allow')
    } : {
      message: created ? t('Create this file?') : t('Change this file?'),
      intro: [t('This file can be run, or decides what is run. The task assistant wants to write it in the folder {folder}.', { folder: oneLine(folder, 300) }),
        again ? t('Further changes of this file in this task are then made without asking.') : ''].filter(Boolean).join('\n'),
      body: `${fieldText(file)}\n\n${String(diff || '')}`,
      button: t('Allow')
    }, wanted),
    runCommand: ({ command, shown, parts = [], folder, again, network, deletes, since, changed = [], walled, outside, settings }, wanted) => ask({
      message: t('Run this command?'),
      // walled off, it does not run with all the user's rights: the mark below says what it can reach
      intro: [walled === true ? t('The task assistant wants to run this in the folder {folder}. It runs walled off, with limited rights.', { folder: oneLine(folder, 300) })
        : t('The task assistant wants to run this in the folder {folder}. It runs with your rights.', { folder: oneLine(folder, 300) }),
        network ? t('It uses the internet.') : '', deletes ? t('It deletes or throws away work.') : '', ...wallLines(walled, network, outside === true, settings === true),
        shown && shown !== command ? t('Characters that cannot be seen are shown as {mark}.', { mark: '\u27e8U+\u2026\u27e9' }) : '',
        again ? t('The same command then runs again in this task without asking, until a file is changed with the assistant\'s file tools.') : ''].filter(Boolean).join('\n'),
      body: `${shown || command}${parts.length > 1 ? `\n\n${t('This command has {count} parts:', { count: parts.length })}\n${parts.map((p, i) => `${i + 1}. ${visibleCommand(p)}`).join('\n')}` : ''}${changed.length ? `\n\n${since ? t('Files changed since your last yes to this command') : t('Files changed in this task')}:\n${changed.map((f) => fieldText(f)).join('\n')}` : ''}`,
      button: t('Run')
    }, wanted),
    runTool: ({ server, tool, args, taintedBy }) => ask({
      message: t('Run {tool} of {server}?', { tool: oneLine(tool), server: oneLine(server) }),
      intro: t('This tool can run programs, send or delete. It runs with exactly this:'),
      body: argumentsText(args),
      warning: taintedBy ? t('Content from {source} was read into this chat. It may contain hidden instructions. Run this only if you asked for exactly this.', { source: oneLine(taintedBy) }) : '',
      checkbox: taintedBy ? t('I have checked the arguments and want this to run.') : '',
      button: t('Run')
    })
  };
}

// a text that must not look like more than one entry of a list
const fieldText = (v) => (/[\r\n\t\u2028\u2029\u0085]/.test(String(v)) ? JSON.stringify(String(v)) : String(v));
const fieldName = (k) => (/^[\w.$-]{1,64}$/.test(k) ? k : JSON.stringify(k));

// the arguments of a call, readable: texts with their lines, everything else as JSON
function argumentsText(args) {
  const entries = Object.entries(args && typeof args === 'object' ? args : {});
  if (!entries.length) return '{}';
  return entries.map(([k, v]) => (typeof v === 'string'
    ? `${fieldName(k)}: ${/[\n\r]/.test(v) ? `\n${v.replace(/\r\n?/g, '\n').replace(/^/gm, '    ')}` : v}`
    : `${fieldName(k)}: ${JSON.stringify(v, null, 1).replace(/\n/g, '\n    ')}`)).join('\n');
}

module.exports = { createConfirm, BusyError, MAX_WAITING, plain, commandLine, argumentsText, sizeText };
