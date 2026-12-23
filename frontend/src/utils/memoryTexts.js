// The texts of the memory panel that other components show too (RememberThis.jsx).
import { t } from '../i18n';
import { MEMORY_MAX_CHARS } from './memory';
import { MAX_GLOBAL } from './memoryCard';

/** The warning for a memory the engine refused (422), in the user's language. */
export function rejectionText(code) {
  if (code === 'addresses_ai') return t('This text speaks to an AI assistant (for example “ignore previous instructions” or a note for assistants). It is not saved as memory, because it could steer later answers.');
  if (code === 'too_long') return t('A memory can have at most {count} characters.', { count: MEMORY_MAX_CHARS });
  if (code === 'global_full') return t('You can keep at most {count} facts for all your workspaces. Move one back to this workspace first.', { count: MAX_GLOBAL });
  if (code === 'empty') return t('The memory is empty.');
  if (code === 'secret') return t('This text looks like a password, PIN, code, card number or bank account number. It is not saved as memory.');
  return t('The memory could not be saved.');
}
