import React from 'react';
import { systemVoicePlace } from '../utils/speech';
import { t } from '../i18n';

// For a language StarkLLM has no voice for: what the computer itself offers, and where. Windows and macOS differ.
export default function SystemVoiceHint({ language }) {
  switch (systemVoicePlace(language)) {
    case 'mac': return t('Your Mac has one: open System Settings > Accessibility > Read & Speak (before macOS 26: Spoken Content), click the (i) next to “System voice”, choose the language and click a voice. Then start StarkLLM again and it reads with it.');
    case 'windows': return t('Windows has one: open Settings > Time & language > Speech > Manage voices > Add voices. Then start StarkLLM again and it reads with it.');
    case 'windows-none': return t('Windows has no voice for this language either.');
    default: return t('If you add one in the settings of your computer, StarkLLM reads with it.');
  }
}
