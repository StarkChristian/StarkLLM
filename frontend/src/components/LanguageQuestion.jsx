import React, { useState } from 'react';
import { Languages } from 'lucide-react';
import styles from './InputBar.module.css';
import { t, language } from '../i18n';
import { SUPPORTED_LANGUAGES } from '../utils/languages';
import { languageLabel } from '../utils/dictation';

// Once, before the first dictation: "Which languages do you speak?" The candidates of the engine (the app, the system
// and its keyboards, the user's chats) are already ticked, so one click is enough. Later: Settings, Language.
export default function LanguageQuestion({ question, onAnswer }) {
  const ui = language();
  const [ticked, setTicked] = useState(question.languages);
  const [shown, setShown] = useState(() => [...new Set([...question.languages, ...SUPPORTED_LANGUAGES.map((l) => l.code)])]);
  const others = (question.supported || []).filter((c) => !shown.includes(c))
    .map((c) => [c, languageLabel(c, ui)]).sort((a, b) => a[1].localeCompare(b[1], ui));
  const toggle = (code) => setTicked((now) => (now.includes(code) ? now.filter((c) => c !== code) : [...now, code]));
  return (
    <div className={styles.languageQuestion} role="group" aria-labelledby="dictation-question">
      <strong id="dictation-question" className={styles.languageTitle}><Languages size={18} aria-hidden="true" /> {t('Which languages do you speak?')}</strong>
      <p>{t('Dictation then recognises which one it is. You can change this later in the settings, under "Languages I speak".')}</p>
      <div className={styles.languageChoices}>
        {shown.map((code) => (
          <label key={code}>
            <input type="checkbox" checked={ticked.includes(code)} onChange={() => toggle(code)} /> <bdi>{languageLabel(code, ui)}</bdi>
          </label>
        ))}
        {others.length > 0 && (
          <select value="" aria-label={t('Add another language…')}
            onChange={(e) => { const code = e.target.value; if (code) { setShown((s) => [...s, code]); toggle(code); } }}>
            <option value="">{t('Add another language…')}</option>
            {others.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select>
        )}
      </div>
      <div className={styles.languageAnswers}>
        <button type="button" className={styles.languageSave} disabled={!ticked.length} onClick={() => onAnswer(ticked)}>{t('Save and dictate')}</button>
        <button type="button" onClick={() => onAnswer(null)}>{t('Skip')}</button>
      </div>
    </div>
  );
}
