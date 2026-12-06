import { t } from '../i18n';
import { engineText } from './engineTexts';

// Texts of the engine about a document that could not be read, in the user's language (others stay as they are).
const INTERRUPTED = 'Reading this file was interrupted several times. It may be too large for this PC. Press "Re-index" to try again.';

export function indexingError(text) {
  if (text === INTERRUPTED) return t('Reading this file was interrupted several times. It may be too large for this PC. Press “{button}” to try again.', { button: t('Re-index') });
  return engineText(text);
}
