// The words of Settings > Protection for the app lock (desktop/hello-lock.js): what went wrong, in plain words.
// On a Mac the texts about Windows Hello become Touch ID texts (i18n/mac/texts.json).
import { t } from '../i18n';

export function appLockProblem(code) {
  switch (code) {
    case 'not-set-up': return t('Windows Hello is not set up on this computer. Set it up in Windows Settings > Accounts > Sign-in options, then turn this on.');
    case 'canceled': return t('Windows Hello did not confirm. Nothing was changed.');
    case 'busy': return t('Busy. Try again in a moment.');
    case 'too-many': return t('Too many tries. Try again later.');
    case 'blocked': return t('The lock is turned off on this computer by your organisation.');
    case 'locked': return t('Unlock StarkLLM first.');
    default: return t('Something went wrong. Nothing was changed.');
  }
}
