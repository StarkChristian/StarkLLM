// The texts of the Scan window (components/ScanDialog.jsx): one sentence for each error code of the engine
// (backend/app/services/escl_client.py ScannerError, api/scanner.py) and the name of a scanned letter.
import { t } from '../i18n';
import { UI_LOCALE } from './locale';

const ERROR_TEXT = {
  offline: () => t('StarkLLM is set to Offline or Confidential. Switch to Connected to use the scanner on your home network.'),
  not_home_network: () => t('This address is not on your home network.'),
  unreachable: () => t('The scanner does not answer. Is it switched on and on the same network as this computer?'),
  timeout: () => t('The scanner took too long to answer.'),
  busy: () => t('The scanner is busy. Please try again in a moment.'),
  jam: () => t('Paper jam in the scanner.'),
  empty: () => t('The feeder is empty. Put the pages in and scan again.'),
  open: () => t('The lid or the feeder of the scanner is open.'),
  no_pages: () => t('The scanner sent no page.'),
  too_large: () => t('A page was too large.'),
  too_many_pages: () => t('This scan has the most pages a letter can have. Add it first.'),
  certificate_changed: () => t('The scanner identifies itself differently than before. If you replaced or reset it, remove it and add it again.'),
  admin: () => t('Only the administrator of this StarkLLM can add or remove a scanner.'),
  ended: () => t('This scan has ended. Please start again.'),
};

/** The sentence for an error code of the engine (api/scanner.py, ScannerError codes). */
export function errorText(code) {
  return (ERROR_TEXT[code] || (() => t('The scanner sent an answer StarkLLM cannot use.')))();
}

/** "Scan 25.12.2026 14.30" in the language of the app (the engine makes a file name of it). */
export function defaultName(when = new Date()) {
  const date = when.toLocaleDateString(UI_LOCALE, { year: 'numeric', month: '2-digit', day: '2-digit' });
  // a file name cannot hold ":", so 14:30 is written 14.30
  const time = when.toLocaleTimeString(UI_LOCALE, { hour: '2-digit', minute: '2-digit' }).replace(/:/g, '.');
  return t('Scan {date} {time}', { date, time });
}
