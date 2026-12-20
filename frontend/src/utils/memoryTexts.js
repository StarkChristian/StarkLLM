// The texts of the memory panel that other components show too (RememberThis.jsx).
import { t } from '../i18n';
import { MEMORY_MAX_CHARS } from './memory';

/** The warning for a memory the engine refused (422), in the user's language. */
export function rejectionText(code) {
  if (code === 'addresses_ai') return t('This text speaks to an AI assistant (for example “ignore previous instructions” or a note for assistants). It is not saved as memory, because it could steer later answers.');
  if (code === 'too_long') return t('A memory can have at most {count} characters.', { count: MEMORY_MAX_CHARS });
  if (code === 'empty') return t('The memory is empty.');
  return t('The memory could not be saved.');
}
