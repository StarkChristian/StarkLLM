// Terminal for tasks (docs/web-tasks.md, "Terminal"): with a project folder the user chose, the task assistant can
// list and read the files, change them and run commands, to help with code. No Electron here: the file system and
// the command runner are passed in, so the same rules run in the app (webtask.js) and in the tests.
//
// The rules the user can rely on are enforced here, in code:
//  * only inside the chosen folder: paths that leave it (also through links, "..", "~" or another drive) are refused;
//  * every file change shows the change first and waits for the user's yes ("all changes in this task" possible); a file
//    that is executed or decides what is executed is also asked in a dialog of the main process (the first source file of
//    a task, each other file);
//  * every command waits for the user's yes, except a few that only look (dir, git --version ...);
//  * commands that change Windows, its security settings or permissions, run hidden or downloaded code, stay running
//    after the task or reach outside the folder are refused, also when the user would say yes;
//  * while StarkLLM is fully offline, commands that use the internet (npm install, git push ...) are refused;
//  * files with secrets (.env, keys, certificates) are not read and not changed;
//  * the file changes of a task can be undone afterwards (the files as they were before the task).

const path = require('path');
const { namesOtherPlace, linksStayHere } = require('./safe-path');
const { withoutFolderInPath } = require('./programs');

const COMMAND_SECONDS = 120;
const MAX_OUTPUT = 12000; // characters of a command's output or a file the model sees per step
const MAX_READ_LINES = 400;
const MAX_FILE_BYTES = 2 * 1024 * 1024;
const MAX_WRITE_CHARS = 200000;
const SKIP_DIRS = new Set(['node_modules', '.git', '.venv', 'venv', '__pycache__', 'dist', 'build', '.next', 'target', 'bin', 'obj', '.idea', '.vs']);

function tool(name, description, props, required) {
  const properties = {};
  for (const [k, [type, desc]] of Object.entries(props)) properties[k] = { type, description: desc };
  return { type: 'function', function: { name, description, parameters: { type: 'object', properties, required } } };
}

const TERMINAL_TOOLS = [
  tool('list_files', 'List the files and folders of a folder of the project.', {
    path: ['string', 'A folder of the project, relative to the project folder; "." is the project folder itself'],
  }, []),
  tool('read_file', `Read a text file of the project (${MAX_READ_LINES} lines at a time).`, {
    path: ['string', 'The file, relative to the project folder'],
    start_line: ['integer', 'The first line to read (1 is the start of the file)'],
  }, ['path']),
  tool('edit_file', 'Change a file: replace an exact piece of its text with new text. Read the file first and copy the piece exactly, with a few whole lines; it must appear only once in the file.', {
    path: ['string', 'The file, relative to the project folder'],
    old_text: ['string', 'The exact text that is in the file now'],
    new_text: ['string', 'The text that replaces it'],
  }, ['path', 'old_text', 'new_text']),
  tool('write_file', 'Create a new file, or replace the whole content of a small file.', {
    path: ['string', 'The file, relative to the project folder'],
    content: ['string', 'The whole new content of the file'],
  }, ['path', 'content']),
  tool('run_command', `Run a command in the terminal, in the project folder, for example tests, a build, git status or git diff. It ends after ${COMMAND_SECONDS / 60} minutes: do not start servers or programs that keep running or wait for input.`, {
    command: ['string', 'The command'],
  }, ['command']),
];
const TERMINAL_TOOL_NAMES = new Set(TERMINAL_TOOLS.map((x) => x.function.name));

// Files with secrets: StarkLLM neither reads nor changes them (examples and templates are fine).
const SECRET_FILE = /(^|[\\/])(\.env(\.[\w-]+)?|\.npmrc|\.pypirc|\.netrc|\.git-credentials|\.htpasswd|id_(rsa|dsa|ecdsa|ed25519)|credentials(\.json)?|secrets?\.(json|ya?ml|toml|txt)|[^\\/]*\.(pem|key|pfx|p12|jks|keystore|kdbx|ovpn|ppk|asc|gpg))$/i;
const NOT_SECRET = /\.env\.(example|sample|template|dist|defaults)$/i;

// A name as file systems may compare it: one form of each letter, no case, no invisible characters, no dots or spaces at the
// end of a part (Windows drops them).
function foldName(rel) {
  return String(rel || '').normalize('NFKC').replace(/\p{Cf}/gu, '').replace(/\\/g, '/').toLowerCase()
    .split('/').map((x) => x.replace(/[. ]+$/, '') || x).join('/');
}

function isSecretFile(rel) {
  const p = String(rel || '');
  return [p, foldName(p)].some((x) => SECRET_FILE.test(x) && !NOT_SECRET.test(x));
}

// a file path of read_file / write_file that could name a secret file by another name: "x.env::$DATA" (another
// stream of a file) or "ENV~1" (a short 8.3 name). Not used for the words of commands (HEAD~1, test:unit, URLs).
function oddFileName(rel) {
  const p = String(rel || '');
  return /:/.test(p.replace(/^[a-z]:/i, '')) || /(^|[\\/])[^\\/]{1,8}~\d/.test(p);
}

