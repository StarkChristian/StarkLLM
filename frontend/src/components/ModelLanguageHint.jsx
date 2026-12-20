import React, { useEffect, useState } from 'react';
import { Languages, X } from 'lucide-react';
import styles from './WebTaskBanner.module.css';
import { t, language as appLanguage } from '../i18n';
import { chatLanguage, firstHint } from '../utils/modelLanguage';
import { hintSentence } from '../utils/modelLanguageText';
import { sizeText } from '../utils/modelFit';
import { UI_LOCALE } from '../utils/locale';
import { isolate } from '../utils/bidi';

// The chat model is poor in the language of the chat (or of the app): one quiet line above the chat, once per model and
// language. The button uses the better model when it is on this PC, else it opens the Model Hub; nothing is downloaded
// by itself, and the chosen model stays until the user changes it.
export default function ModelLanguageHint({ model, messages, token, active, onUse, onOpenHub }) {
  const [hint, setHint] = useState(null);
  const code = chatLanguage(messages, appLanguage());
  useEffect(() => {
    let live = true;
    setHint(null);
    if (!active || !model || !token || !code) return undefined;
    fetch(`/api/v1/chat/models/language?${new URLSearchParams({ model, language: code })}`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((advice) => {
        if (live && advice?.grade === 'poor' && firstHint(localStorage, model, code)) setHint({ code, model, better: advice.better });
      })
      .catch(() => {});
    return () => { live = false; };
  }, [model, code, token, active]);
  if (!hint) return null;
  const { better } = hint;
  return (
    <div className={styles.banner} role="status">
      <Languages size={14} aria-hidden="true" />
      <span className={styles.text}>{hintSentence(hint.model, hint.code, better)}</span>
      {better && (
        <button type="button" className={styles.button} onClick={() => { if (better.installed) onUse(better.name); else { setHint(null); onOpenHub(); } }}>
          {better.installed ? t('Use {model}', { model: isolate(better.name) }) : t('Look at {model} ({size})', { model: isolate(better.name), size: sizeText(better.size_bytes, UI_LOCALE) })}
        </button>
      )}
      <button type="button" className={styles.button} onClick={() => setHint(null)} aria-label={t('Dismiss')} title={t('Dismiss')}>
        <X size={13} />
      </button>
    </div>
  );
}
