import { t } from '../i18n';

// Texts of the engine (backend/app) that are shown to the user, in the user's language; others stay as they are. Some stand
// behind a sentence of another part ("Could not fetch URL: ..."): what is known of the text is replaced.
const FIXED = () => ({
  'The file is too large when unpacked.': t('The file is too large when unpacked.'),
  'The file is damaged or not a real Office file.': t('The file is damaged or not a real Office file.'),
  'The picture is too large.': t('The picture is too large.'),
  'The page redirects too often.': t('The page redirects too often.'),
  'The page leads to an address that is not a web page.': t('The page leads to an address that is not a web page.'),
  'This model runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model.':
    t('This model runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model.'),
  'The backup could not be brought to this version. Nothing was changed.': t('The backup could not be brought to this version. Nothing was changed.'),
  'The backup was put in place, but the database could not be brought to this version. Restart StarkLLM.':
    t('The backup was put in place, but the database could not be brought to this version. Restart StarkLLM.'),
  'The database could not be brought to this version. Restart StarkLLM.': t('The database could not be brought to this version. Restart StarkLLM.'),
  'Another account of this PC uses this folder or a folder in it.': t('Another account of this PC uses this folder or a folder in it.'),
  'Only the administrator of this PC may download or delete models.': t('Only the administrator of this PC may download or delete models.'),
  'Only the administrator of this PC may clear the list of connections.': t('Only the administrator of this PC may clear the list of connections.'),
  'Only the administrator of this PC may change the local tools.': t('Only the administrator of this PC may change the local tools.'),
  'The page leads to this PC or the home network.': t('The page leads to this PC or the home network.'),
  'Another PDF file is being read and takes very long. Please try again later.': t('Another PDF file is being read and takes very long. Please try again later.'),
  'Accounts exist on this PC; sign in.': t('Accounts exist on this PC; sign in.'),
  'This PDF file is incomplete or damaged: its end is missing. Please get the file again.': t('This PDF file is incomplete or damaged: its end is missing. Please get the file again.'),
  'The API key has characters that no key has. Enter it again in the model settings.': t('The API key has characters that no key has. Enter it again in the model settings.'),
  'The search index is in use right now, so no backup was made. Please try again in a moment.': t('The search index is in use right now, so no backup was made. Please try again in a moment.'),
  'The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and open it again: it then checks and repairs the search index. After that, make the backup again.':
    t('The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and open it again: it then checks and repairs the search index. After that, make the backup again.'),
  'The search index is damaged and could not be repaired, so this kind of backup is not possible. Please make an encrypted backup (Settings > Backup & Restore): it works without the search index.':
    t('The search index is damaged and could not be repaired, so this kind of backup is not possible. Please make an encrypted backup (Settings > Backup & Restore): it works without the search index.'),
  'This can only be done in the StarkLLM window on this PC.': t('This can only be done in the StarkLLM window on this PC.'),
});
const PATTERNS = [
  [/Too many wrong passwords\. Please wait (\d+) seconds\./, (m) => t('Too many wrong passwords. Please wait {n} seconds.', { n: m[1] })],
  [/The page is larger than (\d+) MB\./, (m) => t('The page is larger than {mb} MB.', { mb: m[1] })],
  [/The server did not finish its answer within (\d+) seconds\./, (m) => t('The server did not finish its answer within {n} seconds.', { n: m[1] })],
  [/Model '[^'\n]*' runs online, not on your PC\. Questions from the phone are answered only by models on the PC\. Choose another model\./,
    () => t('This model runs online, not on your PC. Questions from the phone are answered only by models on the PC. Choose another model.')],
  [/A restore was interrupted and these files are in use: (.+?)\. Close the programs that use them and start StarkLLM again\./,
    (m) => t('A restore was interrupted and these files are in use: {files}. Close the programs that use them and start StarkLLM again.', { files: m[1] })],
];

export function engineText(text) {
  if (typeof text !== 'string') return text;
  // a detail of the engine: only the known sentence, in place of the English one before it as well
  for (const [english, shown] of Object.entries(FIXED())) {
    if (text === english) return shown;
    if (text.endsWith(': ' + english)) return shown;
  }
  for (const [pattern, shown] of PATTERNS) {
    const m = text.match(pattern);
    if (m) return m.index === 0 ? text.replace(m[0], () => shown(m)) : shown(m);
  }
  return text;
}