// What a change of a file needs (webtask.js), besides the card of the chat:
//   ''        nothing: texts, tables, style sheets, pictures (TEXT_EXT)
//   'source'  one yes per task in a dialog of the main process: program code
//   'decides' a yes in that dialog for this file: everything else. Scripts and programs, what a build, a test, an editor, a
//             hook or CI reads, and every kind of file that is not known here or has no ending.
// .html and .svg are program code: a browser runs the scripts in them. .json, .yaml, .toml, .xml, .ini and the like are
// 'decides': the same endings hold data and the settings of nearly every build, test and editor tool, and the name does not
// tell them apart.
const TEXT_EXT = /\.(txt|text|md|markdown|rst|adoc|csv|tsv|log|css|srt|vtt|po|pot|png|jpe?g|gif|webp|bmp|ico|tiff?|avif|heic|pdf)$/;
const SOURCE_EXT = /\.(js|mjs|cjs|jsx|ts|mts|cts|tsx|vue|svelte|astro|mdx|py|pyw|pyi|rb|erb|pl|pm|php|lua|r|rmd|jl|tcl|groovy|awk|ipynb|go|rs|java|c|h|cc|cpp|cxx|hh|hpp|hxx|m|mm|cs|fs|vb|kt|swift|dart|scala|clj|cljs|cljc|ex|exs|erl|hrl|hs|ml|mli|elm|nim|zig|v|d|f90|f95|pas|lisp|scm|rkt|sql|graphql|gql|proto|thrift|glsl|vert|frag|wgsl|hlsl|scss|sass|less|styl|html?|xhtml|svg|ejs|hbs|handlebars|mustache|pug|twig|liquid|njk|jinja2?|jsp|aspx|cshtml|razor|tex|coffee)$/;
const RUNS_NAME = /^((agents|claude|gemini|copilot-instructions|skill)(\.[\w-]+)*\.md|conanfile\.txt|\.?(cursor|windsurf)rules(\.\w+)?|runtime\.txt|packages\.txt|manifest\.in|(setup|conftest|noxfile|sitecustomize|usercustomize|dodo|fabfile|tasks)\.py|(gulpfile|gruntfile|jakefile|karma\.conf|protractor\.conf)\.\w+|sconstruct|wscript|(webpack|rollup)\.\w+\.\w+|package(-lock)?\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-(lock|workspace)\.yaml|bun\.lockb?|bunfig\.toml|deno\.jsonc?|(gnu)?makefile|justfile|taskfile\.ya?ml|rakefile|gemfile(\.lock)?|procfile|vagrantfile|jenkinsfile|brewfile|cmakelists\.txt|cmakepresets\.json|cargo\.(toml|lock)|go\.(mod|sum|work)|pyproject\.toml|setup\.cfg|tox\.ini|pytest\.ini|\.?coveragerc|pipfile(\.lock)?|poetry\.lock|uv\.lock|[^/]*(requirements|constraints)[^/]*\.(txt|in|pip)|environment\.ya?ml|pom\.xml|build\.xml|gradlew|mvnw|gradle\.properties|composer\.(json|lock)|mix\.exs|global\.json|nuget\.config|[\w.-]*dockerfile[\w.-]*|containerfile|(docker-)?compose[\w.-]*\.ya?ml|\.gitattributes|\.gitmodules|\.gitconfig|\.gitlab-ci\.ya?ml|\.travis\.ya?ml|\.pre-commit-config\.ya?ml|azure-pipelines\.ya?ml|\.envrc|\.tool-versions|\.?mise\.toml|turbo\.json|nx\.json|lerna\.json|tsconfig[\w.-]*\.json|jsconfig\.json|launch\.json|tasks\.json|build\.rs|[\w.-]+\.config\.\w+|\.[\w-]+rc(\.\w+)?|\.(bash_profile|profile|zprofile|zshenv|bash_login|bash_logout))$/;
// every folder whose name starts with a dot: settings of tools and editors, instructions for assistants
const RUNS_DIR = /(^|\/)(\.[^/.][^/]*|hooks|node_modules|venv|site-packages|requirements|constraints|[^/]*\.(egg|dist)-info)\//;

