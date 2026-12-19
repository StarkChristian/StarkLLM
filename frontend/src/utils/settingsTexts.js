// The names of the single settings (utils/settingsRegister.js) and the everyday words the search finds them by.
// id: [name, search words, technical words that are the same in every language]. The name is the one the page shows.
import { t } from '../i18n';

// The word experts know a setting by, small under its name; the same in every language.
export const TECHNICAL = {
  temperature: 'Temperature',
  'top-p': 'Top P',
  'max-tokens': 'Max Tokens',
  'context-size': 'Context size',
};

export const SETTING_TEXT = {
  theme: [t('Colour theme'), t('dark, light, colours, night, background, design'), 'theme'],
  'font-size': [t('Font Size'), t('text size, letters, bigger, smaller, zoom'), 'font'],
  lucy: [t('Show Lucy, the helper robot'), t('robot, figure, mascot, help')],
  language: [t('Language'), t('translation, interface, language of the answers'), 'language'],
  calendar: [t('Calendar'), t('date, month, year, Gregorian, Hijri')],
  shortcuts: [t('Keyboard Shortcuts'), t('keys, hotkeys, keyboard'), 'Ctrl'],

  model: [t('AI model'), t('AI model, change the model, faster, better'), 'LLM Ollama qwen llama gemma mistral'],
  'about-you': [t('About you'), t('about me, who I am, my job, my name')],
  instructions: [t('How StarkLLM should answer'), t('tone, style, short answers, polite, how to answer'), 'prompt'],
  'workspace-instructions': [t('Instructions for this workspace'), t('role, only this workspace'), 'system prompt'],
  'long-chats': [t('Summarize long chats automatically'), t('conversation memory, summary, forgets')],
  provider: [t('AI provider'), t('online AI, cloud, address, key, where the AI runs'), 'API key Base URL Model ID OpenAI DeepSeek OpenRouter Groq LM Studio'],
  temperature: [t('Creativity'), t('creative, exact, random'), 'temperature'],
  'top-p': [t('Variety of words'), t('variety of words, random'), 'top_p nucleus sampling'],
  'max-tokens': [t('Longest answer'), t('length of the answer, longest answer, cut off'), 'max_tokens'],
  'summary-at': [t('When a long chat is summarized'), t('conversation memory, summary, forgets'), '%'],
  'keep-turns': [t('Newest questions kept word for word'), t('conversation memory, summary, forgets')],
  'context-size': [t('How much the AI reads at once'), t('context size, memory, slow'), 'context size num_ctx tokens'],
  'reset-model': [t('Back to the usual values'), t('standard values, undo'), 'reset'],

  'reading-languages': [t('Reading photos and scans'), t('text recognition, scanner, photo, language pack'), 'OCR Tesseract'],
  'file-types': [t('Supported File Types'), t('formats, Word, Excel, pictures'), 'PDF DOCX XLSX PPTX EPUB CSV JPG PNG'],
  'letters-folder': [t('Letters from a folder'), t('scanner, watched folder, automatic, import')],
  'letters-mail': [t('Letters from e-mail'), t('mailbox, attachments, import'), 'IMAP mail Gmail Outlook'],
  'letter-details': [t('Your details for letters'), t('sender, name, address, reply letter')],
  reranker: [t('Better search with a reranker (optional)'), t('find better, best passages first'), 'reranker'],
  'hybrid-search': [t('Hybrid Search (Vector + TF-IDF)'), t('search by words and by meaning'), 'hybrid TF-IDF RAG'],
  'query-rewriting': [t('Query Rewriting'), t('search, other words for the question'), 'query rewriting RAG'],
  'context-compression': [t('Context Compression'), t('search, repeated sentences'), 'context compression RAG'],

  'privacy-mode': [t('Privacy mode'), t('internet off, offline, connected, confidential, data protection')],
  'mode-blocks': [t('What each mode blocks'), t('what is switched off, table')],
  'site-rules': [t('Rules for websites in web tasks'), t('bank, allowed sites, blocked sites, browser'), 'Lucy'],
  'cookie-banners': [t('Cookie banners in web tasks'), t('accept, only necessary, websites'), 'cookies'],
  terminal: [t('Show the terminal in the + menu'), t('command line, commands, project folder'), 'terminal PowerShell'],
  'local-tools': [t('Local tools on this PC'), t('address of this PC, allow a page'), 'localhost 127.0.0.1'],
  'scheduled-tasks': [t('Scheduled web tasks'), t('every day, every week, automatic')],
  'connection-log': [t('List of all connections'), t('internet, what was sent, blocked, log'), 'CSV JSON'],
  'browser-data': [t('Delete its cookies and sign-ins'), t('browser data, sign out, history'), 'cookies Lucy'],

  protection: [t('Protection'), t('encryption, lock documents, safe')],
  'recovery-key': [t('Your recovery key'), t('lost key, new PC, unlock')],
  passphrase: [t('Start-up passphrase'), t('password, ask at the start')],
  'drive-encryption': [t('Windows drive encryption (recommended as well)'), t('disk, device encryption'), 'BitLocker'],
  'automatic-backup': [t('Automatic backup'), t('save everything, every week, copy, USB'), 'backup'],
  'make-backup': [t('Make a backup'), t('save everything, copy, file, export'), 'backup'],
  'test-backup': [t('Test a backup file'), t('check the file, does it work'), 'backup'],
  'restore-backup': [t('Restore from a backup'), t('bring back, new PC, move, import'), 'backup'],
  'locked-index': [t('Locked search index'), t('encryption, file names')],
  'older-backup': [t('Older backup (.zip)'), t('save everything, copy, file, export'), 'backup zip'],

  connections: [t('Connections'), t('calendar, files, mail, programs, connect'), 'MCP'],
  'stop-connections': [t('Stop all connections'), t('emergency, switch off, tools'), 'MCP'],
  n8n: [t('Your own n8n'), t('workflow, automation, backups of workflows'), 'n8n'],
  'other-apps': [t('Allow other apps'), t('other programs, editor, assistant, use StarkLLM'), 'API VS Code Cursor Claude'],
  'app-keys': [t('Keys'), t('create a key, delete a key, program'), 'API key'],
  'tool-host': [t('Enable Local MCP Host'), t('tools of the AI, allow'), 'MCP'],
  'builtin-tools': [t('Active Read-Only Tools'), t('list files, search, read a passage'), 'list_workspace_files search_local_kb fetch_cited_chunk'],
  'tool-servers': [t('Tool servers (MCP) on this PC'), t('own server, add a program'), 'MCP npx'],
  'mcpb-file': [t('Install from a .mcpb file'), t('bundle, package, install'), 'mcpb dxt'],
  'call-log': [t('Show the call log'), t('what the tools did, log')],
  'app-addresses': [t('Addresses'), t('set up a program, configuration'), 'MCP OpenAI API base URL VS Code Cursor Claude Desktop Python'],

  phone: [t('Allow a phone on the home network'), t('mobile, smartphone, app, home network'), 'Android iPhone'],
  'pair-phone': [t('Pair a phone'), t('QR code, connect, new phone'), 'QR'],
  'paired-phones': [t('Paired phones'), t('what a phone may do, remove, rights')],
  'phone-away': [t('Phones away from home'), t('on the way, mobile network, outside'), 'relay'],
  'phone-direct': [t('Try a direct connection first (faster; the relay stays the fallback)'), t('faster, without relay'), 'IPv6 UDP'],
  'router-port': [t('Open a port on the router for direct connections (UPnP / NAT-PMP)'), t('router, port'), 'UPnP NAT-PMP'],

  username: [t('Username'), t('user, name, who')],
  password: [t('Change Password'), t('sign in, login, new password')],

  updates: [t('Check for updates'), t('new version, download, latest'), 'update'],
  version: [t('Version'), t('licence, open source, free'), 'Apache'],
  contact: [t('Contact'), t('e-mail, website, support, address')],
};
