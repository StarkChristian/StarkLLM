import { t } from '../i18n';

// Texts of the engine (backend/app) that are shown to the user, in the user's language; others stay as they are. Some stand
// behind a sentence of another part ("Could not fetch URL: ..."): what is known of the text is replaced.
const FIXED = () => ({
  'The file is too large when unpacked.': t('The file is too large when unpacked.'),
  'The file is damaged or not a real Office file.': t('The file is damaged or not a real Office file.'),
  'The picture is too large.': t('The picture is too large.'),
  'The page redirects too often.': t('The page redirects too often.'),
  'The page leads to an address that is not a web page.': t('The page leads to an address that is not a web page.'),
  'This model runs online, not on your computer. Questions from the phone are answered only by models on the computer. Choose another model.':
    t('This model runs online, not on your computer. Questions from the phone are answered only by models on the computer. Choose another model.'),
  'The backup could not be brought to this version. Nothing was changed.': t('The backup could not be brought to this version. Nothing was changed.'),
  'The backup was put in place, but the database could not be brought to this version. Restart StarkLLM.':
    t('The backup was put in place, but the database could not be brought to this version. Restart StarkLLM.'),
  'The database could not be brought to this version. Restart StarkLLM.': t('The database could not be brought to this version. Restart StarkLLM.'),
  'Another account of this computer uses this folder or a folder in it.': t('Another account of this computer uses this folder or a folder in it.'),
  'Only the administrator of this computer may download or delete models.': t('Only the administrator of this computer may download or delete models.'),
  'Only the administrator of this computer may clear the list of connections.': t('Only the administrator of this computer may clear the list of connections.'),
  'Only the administrator of this computer may change the local tools.': t('Only the administrator of this computer may change the local tools.'),
  'The page leads to this computer or the home network.': t('The page leads to this computer or the home network.'),
  'Another PDF file is being read and takes very long. Please try again later.': t('Another PDF file is being read and takes very long. Please try again later.'),
  'Accounts exist on this computer; sign in.': t('Accounts exist on this computer; sign in.'),
  'This PDF file is incomplete or damaged: its end is missing. Please get the file again.': t('This PDF file is incomplete or damaged: its end is missing. Please get the file again.'),
  'The API key has characters that no key has. Enter it again in the model settings.': t('The API key has characters that no key has. Enter it again in the model settings.'),
  'The search index is in use right now, so no backup was made. Please try again in a moment.': t('The search index is in use right now, so no backup was made. Please try again in a moment.'),
  'The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and open it again: it then checks and repairs the search index. After that, make the backup again.':
    t('The search index seems to be damaged, so no backup was made. Please close StarkLLM completely and open it again: it then checks and repairs the search index. After that, make the backup again.'),
  'The search index is damaged and could not be repaired, so this kind of backup is not possible. Please make an encrypted backup (Settings > Backup & Restore): it works without the search index.':
    t('The search index is damaged and could not be repaired, so this kind of backup is not possible. Please make an encrypted backup (Settings > Backup & Restore): it works without the search index.'),
  'This can only be done in the StarkLLM window on this computer.': t('This can only be done in the StarkLLM window on this computer.'),
});
const PATTERNS = [
  [/Too many wrong passwords\. Please wait (\d+) seconds\./, (m) => t('Too many wrong passwords. Please wait {n} seconds.', { n: m[1] })],
  [/The page is larger than (\d+) MB\./, (m) => t('The page is larger than {mb} MB.', { mb: m[1] })],
  [/The server did not finish its answer within (\d+) seconds\./, (m) => t('The server did not finish its answer within {n} seconds.', { n: m[1] })],
  [/Model '[^'\n]*' runs online, not on your (?:PC|computer)\. Questions from the phone are answered only by models on the (?:PC|computer)\. Choose another model\./,
    () => t('This model runs online, not on your computer. Questions from the phone are answered only by models on the computer. Choose another model.')],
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