// contents: the text before and after; special: 'link' (the same file has another name too, a hard link) or 'exec'
function kindOfFile(rel, contents = [], special = '') {
  const r = foldName(rel);
  const name = r.slice(r.lastIndexOf('/') + 1);
  if (special === 'link' || RUNS_NAME.test(name) || RUNS_DIR.test(r) || name.startsWith('.')) return 'decides';
  if (SOURCE_EXT.test(name)) return 'source';
  if (special || !TEXT_EXT.test(name) || contents.some((c) => /^\uFEFF?(#!|MZ|\u007fELF)/.test(String(c || '')))) return 'decides';
  return '';
}

// Commands that are refused, also when the user would say yes: they change more than a project.
const BLOCKED_COMMANDS = [
  [/[\r\n\u0000-\u0008\u000b\u000c\u000e-\u001f]/, 'it has more than one line: run one command at a time'],
  [/\bcmd(\.exe)?\s+\/[ck]\b|\b(start-job|start-threadjob|invoke-command|icm|saps|register-objectevent|register-wmievent|invoke-cimmethod|invoke-wmimethod|wmic)\b|win32_process|\[scriptblock\]::create|\bnew-pssession\b/i, 'it starts other programs or commands in a way StarkLLM cannot check'],
  [/\b(powershell|pwsh)(\.exe)?\b[^\n]*(^|\s)[-/\u2013\u2014](e|ec|en|enc|enco|encod|encode|encoded|encodedc\w*|encodeda\w*)([\s:]|$)/i, 'it runs hidden or encoded code'],
  // the registry, read or changed: drive names (HKCU:), full key names, a registry drive, reg.exe and the editors
  [/registry::|\bhk(lm|cu|cr|u|cc):|\bhkey_(current_user|local_machine|users|classes_root|current_config)\b|-psprovider\s*:?\s*registry\b|\bnew-psdrive\b[^\n]*\bregistry\b|\bmicrosoft\.win32\.registry|\b(regedit|regedt32|regini)\b/i, 'it reads or changes Windows settings'],
  [/(downloadstring|downloadfile|downloaddata)\s*\(/i, 'it downloads code and runs it'],
  [/(?<![\w.\\/-])format(\.com)?(?![\w.\\/-])|\b(format-volume|diskpart|bcdedit|shutdown|restart-computer|stop-computer|vssadmin|wbadmin|cipher\s+\/w|clear-disk|initialize-disk|mkfs(\.\w+)?|dd\s+if=)\b/i, 'it changes Windows or the disks'],
  [/\b(reg(\.exe)?\s+(add|delete|import|load|unload|restore|query|export|save|copy|compare|flags)|(set|new|remove)-itemproperty\b[^\n]*\bhk(lm|cu|cr|u)\b|setx)\b/i, 'it reads or changes Windows settings'],
  [/\b(set-executionpolicy|set-mppreference|add-mppreference|remove-mppreference|netsh|new-netfirewallrule|set-netfirewall\w*|disable-netfirewall\w*|takeown|icacls|cacls|net\s+(user|localgroup|share)|runas|sudo|doas|chmod\s+[0-7]*7[0-7]*\s+\/|chown|set-acl|uac)\b|-verb\s+runas/i, 'it changes security settings or permissions'],
  [/\b(invoke-expression|iex)\b|\s-e(nc|ncodedcommand)?\s+[a-z0-9+/=]{16,}|frombase64string|\bbase64\s+(-d|--decode)\b/i, 'it runs hidden or encoded code'],
  [/\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n]*\|\s*(sh|bash|zsh|iex|invoke-expression|powershell|pwsh|python3?|node|cmd)\b/i, 'it downloads code and runs it'],
  [/(^|[;&|({]\s*)(start|nohup|setsid|disown)(?![\w.-])|\bstart-process\b|\b(schtasks|register-scheduledtask|new-scheduledtask\w*|crontab|new-service|sc(\.exe)?\s+(create|config)|at\s+\d)/i, 'it keeps running after the task or starts by itself later'],
  // other ways to start a program or run code that a text check cannot follow: a computed command (& $x, & ('a'+'b'),
  // & { }), .NET called directly, names or paths built while it runs ([char]92, `u{5c}), programs that run or fetch other code
  [/(^|[\s;|({])[&.]\s*[({$]|\$executioncontext\b|\binvoke-item\b|(^|[\s;|({&])ii\s|\bgit\b[^\n]*--(config-env|upload-pack|receive-pack|exec)\b|\b(certutil|bitsadmin|start-bitstransfer|mshta|rundll32|regsvr32|wscript|cscript|forfiles|pcalua|msiexec|installutil|regasm|regsvcs)\b/i, 'it starts other programs or commands in a way StarkLLM cannot check'],
  // git -c name=value: a setting for this call can name a program (core.pager, core.sshCommand); -C (a folder) and a few
  // settings that only change names, colours or line ends are fine
  [/\b[Gg][Ii][Tt]\b[^\n]*\s-c\s*(?!(user\.(name|email)|color\.\w+|core\.(autocrlf|quotepath|longpaths|safecrlf)|init\.defaultbranch|advice\.\w+|pull\.rebase|commit\.gpgsign)=)[A-Za-z][\w-]*\.[\w.-]*=/, 'it starts other programs or commands in a way StarkLLM cannot check'],
  [/\[(?!(system\.)?(math|datetime|timespan|guid|int|int32|int64|double|decimal|bool|version|string|regex)\])[\w.]+\]\s*::/i, 'it uses .NET directly, which StarkLLM cannot check'],
  [/\[(char|byte)(\[\])?\]|`u\{/i, 'it builds names or paths while it runs, which StarkLLM cannot check'],
  [/\b(git\s+config\s+(--global|--system)|npm\s+(config\s+set|(install|i|add|uninstall|remove|update)\s+[^\n]*(-g|--global)\b)|pip3?\s+install\s+[^\n]*--user|(install|uninstall)-module|install-package|winget|choco|scoop)\b/i, 'it changes programs or settings outside the project folder'],
];

// Commands that use the internet: asked online, refused while StarkLLM is fully offline.
const NETWORK = /(?<![.\\/\w-])(new-object\s+(system\.)?net\.webclient|net\.http\.httpclient|test-netconnection|resolve-dnsname|nslookup|ping|npm\s+(install|i|ci|add|update|upgrade|publish|login|audit|outdated|view|info)|npx|pnpm\s+(install|i|add|update|dlx)|yarn(\s+(install|add|upgrade|dlx))?$|yarn\s+(install|add|upgrade|dlx)|pip3?\s+(install|download)|python3?\s+-m\s+pip\s+(install|download)|uv\s+(add|sync|pip\s+install)|poetry\s+(install|add|update)|git(\s+-C\s+\S+|\s+--?[\w-]+(=\S+)?)*\s+(clone|fetch|pull|push|submodule|ls-remote|remote\s+update|archive\s+--remote)|curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod|ssh|scp|sftp|ftp|rsync|nuget|dotnet\s+(restore|add)|cargo\s+(install|add|update|publish|fetch)|go\s+(get|install|mod\s+download)|gem\s+install|bundle(\s+install)?|composer\s+(install|require|update)|docker\s+(pull|push|run|build|login)|gh|certutil|bitsadmin|start-bitstransfer)\b/i;
// code given in the command itself (python -c, node -e): what it does cannot be seen, so it may use the internet
const INLINE_CODE = /(?<![.\\/\w-])(python[0-9.]*|py|node|deno|bun|ruby|perl|php|pwsh|powershell)\s+(-c|-e|-p|-r|--eval|--print|-command|eval|run\s+-)(\s|$)/i;
// the command as PowerShell or cmd reads it: escapes (` and ^) and quotes removed, .exe/.cmd left out
const foldCommand = (c) => c.replace(/[`^'"]/g, '').replace(/\.(exe|cmd|bat|com)(?=[\s;|&)]|$)/gi, '');
// Commands that delete or throw away work: always asked, also after "allow for this task".
const DELETES = /\b(rm|rmdir|rd|del|erase|remove-item|ri|unlink)\b|\bgit\s+(clean|reset\s+--hard|checkout\s+(--|\.)|restore|stash\s+(drop|clear)|branch\s+-D|push\s+[^\n]*(-f|--force))\b/i;
// Commands that only look: run without asking, when they are alone (no ; | > & and no $( )). Commands that use settings of
// the project (git, dotnet, npm) wait for the user's yes like every other command.
const READ_ONLY = /^(git\s+--version|ls(\s+-[a-z]+)*(\s+[\w./\\-]+)?|dir(\s+[\w./\\-]+)?|pwd|get-childitem(\s+[\w./\\-]+)?|gci|get-location|node\s+(-v|--version)|python3?\s+(-V|--version)|java\s+-version|tree(\s+[\w./\\-]+)?)$/i;

// A token that names a place outside the project folder: another drive or folder, "..", "~" or an environment
// variable such as $HOME or %APPDATA%. Returns the token, or ''.
function outsideToken(command, root, platform) {
  const p = platform === 'win32' ? path.win32 : path.posix;
  const inside = (abs) => {
    const r = p.relative(root, abs);
    return r === '' || (!r.startsWith('..') && !p.isAbsolute(r));
  };
  // setting a variable for this command ($env:NODE_ENV = "production") is no way out of the folder; reading one is, and
  // so is changing where programs, proxies or git come from
  const text = String(command).replace(/\$\{?env:(?!(path|pathext|comspec|psmodulepath|node_options|\w*proxy\w*|git_\w*)\b)[a-z_]\w*\}?(?=\s*=(?!=))/gi, '');
  for (const raw of text.split(/[\s"'=,;()|&<>]+/)) {
    const tok = raw.trim();
    if (!tok) continue;
    if (/^~|\$home\b|\$\{?env:|\$\{?(home|userprofile|appdata|localappdata|programfiles|windir|systemroot)\b|%[a-z_()]+%/i.test(tok)) return tok;
    if (/^[a-z]+:\/\//i.test(tok)) continue; // a web address
    if (/^[a-z]:([\\/]|$)/i.test(tok) || tok.startsWith('\\\\')) {
      if (platform !== 'win32' || !inside(p.resolve(tok))) return tok;
      continue;
    }
    if (platform === 'win32' && (/^\\(?!\\)/.test(tok) || /^\/[^/\s]*[\\/]/.test(tok))) {
      if (!inside(p.resolve(root.slice(0, 2), tok))) return tok;
      continue;
    }
    if (platform !== 'win32' && tok.startsWith('/')) {
      if (tok === '/dev/null') continue;
      if (!inside(p.resolve(tok))) return tok;
      continue;
    }
    if (/(^|[\\/])\.\.([\\/]|$)/.test(tok) && !inside(p.resolve(root, tok))) return tok;
  }
  return '';
}

// command -> { blocked, reason } or { network, deletes, readOnly }
function classifyCommand(command, { root, platform = process.platform, offline = false } = {}) {
  const raw = String(command || '');
  if (BLOCKED_COMMANDS[0][0].test(raw.trim())) return { blocked: true, reason: BLOCKED_COMMANDS[0][1] };
  const c = raw.replace(/[ \t]+/g, ' ').trim();
  // each rule is checked on the command as written and as the shell reads it (St^art, Start-Pro`cess, 'curl')
  const folded = foldCommand(c);
  const forms = folded === c ? [c] : [c, folded];
  for (const f of forms) for (const [re, why] of BLOCKED_COMMANDS) if (re.test(f)) return { blocked: true, reason: why };
  // a file with secrets is not read or changed by a command either (type .env, Get-Content id_rsa, copy x.pem ...)
  const secret = forms.map((f) => f.split(/[\s"'=,;()|&<>`]+/).find((tok) => tok && !/:\/\//.test(tok)
    && (isSecretFile(tok) || isSecretFile(tok.replace(/^[^:\\/]+:(?![\\/])/, '')) || isSecretFile(tok.replace(/:+\$?\w*$/, ''))))).find(Boolean);
  if (secret) return { blocked: true, reason: `it reads or changes a file that may hold secrets (${secret.slice(0, 40)})` };
  const out = root ? forms.map((f) => outsideToken(f, root, platform)).find(Boolean) : '';
  if (out) return { blocked: true, reason: `it reaches outside the project folder (${out.slice(0, 60)})` };
  const network = forms.some((f) => NETWORK.test(f) || INLINE_CODE.test(f));
  if (network && offline) return { blocked: true, reason: 'it uses the internet, and StarkLLM is fully offline' };
  const deletes = forms.some((f) => DELETES.test(f));
  const chained = /[;&|<>`]|\$\(/.test(c);
  // Windows: "dir /Users" may list the root of the drive (in PowerShell /x is a path): asked, not run by itself
  const rootWord = platform === 'win32' && /(^|\s)\/[A-Za-z]{4,}(\s|$)/.test(c);
  const readOnly = !chained && !network && !deletes && !rootWord && READ_ONLY.test(c);
  return { blocked: false, network, deletes, readOnly };
}

// The command as the user sees it in the question: characters that cannot be seen or look like a space (format and
// direction characters, zero-width ones, odd spaces, tabs) are written as <U+200B>, so nothing in it stays hidden.
const UNSEEN = /[\p{Cf}\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\t\u115f\u1160\u3164\uffa0]|\u034f/gu;
const visibleCommand = (command) => String(command).replace(UNSEEN, (c) => `\u27e8U+${c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')}\u27e9`);
// The parts of a chained command (;  &&  ||  |), outside quotes: each one is shown on a line of its own, so a harmless
// first part cannot hide what comes after it.
function commandParts(command) {
  const s = String(command);
  const parts = [];
  let cur = '';
  let quote = '';
  for (let i = 0; i < s.length; i += 1) {
    const c = s[i];
    if (quote) { cur += c; if (c === quote) quote = ''; continue; }
    if (c === '"' || c === "'") { quote = c; cur += c; continue; }
    if (c === '`' || c === '^') { cur += c + (s[i + 1] || ''); i += 1; continue; }
    const two = s.slice(i, i + 2);
    if (two === '&&' || two === '||') { parts.push(cur); cur = ''; i += 1; continue; }
    if (c === ';' || c === '|') { parts.push(cur); cur = ''; continue; }
    cur += c;
  }
  parts.push(cur);
  return parts.map((x) => x.trim()).filter(Boolean).slice(0, 20);
}
// "Allow for this task" only for a command that only looks at the project: git status, branch, diff, log or show, each
// with only the options listed here (an allow-list: any other option, a git option before the subcommand such as -c or
// -C, quotes, variables or other characters ask every time). A command that uses the internet, runs the project's own
// scripts or changes anything asks every time.
const PRETTY = /^--(?:pretty|format)=(?:oneline|short|medium|full|fuller)$/;
const COUNT = /^(?:-\d{1,4}|-n\d{1,4}|--max-count=\d{1,4})$/;
const SHAPE = ['--stat', '--shortstat', '--numstat', '--name-only', '--name-status', '--summary', '--no-color', '--no-ext-diff', '--no-textconv'];
const GIT_LOOK = {
  status: { flags: ['-s', '--short', '-b', '--branch', '-sb', '--porcelain', '--long', '--no-color'], refs: false },
  branch: { flags: ['-a', '--all', '-r', '--remotes', '--list', '-v', '-vv', '--verbose', '--show-current', '--no-color'], refs: false },
  diff: { flags: [...SHAPE, '--cached', '--staged', '--check', '-w', '--ignore-all-space', '--ignore-space-change', '-p', '--patch', '--'], refs: true },
  log: { flags: [...SHAPE, '--oneline', '--graph', '--decorate', '--no-decorate', '--all', '--reverse', '--first-parent', '--no-merges', '--merges', '-p', '--patch', '--'], refs: true, count: true },
  show: { flags: [...SHAPE, '--oneline', '--no-patch', '-s', '--'], refs: true },
};
// a revision or a path: letters, digits and . / ~ ^ @ { } : + - , never starting with "-"
const GIT_REF = /^(?!-)[\w./~^@{}:+-]{1,200}$/;
function lookingGit(command) {
  const s = String(command).trim();
  if (!/^[A-Za-z0-9_ ./~^@{}:+=,-]{1,400}$/.test(s)) return false;
  const [git, sub, ...rest] = s.split(/ +/);
  const rule = git === 'git' && Object.hasOwn(GIT_LOOK, sub || '') ? GIT_LOOK[sub] : null;
  if (!rule) return false;
  for (let i = 0; i < rest.length; i += 1) {
    const a = rest[i];
    if (rule.flags.includes(a) || ((sub === 'log' || sub === 'show') && PRETTY.test(a)) || (rule.count && COUNT.test(a))) continue;
    if (rule.count && a === '-n' && /^\d{1,4}$/.test(rest[i + 1] || '')) { i += 1; continue; }
    if (rule.refs && GIT_REF.test(a)) continue;
    return false;
  }
  return true;
}
const mayRemember = (command, c) => !c.network && !c.deletes && lookingGit(command) && commandParts(command).length === 1;

// A short line diff ("-" removed, "+" added, two lines of context) for the user to see a change before it is made.
function diffText(before, after, maxChars = 6000) {
  const a = String(before).replace(/\r\n/g, '\n').split('\n');
  const b = String(after).replace(/\r\n/g, '\n').split('\n');
  // the same start and end are skipped; the rest is compared line by line (small enough for an LCS table)
  let s = 0;
  while (s < a.length && s < b.length && a[s] === b[s]) s++;
  let ea = a.length; let eb = b.length;
  while (ea > s && eb > s && a[ea - 1] === b[eb - 1]) { ea--; eb--; }
  const A = a.slice(s, ea); const B = b.slice(s, eb);
  const out = [];
  for (let k = Math.max(0, s - 2); k < s; k++) out.push(`  ${a[k]}`);
  if (A.length * B.length > 250000) {
    for (const l of A) out.push(`- ${l}`);
    for (const l of B) out.push(`+ ${l}`);
  } else {
    const L = Array.from({ length: A.length + 1 }, () => Array.from({ length: B.length + 1 }, () => 0));
    for (let i = A.length - 1; i >= 0; i--) for (let j = B.length - 1; j >= 0; j--) L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
    let i = 0; let j = 0;
    while (i < A.length || j < B.length) {
      if (i < A.length && j < B.length && A[i] === B[j]) { out.push(`  ${A[i]}`); i++; j++; }
      else if (i < A.length && (j >= B.length || L[i + 1][j] >= L[i][j + 1])) { out.push(`- ${A[i]}`); i++; }
      else { out.push(`+ ${B[j]}`); j++; }
    }
  }
  for (let k = ea; k < Math.min(a.length, ea + 2); k++) out.push(`  ${a[k]}`);
  const text = (s > 2 ? `@@ line ${s + 1}\n` : '') + out.join('\n');
  return text.length > maxChars ? text.slice(0, maxChars) + '\n…' : text;
}

// Strings that look like secrets are hidden before the model or the chat sees a file or a command's output.
const SECRET_PATTERNS = [
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)/g, '[private key hidden]'],
  [/\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{30,})\b/g, '[secret hidden]'],
  [/\b((sk|rk|pk)_(live|test)_[A-Za-z0-9]{10,}|SG\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})/g, '[secret hidden]'],
  [/\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{6,}/g, '[token hidden]'],
  [/\b((?:authorization|proxy-authorization)["']?\s*[:=]\s*["']?(?:bearer|basic|token|digest)\s+)([^\s"',;]{4,})/gi, '$1[hidden]'],
  [/\b([a-z][a-z0-9+.-]{1,20}:\/\/[^\s:/@"']{0,100}:)([^\s/@"']{3,})(@)/gi, '$1[hidden]$3'],
  [/\b((?:AccountKey|SharedAccessKey|Pwd)\s*=\s*)([^\s"';]{4,})/gi, '$1[hidden]'],
  [/\b((?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|client[_-]?secret)["']?\s*[:=]\s*["']?)([^\s"',;]{4,})/gi, '$1[hidden]'],
];
function redact(text) {
  let s = String(text || '');
  for (const [re, rep] of SECRET_PATTERNS) s = s.replace(re, rep);
  return s;
}

// head and tail of a long text: the end of a test run has the result, the start has the first error
function clip(text, max = MAX_OUTPUT) {
  const s = String(text || '');
  if (s.length <= max) return s;
  const head = Math.floor(max * 0.35);
  return `${s.slice(0, head)}\n… (${s.length - max} characters left out) …\n${s.slice(s.length - (max - head))}`;
}

// fs: node's fs (sync calls); run(command, { cwd, timeoutMs, signal }) -> Promise<{ code, output, timedOut }>
// ask(question) -> Promise<{ ok, remember }> (the same as for the web part); offline() -> boolean
// walled (terminal-box.js): null says nothing, false marks every command as not walled off (no wall on this computer),
// true says the computer has one; walledFor(command) whether this command runs inside it (outside: it runs with the
// user's rights, and its question says so before the yes). settings: the Windows wall, where a command with the
// internet can also read Windows settings and the user's environment variables (its question says so)
function createTerminal({ root, fs, run, platform = process.platform, offline = () => false, commandSeconds = COMMAND_SECONDS, walled = null, walledFor = null }) {
  const wallOf = (command) => {
    if (walled === null) return {};
    if (walled !== true) return { walled: false };
    if (walledFor && walledFor(command) !== true) return { walled: false, outside: true };
    return platform === 'win32' ? { walled: true, settings: true } : { walled: true };
  };
  const p = platform === 'win32' ? path.win32 : path.posix;
  const realRoot = fs.realpathSync(root);
  const folderName = p.basename(realRoot) || realRoot;
  const originals = new Map(); // absolute path -> content before the task (null: the task created the file)
  const allowedCommands = new Map(); // command -> the files changed since it was allowed for this task
  const allowedWalled = new Set(); // allowed while it ran inside the wall: outside it, it asks again
  const refusedCommands = new Set();
  let editsAllowed = false;
  let sourceAllowed = false; // changing source files of the folder, in this task
  const allowedFiles = new Set(); // the others that are executed or decide it: each allowed for this task by itself
  const state = { version: 0 };
  // the files the model looked at or changed in this task, newest first: shown again in every step as they are now,
  // so a small model does not have to remember a file it read three steps ago
  let seen = [];
  const look = (r) => { seen = [r, ...seen.filter((x) => x !== r)].slice(0, 8); };

  const rel = (abs) => p.relative(realRoot, abs).split(p.sep).join('/') || '.';
  const isInside = (abs) => {
    const r = p.relative(realRoot, abs);
    return r === '' || (!r.startsWith('..') && !p.isAbsolute(r));
  };
  // a path of the model -> the absolute path inside the folder, or null. Every part is looked at itself: a link must lead to
  // something that exists inside the folder; one that leads out, or nowhere (writing would create its target), is refused.
  function resolve(given) {
    const g = String(given == null || given === '' ? '.' : given).trim();
    if (!g || g.includes('\0') || namesOtherPlace(g, { platform, bare: true })) return null;
    const abs = p.resolve(realRoot, g);
    if (!isInside(abs)) return null;
    let at = realRoot;
    for (const part of p.relative(realRoot, abs).split(p.sep).filter(Boolean)) {
      at = p.join(at, part);
      let st;
      try {
        st = fs.lstatSync(at);
      } catch (e) {
        if (e && e.code === 'ENOENT') break; // this part and what follows does not exist yet
        return null;
      }
      if (!st.isSymbolicLink()) continue;
      // read as text first: a link to another computer is never followed (realpath would connect to it)
      if (!linksStayHere(at, { platform, fs }).ok) return null;
      try {
        if (!isInside(fs.realpathSync(at))) return null;
      } catch {
        return null;
      }
    }
    return abs;
  }
  const inGitFolder = (abs) => [rel(abs), realRel(abs)].some((r) => foldName(r).split('/').includes('.git'));
  // the real name of an existing file (Windows: the long name of "ENV~1", the target of a link)
  const realName = (abs) => {
    try {
      const real = (fs.realpathSync.native || fs.realpathSync)(abs);
      return p.basename(real);
    } catch {
      return '';
    }
  };

  function listing(abs, max = 200) {
    const entries = fs.readdirSync(abs, { withFileTypes: true })
      .sort((x, y) => (y.isDirectory() - x.isDirectory()) || x.name.localeCompare(y.name));
    const lines = entries.slice(0, max).map((e) => {
      if (e.isDirectory()) return SKIP_DIRS.has(e.name) ? `${e.name}/ (not listed)` : `${e.name}/`;
      let size = '';
      try { size = ` (${fs.statSync(p.join(abs, e.name)).size} bytes)`; } catch { /* ignore */ }
      return `${e.name}${size}`;
    });
    if (entries.length > max) lines.push(`… and ${entries.length - max} more`);
    return lines.join('\n') || '(empty folder)';
  }

  function remember(abs) {
    if (originals.has(abs)) return;
    originals.set(abs, fs.existsSync(abs) ? fs.readFileSync(abs) : null); // the bytes: "Undo" gives back exactly these
  }

  // 'link': another name of the same file exists (a hard link), so its name here does not say what it is; 'exec': executable
  const special = (abs) => {
    try {
      const st = fs.statSync(abs);
      if (st.isFile() && st.nlink > 1) return 'link';
      return platform !== 'win32' && (st.mode & 0o111) !== 0 ? 'exec' : '';
    } catch {
      return '';
    }
  };
  // the place the file has on the disk (a short name, a link in its path), relative to the folder
  const realRel = (abs) => {
    let at = abs;
    const rest = [];
    while (at !== realRoot && !fs.existsSync(at)) { rest.unshift(p.basename(at)); at = p.dirname(at); }
    try { return rel(p.join((fs.realpathSync.native || fs.realpathSync)(at), ...rest)); } catch { return rel(abs); }
  };

  async function change(abs, before, content, diff, created, ask) {
    // what decides the question, and what must be the same right before the write
    const place = () => JSON.stringify([resolve(rel(abs)) === abs, realRel(abs), special(abs)]);
    const was = place();
    const kinds = [rel(abs), realRel(abs)].map((r) => kindOfFile(r, [before, content], special(abs)));
    const kind = kinds.includes('decides') ? 'decides' : kinds.includes('source') ? 'source' : '';
    const native = kind === 'decides' ? !allowedFiles.has(abs) : kind === 'source' && !sourceAllowed;
    if (native || (kind !== 'decides' && !editsAllowed)) {
      const res = await ask({ type: 'edit', text: rel(abs), extra: { diff, created },
        ...(native ? { native: { file: rel(abs), created, source: kind === 'source', diff: diffText(before, content, 10 * MAX_WRITE_CHARS) } } : {}) });
      if (!res || !res.ok) return false;
      if (res.remember) editsAllowed = true;
      if (kind === 'source') sourceAllowed = true;
      if (res.remember && kind === 'decides') allowedFiles.add(abs);
    }
    // meanwhile the file changed, or its path leads elsewhere: what was shown is not what would be written
    if (place() !== was || (fs.existsSync(abs) ? fs.readFileSync(abs, 'utf8') : '') !== before) return 'changed';
    remember(abs);
    fs.mkdirSync(p.dirname(abs), { recursive: true });
    fs.writeFileSync(abs, content);
    state.version++;
    for (const since of allowedCommands.values()) since.add(rel(abs));
    return true;
  }

  const refusedEdit = (r) => ({ refused: true, refusedKey: `edit ${r}`, step: { action: 'refused', detail: `the user did not allow the change of ${r}` },
    note: `The user did NOT allow this change of ${r}. Do not make it again. Ask the user what they want instead, or finish and say what you would change.` });

  // one tool call of the model -> { step: { action, detail, extra }, output, note, refused }
  async function call(name, a, { ask, signal } = {}) {
    switch (name) {
      case 'list_files': {
        const abs = resolve(a.path);
        if (!abs) return { note: `"${String(a.path).slice(0, 80)}" is outside the project folder. Use paths inside it.` };
        if (!fs.existsSync(abs) || !fs.statSync(abs).isDirectory()) return { note: `There is no folder "${rel(abs)}". Use list_files with "." to see the project.` };
        return { step: { action: 'list', detail: rel(abs) }, output: `Folder ${rel(abs)}:\n${listing(abs)}` };
      }
      case 'read_file': {
        const abs = resolve(a.path);
        if (!abs) return { note: `"${String(a.path).slice(0, 80)}" is outside the project folder. Use paths inside it.` };
        const r = rel(abs);
        if (isSecretFile(r) || isSecretFile(realName(abs)) || oddFileName(r)) return { history: `read_file ${r}: NOT allowed, it may hold secrets; do not try again`, step: { action: 'secret', detail: r }, note: `${r} may hold secrets (passwords, keys), so StarkLLM does not read it. Ask the user if you need something from it.` };
        if (!fs.existsSync(abs) || !fs.statSync(abs).isFile()) return { note: `There is no file "${r}". Use list_files to see the files.` };
        if (fs.statSync(abs).size > MAX_FILE_BYTES) return { note: `${r} is larger than 2 MB and is not read.` };
        const buf = fs.readFileSync(abs);
        if (buf.subarray(0, 8000).includes(0)) return { note: `${r} is not a text file.` };
        const lines = buf.toString('utf8').split(/\r?\n/);
        const from = Math.max(1, Math.min(Number(a.start_line) || 1, lines.length));
        const to = Math.min(lines.length, from + MAX_READ_LINES - 1);
        const more = to < lines.length ? `\n(The file goes on: read_file with start_line ${to + 1} for more.)` : '';
        look(r);
        return { step: { action: 'readfile', detail: r }, output: `File ${r}, lines ${from}–${to} of ${lines.length}:\n${clip(redact(lines.slice(from - 1, to).join('\n')))}${more}` };
      }
      case 'edit_file':
      case 'write_file': {
        const abs = resolve(a.path);
        if (!abs) return { note: `"${String(a.path).slice(0, 80)}" is outside the project folder. Change files inside it only.` };
        const r = rel(abs);
        if (isSecretFile(r) || isSecretFile(realName(abs)) || oddFileName(r) || inGitFolder(abs)) return { step: { action: 'secret', detail: r }, note: `StarkLLM does not change ${r} (secrets or the .git folder). Ask the user to do it.` };
        const exists = fs.existsSync(abs);
        if (exists && !fs.statSync(abs).isFile()) return { note: `${r} is a folder, not a file.` };
        if (exists && fs.readFileSync(abs).subarray(0, 8000).includes(0)) return { note: `${r} is not a text file and is not changed.` };
        let before = exists ? fs.readFileSync(abs, 'utf8') : '';
        let after;
        if (name === 'write_file') {
          after = String(a.content == null ? '' : a.content);
          if (after.length > MAX_WRITE_CHARS) return { note: 'The content is too long for one file change.' };
          if (exists && before.includes('\r\n') && !after.includes('\r\n')) after = after.replace(/\n/g, '\r\n'); // keep Windows line ends
        } else {
          if (!exists) return { note: `There is no file "${r}". Use write_file to create a new file.` };
          let oldText = String(a.old_text || '');
          let newText = String(a.new_text == null ? '' : a.new_text);
          if (!oldText) return { note: 'edit_file needs old_text: the exact text to replace. Read the file first.' };
          if (before.includes('\r\n') && !oldText.includes('\r\n')) { oldText = oldText.replace(/\n/g, '\r\n'); newText = newText.replace(/\n/g, '\r\n'); }
          const count = before.split(oldText).length - 1;
          if (count === 0) return { note: `The old_text was not found exactly in ${r}. Read the file again and copy the text exactly, with its spaces.` };
          if (count > 1) return { note: `The old_text appears ${count} times in ${r}. Include more lines so it appears only once.` };
          after = before.replace(oldText, () => newText);
        }
        if (exists && after === before) return { note: `That would not change ${r}.` };
        const diff = diffText(before, after);
        const ok = await change(abs, before, after, diff, !exists, ask);
        if (signal && signal.stopped) return {};
        if (ok === 'changed') return { step: { action: 'changed', detail: r }, note: `${r} changed while the question was open, so nothing was written. Read the file again and make the change for what it is now.` };
        if (!ok) return refusedEdit(r);
        before = null;
        look(r);
        return { step: { action: exists ? 'edit' : 'create', detail: r, extra: { diff } }, output: `${exists ? 'Changed' : 'Created'} ${r}.` };
      }
      case 'run_command': {
        const command = String(a.command || '').trim();
        if (!command) return { note: 'run_command needs a command.' };
        if (command.length > 2000) return { note: 'The command is too long.' };
        const c = classifyCommand(command, { root: realRoot, platform, offline: offline() });
        if (c.blocked) {
          return { step: { action: 'cmdblocked', detail: command, extra: { reason: c.reason } },
            note: `StarkLLM does not run "${command.slice(0, 80)}": ${c.reason}. Do the task another way, or finish and tell the user what they could do themselves.` };
        }
        // a command that was allowed for this task asks again when files were changed since, or when it was allowed
        // inside the wall and would now run outside it
        const wall = wallOf(command);
        const since = allowedCommands.get(command);
        const lostWall = allowedWalled.has(command) && wall.walled !== true;
        const canRemember = mayRemember(command, c);
        if (!c.readOnly && !(since && !since.size && !c.deletes && !lostWall && canRemember)) {
          const view = { shown: visibleCommand(command), parts: commandParts(command).map(visibleCommand), canRemember };
          const res = refusedCommands.has(command) ? { ok: false, again: true }
            : await ask({ type: 'command', text: command, extra: { network: c.network, deletes: c.deletes, folder: folderName, offline: offline(), ...view, ...wall },
              native: { command, network: c.network, deletes: c.deletes, since: Boolean(since), changed: since ? [...since] : [...originals.keys()].map(rel), ...view, ...wall } });
          if (signal && signal.stopped) return {};
          if (!res || !res.ok) {
            refusedCommands.add(command);
            return { refused: true, refusedKey: `command ${command}`, again: Boolean(res && res.again), step: { action: 'refused', detail: `the user did not allow the command ${command.slice(0, 80)}` },
              note: `The user did NOT allow the command "${command.slice(0, 80)}". Do not run it again. Do the task another way, or finish and say what is missing.` };
          }
          if (res.remember && canRemember) allowedCommands.set(command, new Set());
          else allowedCommands.delete(command);
          if (res.remember && canRemember && wall.walled === true) allowedWalled.add(command);
          else allowedWalled.delete(command);
        }
        // network: the card said "uses the internet" and the user said yes; a wall around the command (sandbox-core.js)
        // opens the internet only then
        // walled: what the question showed; a command shown inside the wall never runs outside it (terminal-box.js)
        const r = await run(command, { cwd: realRoot, timeoutMs: commandSeconds * 1000, signal, network: Boolean(c.network), ...(walled === null ? {} : { walled: wall.walled === true }) });
        if (!c.readOnly) state.version++; // a command can change files
        // what another command did is not seen: a command allowed for this task asks again after it
        if (!c.readOnly && !canRemember) { allowedCommands.clear(); allowedWalled.clear(); }
        const head = r.timedOut ? `The command was stopped after ${commandSeconds} seconds.` : `Exit code ${r.code}.`;
        const shown = redact(r.output || '');
        // a line of the wall around the command (terminal-box.js): a key for the card, its English text for the assistant
        const note = r.note === 'timeout' || r.note === 'box' ? { note: r.note } : {};
        const output = clip([shown, r.noteText ? String(r.noteText) : ''].filter(Boolean).join('\n') || '(no output)');
        return { history: `run_command: ${command} -> ${r.timedOut ? 'stopped after the time limit' : 'exit code ' + r.code}`, step: { action: 'command', detail: command, extra: { code: r.code, timedOut: Boolean(r.timedOut), output: clip(shown, 3000), ...wall, ...note, ...(walled === null ? {} : { network: Boolean(c.network) }) } },
          output: `Command: ${command}\n${head}\n${output}` };
      }
      default:
        return { note: `There is no tool "${String(name).slice(0, 30)}".` };
    }
  }

  // "Undo the file changes": every file the task changed back as it was, files it created removed.
  // (What commands did, for example npm install, is not undone: the card says so.)
  function undo() {
    const done = [];
    for (const [abs, content] of originals) {
      try {
        if (resolve(rel(abs)) !== abs) continue; // its path leads elsewhere now
        if (content == null) { if (fs.existsSync(abs)) fs.unlinkSync(abs); }
        else fs.writeFileSync(abs, content);
        done.push(rel(abs));
        for (const since of allowedCommands.values()) since.add(rel(abs));
      } catch { /* a file the user moved meanwhile stays as it is */ }
    }
    originals.clear();
    return done;
  }

  // "Files you looked at": each as it is now (whole files up to a size, newest first), at most maxChars together
  function memory(maxChars = 16000, skip = '') {
    const parts = [];
    let used = 0;
    for (const r of seen) {
      if (r === skip) continue;
      const abs = p.join(realRoot, ...r.split('/'));
      if (resolve(r) !== abs || isSecretFile(realName(abs))) continue; // its path leads elsewhere now
      let text;
      try {
        if (!fs.existsSync(abs) || fs.statSync(abs).size > MAX_FILE_BYTES) continue;
        text = redact(fs.readFileSync(abs, 'utf8'));
      } catch { continue; }
      const lines = text.split(/\r?\n/).length;
      const room = Math.min(7000, maxChars - used);
      if (room < 400) break;
      const body = text.length > room ? text.slice(0, room) + `\n… (more: read_file ${r} with a start_line)` : text;
      parts.push(`--- ${r} (${lines} lines, as it is now) ---\n${body}`);
      used += body.length;
    }
    return parts.join('\n');
  }

  return {
    tools: TERMINAL_TOOLS,
    memory,
    has: (name) => TERMINAL_TOOL_NAMES.has(name),
    folderName,
    shell: platform === 'win32' ? 'Windows PowerShell' : 'bash',
    get version() { return state.version; },
    changedFiles: () => [...originals.keys()].map(rel),
    overview: () => { try { return listing(realRoot, 60); } catch { return '(the folder could not be read)'; } },
    call,
    undo,
  };
}

// The environment of a command: the user's, without secrets (by the name of the variable and by its value) and without
// StarkLLM's own settings. Programs are looked up outside the project folder. Fully offline: a proxy that cannot connect.
const SECRET_ENV_NAME = /token|secret|passw|passphrase|pwd$|api_?key|(^|_)keys?$|^keys?_|private|credential|auth|cookie|signing|(^|_)dsn$|conn(ection)?_?str|(^|_)(database|db|mongo\w*|redis|postgres\w*|pg|mysql|mariadb|mssql|amqp|rabbitmq|broker|kafka|elastic\w*)_?(url|uri)$|^(stripe|aws|azure|gcp|gh|github|gitlab|sentry|sendgrid|twilio|mailgun|mailchimp|slack|discord|telegram|openai|anthropic|mistral|groq|cohere|huggingface|hf|cloudflare|cf|vercel|netlify|heroku|firebase|supabase|algolia|paypal|square|braintree|shopify|docker|nuget|twine|pypi|vault|op|bw|starkllm|electron)_|^(starkllm|electron)|^npm_config_.*auth/i;
const SECRET_ENV_VALUE = /^[a-z][a-z0-9+.-]{1,20}:\/\/[^\s/@]*:[^\s/@]*@|^(sk|rk|pk)_(live|test)_|^SG\.[\w-]{10,}|^xox[abprs]-|^gh[pousr]_|^github_pat_|^glpat-|^AKIA[0-9A-Z]{16}|^AIza[\w-]{30}|^npm_[A-Za-z0-9]{30}|^eyJ[\w-]{8,}\.[\w-]{8,}\.|-----BEGIN /;
const DEAD_PROXY = 'http://127.0.0.1:9';
function commandEnv(folder, { env = process.env, platform = process.platform, offline = false } = {}) {
  let out = {};
  for (const [k, v] of Object.entries(env)) {
    if (SECRET_ENV_NAME.test(k) || SECRET_ENV_VALUE.test(String(v || '').trim())) continue;
    out[k] = v;
  }
  out = withoutFolderInPath(out, folder, platform);
  out.NoDefaultCurrentDirectoryInExePath = '1';
  out.GIT_PAGER = 'cat';
  out.PAGER = 'cat';
  out.GIT_TERMINAL_PROMPT = '0';
  // git status and git diff start no program named in the repository's settings (core.fsmonitor); added after the
  // settings the user's own environment already gives this way
  const n = /^\d{1,3}$/.test(String(out.GIT_CONFIG_COUNT || '')) ? Number(out.GIT_CONFIG_COUNT) : 0;
  Object.assign(out, { GIT_CONFIG_COUNT: String(n + 1), [`GIT_CONFIG_KEY_${n}`]: 'core.fsmonitor', [`GIT_CONFIG_VALUE_${n}`]: 'false' });
  out.CI = '1'; // programs do not wait for input and print plain output
  out.NO_COLOR = '1';
  out.FORCE_COLOR = '0';
  if (offline) {
    for (const k of ['HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy', 'npm_config_proxy', 'npm_config_https_proxy']) out[k] = DEAD_PROXY;
    out.NO_PROXY = '';
    out.no_proxy = '';
  }
  return out;
}

module.exports = { commandEnv, createTerminal, classifyCommand, visibleCommand, commandParts, mayRemember, lookingGit, kindOfFile, foldName, isSecretFile, oddFileName, diffText, clip, redact, tool, TERMINAL_TOOLS, TERMINAL_TOOL_NAMES, COMMAND_SECONDS };
