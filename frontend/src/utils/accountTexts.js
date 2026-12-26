import { t } from '../i18n';

// What the engine says about a new account (backend/app/api/auth.py), in the user's language.
export const LOCAL_FIRST = 'First choose a password for the account "local" of this computer.';
const EXAMPLE_KEY = 'This engine runs with a published example key';
const INVISIBLE_NAME = 'The name contains characters that cannot be seen. Please type it without them.';
const WINDOW_ONLY = 'Accounts are created in the StarkLLM window on this computer.';

export function accountError(detail) {
  const text = typeof detail === 'string' ? detail : '';
  const command = (text.match(/docker compose .*$/) || [''])[0];
  const withCommand = command ? ' ' + t('Without the desktop app, use this command: {command}', { command }) : '';
  if (text.startsWith(LOCAL_FIRST)) return t('First choose a password for the account “local” of this computer. With a second account, StarkLLM asks for a password when it opens.') + withCommand;
  if (text.startsWith(EXAMPLE_KEY)) return t('This StarkLLM runs with the published example key (SECRET_KEY). Set a key of your own before you keep personal documents in it.') + withCommand;
  if (text === INVISIBLE_NAME) return t('The name contains characters that cannot be seen. Please type it without them.');
  if (text.startsWith(WINDOW_ONLY)) return t('Accounts are created in the StarkLLM window on this computer.') + withCommand;
  return text;
}
