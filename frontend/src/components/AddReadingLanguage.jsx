import React, { useState } from 'react';
import { Download, Loader, Check } from 'lucide-react';
import { t } from '../i18n';
import { UI_LOCALE } from '../utils/locale';
import { ocrLanguageName, ocrFailure, ocrFailureDetail, languagesWith } from '../utils/ocrLanguages';
import { failureText } from '../utils/ocrFailureText';
import styles from './PictureNote.module.css';

// The buttons of a reading hint (PictureNote): download the reading file of one of the languages, or turn on one that is
// here already. Only a click starts a download. The engine lets only the administrator do it and says so.
export default function AddReadingLanguage({ hint, token, onAdded }) {
  const [busy, setBusy] = useState(null);
  const [failure, setFailure] = useState(null);

  const ask = async (url, options) => {
    const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
    const res = await fetch(url, { ...options, headers });
    const body = await res.json().catch(() => ({}));
    if (!res.ok || !body.catalog) throw Object.assign(new Error('refused'), { status: res.status, detail: body.detail });
    return body;
  };

  const add = async (code) => {
    setBusy(code);
    setFailure(null);
    let installing = hint.state === 'missing';
    try {
      const info = installing
        ? await ask(`/api/v1/ocr/languages/${code}/install`, { method: 'POST' })
        : await ask('/api/v1/ocr/languages', { method: 'GET' });
      installing = false;
      const languages = languagesWith(info.wanted, code, info.max_languages);
      if (!languages) {
        setFailure(t('The language is installed, but {count} languages are turned on already. Turn one off in Settings > Reading photos and scans first.', { count: info.max_languages }));
        return;
      }
      await ask('/api/v1/ocr/languages', { method: 'PUT', body: JSON.stringify({ languages }) });
      onAdded(code);
    } catch (err) {
      setFailure(failureText(ocrFailure(err.status || 0, err.detail, installing), ocrFailureDetail(err.detail)));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div>
      <div className={styles.buttons}>
        {(hint.languages || []).map((code) => {
          const language = ocrLanguageName(code, UI_LOCALE, code);
          return (
            <button key={code} type="button" className={styles.open} disabled={busy !== null} onClick={() => add(code)}>
              {busy === code ? <Loader size={13} className="spinner" /> : hint.state === 'missing' ? <Download size={13} /> : <Check size={13} />}
              {' '}{hint.state === 'missing' ? t('Download {language}', { language }) : t('Turn on {language}', { language })}
            </button>
          );
        })}
      </div>
      {failure && <p role="alert" className={styles.failure}>{failure}</p>}
    </div>
  );
}