// An error of the engine with a code (backend/app/core/user_error.py): the answer is { detail, code, params }. The code
// chooses the sentence, in the user's language; `detail` stays English for logs and other programs. A new sentence
// of the engine that the user can see gets a code there and a line here (npm run i18n:check fails without it).
const CODED = {
  username_reserved: () => t('This username is reserved'),
  username_taken: () => t('Username already registered'),
  wrong_login: () => t('Incorrect username or password'),
  wrong_current_password: () => t('The current password is not correct.'),
  account_has_password: () => t('This account has a password; sign in.'),
  backup_gone: () => t('The backup is no longer here. Make a new one.'),
  chat_summary_empty: () => t('The AI model gave an empty summary. Please try again.'),
  ollama_failed: (p) => t('The AI model did not answer (Ollama): {error}', p),
  chat_summary_failed: (p) => t('The summary could not be made: {error}', p),
  summary_missing: () => t('This chat has no summary.'),
  summary_failed: () => t('The summary could not be made. Please try again in a moment.'),
  summary_nothing_before: () => t('There is nothing before this message to summarise.'),
  summary_running: () => t('A summary of this chat is being made already.'),
  too_many_pins: () => t('Too many pins in this chat. Unpin one first.'),
  market_off: () => t('Live market prices are off. Turn them on in the widget to allow this request to the internet.'),
  dates_index_unreadable: () => t('The search index could not be read, so dates are missing. Close StarkLLM and open it again.'),
  reminders_limit: (p) => t('Reminders: at most {max}, each 0 to {days} days before.', p),
  market_failed: (p) => t('The market prices could not be fetched: {error}', p),
  file_type_unsupported: (p) => t('Files of the type “.{type}” cannot be read. Allowed types: {allowed}', p),
  file_too_large: (p) => t('The file is too large ({size} MB). The largest allowed size is {max} MB.', p),
  upload_empty: () => t('The file is empty (0 bytes).'),
  url_invalid: () => t('This is not a web address. It must begin with http:// or https://'),
  webpage_no_text: () => t('The web page contains no text.'),
  page_no_text: () => t('The page contains no text to keep.'),
  youtube_address_invalid: () => t('This is not a YouTube address. Please enter a video link or a video ID.'),
  transcript_empty: () => t('The transcript is empty.'),
  github_address_invalid: () => t('This is not a GitHub repository. Write it like this: https://github.com/owner/repo or owner/repo'),
  github_empty: () => t('The repository is empty.'),
  github_no_text: () => t('No readable text or code files found in this repository.'),
  github_files_failed: () => t('The files of the repository could not be fetched.'),
  note_empty: () => t('The note is empty.'),
  original_file_gone: () => t('The original file is no longer on this PC. Delete this entry and upload the file again.'),
  shared_delete_refused: () => t('In a shared workspace only the owner and the person who added a document can delete it.'),
  file_save_failed: (p) => t('The file could not be saved: {error}', p),
  url_fetch_failed: (p) => t('The page could not be fetched: {error}', p),
  transcript_failed: (p) => t('The transcript could not be read: {error}', p),
  github_unreachable: (p) => t('Could not connect to GitHub: {error}', p),
  github_tree_failed: (p) => t('The file list of the branch “{branch}” could not be fetched: {error}', p),
  github_not_found: (p) => t('The GitHub repository “{owner}/{repo}” was not found or is private.', p),
  youtube_no_transcript: () => t('This YouTube video has no subtitles or transcript.'),
  github_rate_limit: () => t('GitHub allows no more requests right now. Please wait a moment and try again.'),
  github_error: (p) => t('GitHub answered with an error ({status}).', p),
  kb_path_missing: (p) => t('The folder “{path}” does not exist.', p),
  kb_not_folder: (p) => t('“{path}” is not a folder.', p),
  kb_is_file: (p) => t('“{path}” is a file, not a folder.', p),
  kb_folder_registered: () => t('This folder has been added already.'),
  kb_document_failed: (p) => t('The document could not be read: {error}', p),
  kb_no_permission: (p) => t('StarkLLM is not allowed to read “{path}”.', p),
  kb_delete_refused: () => t('The folder could not be removed.'),
  kb_delete_failed: () => t('The folder could not be removed.'),
  kb_scan_failed: (p) => t('The folder could not be read: {error}', p),
  kb_sync_failed: (p) => t('The folder could not be read: {error}', p),
  kb_index_failed: (p) => t('The folder could not be read: {error}', p),
  servers_too_many: () => t('The list of servers is too long.'),
  local_tools_off: () => t('The local tools are turned off in Settings.'),
  meeting_needs_consent: () => t('Please confirm that everyone in the meeting agreed to be recorded.'),
  meeting_empty: () => t('Nothing was recorded.'),
  meeting_audio_deleted: () => t('The audio of this meeting was deleted.'),
  meeting_being_written: () => t('The meeting is still being written down.'),
  meeting_not_written: () => t('The meeting has not been written down yet.'),
  meeting_task_exists: () => t('The task is already in the list.'),
  earlier_chats_on: () => t('First turn off “Look into earlier chats”.'),
  model_delete_failed: (p) => t('The model {model} could not be deleted.', p),
  migration_running: () => t('The data is being changed already. Please wait until it is finished.'),
  key_wrong: () => t('This is not the key your protected data was locked with.'),
  key_invalid: () => t('The key is not valid.'),
  offline_model: () => t('Fully offline mode is on: turn it off in Settings > Privacy and permissions to download the model.'),
  studio_no_documents: () => t('This workspace has no documents. Add documents first.'),
  studio_no_text: () => t('The documents of this workspace contain no text that can be read.'),
  studio_failed: (p) => t('The overview could not be made: {error}', p),
  backup_needs_encrypted: () => t('Protection is on: a plain .zip backup would not contain the key and could not be restored. Please make an encrypted backup instead.'),
  restore_needs_encrypted: () => t('Protection is on: restore an encrypted backup (.starkbackup) instead.'),
  backup_needs_zip: () => t('Please choose a backup file that ends in .zip.'),
  code_too_long: () => t('The code is too long (at most 20000 characters).'),
  backup_bad_database: (p) => t('This is not a backup file: its database cannot be read ({error}).', p),
  backup_table_missing: (p) => t('This is not a backup file: the table “{table}” is missing in it.', p),
  backup_failed: (p) => t('The backup could not be made: {error}', p),
  restore_failed: (p) => t('The backup could not be restored: {error}', p),
  backup_not_zip: () => t('This is not a backup file: it is not a zip file.'),
  backup_no_database: () => t('This is not a backup file: the database is missing in it.'),
  backup_files_locked: () => t('The files of the database are in use, so the backup could not be put in place. Close StarkLLM completely, open it again and try once more.'),
  backup_unsafe: () => t('This backup file cannot be used: it contains a file path that is not allowed.'),
  tax_password_short: (p) => t('The password needs at least {n} characters.', p),
  tax_no_document: () => t('No document is chosen for the package.'),
  tax_too_large: () => t('The documents are larger than 500 MB together. Choose fewer workspaces.'),
  trash_pc_only: () => t('The trash is only on the PC.'),
  trash_gone: () => t('This is no longer in the trash.'),
  language_not_saved: () => t('The language could not be saved.'),
  offline_voice: () => t('Fully offline mode is on, so the voice cannot be fetched now.'),
  folder_watched: () => t('This folder is watched already.'),
  ollama_unreachable: () => t('Could not reach Ollama. Make sure Ollama is installed and running on this computer, then try again.'),
};

/** The text of an error answer of the engine ({ detail, code?, params? }) in the user's language; else `fallback`. */
export function engineError(body, fallback) {
  if (body && typeof body.code === 'string' && Object.hasOwn(CODED, body.code)) {
    const p = body.params && typeof body.params === 'object' ? body.params : {};
    // the reason behind the sentence is a known sentence itself: only that one, as engineText() does
    if (typeof p.error === 'string' && engineText(p.error) !== p.error) return engineText(p.error);
    return CODED[body.code](p);
  }
  const text = body && typeof body.detail === 'string' ? engineText(body.detail) : '';
  return text || fallback;
}
