// Every single setting, with its place (issue #704, design/settings-2026): the register the search, the links and the
// pages of Settings read. The names and search words are in settingsTexts.js (translated); here is only what a test can
// check without a build tool.
//
//   id      the name used in code; never changes, links and tests use it
//   page    the page of the new Settings it belongs to
//   old     the page of 2.8.2 it stood on (an id of SECTIONS); a link to such an id still works
//   expert  true: only experts need it; it stands at the end of its page, under "For experts"
//   needs   shown only where that part exists: 'desktop', 'web' (web tasks), 'connections', 'phone', 'admin',
//           'speech', 'voices' (the parts of the page Languages, languageParts.js)
//
// A new setting gets a line here, or tests/settingsRegister.test.mjs fails.
export const SETTINGS = [
  { id: 'theme', page: 'look', old: 'ui' },
  { id: 'font-size', page: 'look', old: 'ui' },
  { id: 'font', page: 'look', old: 'ui' },
  { id: 'lucy', page: 'look', old: 'ui' },
  { id: 'language', page: 'look', old: 'language' },
  { id: 'calendar', page: 'look', old: 'language' },
  { id: 'spoken-languages', page: 'look', old: 'language', needs: 'speech' },
  { id: 'speech-model', page: 'look', old: 'language', needs: 'speech' },
  { id: 'voices', page: 'look', old: 'language', needs: 'voices' },
  { id: 'shortcuts', page: 'look', old: 'shortcuts' },

  { id: 'model', page: 'answers', old: 'model' },
  { id: 'model-by-language', page: 'answers', old: 'model' },
  { id: 'model-tip', page: 'answers', old: 'model' },
  { id: 'answer-language', page: 'answers', old: 'instructions' },
  { id: 'call-me', page: 'answers', old: 'instructions' },
  { id: 'about-you', page: 'answers', old: 'instructions' },
  { id: 'instructions', page: 'answers', old: 'instructions' },
  { id: 'workspace-instructions', page: 'answers', old: 'workspace-prompt' },
  { id: 'long-chats', page: 'answers', old: 'chat' },
  { id: 'answer-notice', page: 'answers', old: 'chat', needs: 'desktop' },
  { id: 'provider', page: 'answers', old: 'model', expert: true },
  { id: 'search-key', page: 'answers', old: 'model', expert: true, needs: 'desktop' },
  { id: 'temperature', page: 'answers', old: 'model', expert: true },
  { id: 'top-p', page: 'answers', old: 'model', expert: true },
  { id: 'max-tokens', page: 'answers', old: 'model', expert: true },
  { id: 'summary-at', page: 'answers', old: 'chat', expert: true },
  { id: 'keep-turns', page: 'answers', old: 'chat', expert: true },
  { id: 'context-size', page: 'answers', old: 'chat', expert: true },
  { id: 'reset-model', page: 'answers', old: 'model', expert: true },

  { id: 'reading-languages', page: 'documents', old: 'ocr' },
  { id: 'file-types', page: 'documents', old: 'kb' },
  { id: 'letters-folder', page: 'documents', old: 'watch' },
  { id: 'letters-mail', page: 'documents', old: 'mail' },
  { id: 'letter-details', page: 'documents', old: 'letters' },
  { id: 'reranker', page: 'documents', old: 'rag' },
  { id: 'hybrid-search', page: 'documents', old: 'rag', expert: true },
  { id: 'query-rewriting', page: 'documents', old: 'rag', expert: true },
  { id: 'context-compression', page: 'documents', old: 'rag', expert: true },

  { id: 'privacy-mode', page: 'privacy', old: 'privacy' },
  { id: 'mode-blocks', page: 'privacy', old: 'privacy' },
  { id: 'site-rules', page: 'privacy', old: 'privacy', needs: 'web' },
  { id: 'cookie-banners', page: 'privacy', old: 'privacy', needs: 'web' },
  { id: 'terminal', page: 'privacy', old: 'privacy', needs: 'web' },
  { id: 'local-tools', page: 'privacy', old: 'privacy', needs: 'web' },
  { id: 'scheduled-tasks', page: 'privacy', old: 'privacy', needs: 'web' },
  { id: 'connection-log', page: 'privacy', old: 'privacy' },
  { id: 'browser-data', page: 'privacy', old: 'privacy', needs: 'web' },

  { id: 'protection', page: 'safety', old: 'protection' },
  { id: 'recovery-key', page: 'safety', old: 'protection' },
  { id: 'passphrase', page: 'safety', old: 'protection', needs: 'desktop' },
  { id: 'app-lock', page: 'safety', old: 'protection', needs: 'desktop' },
  { id: 'drive-encryption', page: 'safety', old: 'protection' },
  { id: 'automatic-backup', page: 'safety', old: 'system', needs: 'admin desktop' },
  { id: 'make-backup', page: 'safety', old: 'system', needs: 'admin' },
  { id: 'test-backup', page: 'safety', old: 'system', needs: 'admin' },
  { id: 'restore-backup', page: 'safety', old: 'system', needs: 'admin' },
  { id: 'locked-index', page: 'safety', old: 'protection', expert: true },
  { id: 'older-backup', page: 'safety', old: 'system', expert: true, needs: 'admin' },

  { id: 'connections', page: 'apps', old: 'connections', needs: 'connections' },
  { id: 'stop-connections', page: 'apps', old: 'connections', needs: 'connections' },
  { id: 'n8n', page: 'apps', old: 'mcp', needs: 'desktop' },
  { id: 'other-apps', page: 'apps', old: 'dev-api' },
  { id: 'app-keys', page: 'apps', old: 'dev-api' },
  { id: 'tool-host', page: 'apps', old: 'mcp', expert: true },
  { id: 'builtin-tools', page: 'apps', old: 'mcp', expert: true },
  { id: 'tool-servers', page: 'apps', old: 'mcp', expert: true, needs: 'desktop' },
  { id: 'mcpb-file', page: 'apps', old: 'connections', expert: true, needs: 'connections' },
  { id: 'call-log', page: 'apps', old: 'connections', expert: true, needs: 'connections' },
  { id: 'app-addresses', page: 'apps', old: 'dev-api', expert: true },

  { id: 'phone', page: 'phone', old: 'phone', needs: 'phone' },
  { id: 'pair-phone', page: 'phone', old: 'phone', needs: 'phone' },
  { id: 'paired-phones', page: 'phone', old: 'phone', needs: 'phone' },
  { id: 'phone-away', page: 'phone', old: 'phone', needs: 'phone' },
  { id: 'phone-direct', page: 'phone', old: 'phone', expert: true, needs: 'phone' },
  { id: 'router-port', page: 'phone', old: 'phone', expert: true, needs: 'phone' },

  { id: 'username', page: 'account', old: 'account' },
  { id: 'password', page: 'account', old: 'account' },

  { id: 'updates', page: 'about', old: 'about', needs: 'desktop' },
  { id: 'version', page: 'about', old: 'about' },
  { id: 'contact', page: 'about', old: 'about' },
];

export const settingById = (id) => SETTINGS.find((s) => s.id === id) || null;

/** The settings that exist here. have: { desktop, web, connections, phone, admin, speech, voices } (missing = not there) */
export const settingsHere = (have) => SETTINGS.filter((s) => (s.needs || '').split(' ').every((n) => !n || (have && have[n])));
