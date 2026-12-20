import { t } from '../i18n';

// What the pages say about a reading language that could not be added (utils/ocrLanguages.js: ocrFailure).
export function failureText(kind, detail) {
  switch (kind) {
    case 'admin': return t('Only the administrator of this StarkLLM can add languages.');
    case 'offline': return t('Fully offline mode is on, so no language can be downloaded now. You can turn it off in Settings > Privacy and permissions.');
    case 'no_ocr': return t('Text recognition is not available on this installation. Pictures are described by the image model instead.');
    case 'not_installed': return t('A chosen language is not installed yet. Download it first.');
    case 'download': return detail
      ? t('The language could not be downloaded ({error}). Check the internet connection and try again.', { error: detail })
      : t('The language could not be downloaded. Check the internet connection and try again.');
    case 'unreachable': return t('Cannot reach StarkLLM backend. Make sure the server is running.');
    default: return detail ? t('That did not work: {message}', { message: detail }) : t('That did not work. Please try again.');
  }
}
