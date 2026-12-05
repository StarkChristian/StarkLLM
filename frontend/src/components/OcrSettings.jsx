import React, { useEffect, useState } from 'react';
import { ScanText, Download, Trash2, Loader, CheckCircle } from 'lucide-react';
import styles from './Settings.module.css';
import own from './OcrSettings.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { UI_LOCALE, list } from '../utils/locale';
import { ocrLanguageName, ocrFailure, ocrFailureDetail } from '../utils/ocrLanguages';

function failureText(kind, detail) {
  switch (kind) {
    case 'admin': return t('Only the administrator of this StarkLLM can add languages.');
    case 'offline': return t('Fully offline mode is on, so no language can be downloaded now. You can turn it off in Settings > Privacy & network.');
    case 'no_ocr': return t('Text recognition is not available on this installation. Pictures are described by the image model instead.');
    case 'not_installed': return t('A chosen language is not installed yet. Download it first.');
    case 'download': return detail
      ? t('The language could not be downloaded ({error}). Check the internet connection and try again.', { error: detail })
      : t('The language could not be downloaded. Check the internet connection and try again.');
    case 'unreachable': return t('Cannot reach StarkLLM backend. Make sure the server is running.');
    default: return detail ? t('That did not work: {message}', { message: detail }) : t('That did not work. Please try again.');
  }
}

// The languages photos and scans are read in (Tesseract, on this PC). English and German come with the program; any
// other language is a download of a few MB, only when asked here. Changing languages is for the administrator.
export default function OcrSettings({ token }) {
  const toast = useToast();
  const headers = { Authorization: `Bearer ${token}` };
  const [info, setInfo] = useState(null);
  const [chosen, setChosen] = useState([]);
  const [busy, setBusy] = useState(null); // code being downloaded, or 'save'
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState(null); // { key, text } of the last click that did not work, shown next to its button

  const take = (body) => {
    setInfo(body);
    setChosen(body.wanted);
  };

  const load = async () => {
    try {
      const res = await fetch('/api/v1/ocr/languages', { headers });
      if (!res.ok) throw new Error(String(res.status));
      take(await res.json());
    } catch (_) {
      toast.error(t('Could not load the reading languages.'));
    }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const call = async (url, options, key) => {
    setBusy(key);
    setFailure(null);
    let kind = 'unreachable'; // until an answer is here
    let detail = '';
    try {
      const res = await fetch(url, { ...options, headers: { ...headers, 'Content-Type': 'application/json' } });
      const body = await res.json().catch(() => ({}));
      if (res.ok && body.catalog) {
        take(body);
        return true;
      }
      kind = ocrFailure(res.status, body.detail, options.method === 'POST');
      detail = ocrFailureDetail(body.detail);
    } catch (_) {
      // no answer at all
    } finally {
      setBusy(null);
    }
    const text = failureText(kind, detail);
    setFailure({ key, text });
    toast.error(text);
    return false;
  };

  const toggle = (code) => {
    setSaved(false);
    setChosen((now) => (now.includes(code) ? now.filter((c) => c !== code) : [...now, code].slice(0, info?.max_languages || 4)));
  };

  const save = async () => {
    if (await call('/api/v1/ocr/languages', { method: 'PUT', body: JSON.stringify({ languages: chosen }) }, 'save')) setSaved(true);
  };

  if (!info) return <div className={styles.panel}><Loader size={18} className="spinner" /></div>;

  // the languages are shared by every account, so only the administrator changes them; older engines do not say who asks
  const canManage = info.can_manage !== false;
  const download = (lang) => {
    // the button of another account explains itself: the engine would answer 403
    if (!canManage) setFailure({ key: lang.code, text: failureText('admin') });
    else call(`/api/v1/ocr/languages/${lang.code}/install`, { method: 'POST' }, lang.code);
  };

  return (
    <div className={styles.panel}>
      <div className={styles.panelHeader}>
        <ScanText size={24} className={styles.panelIcon} />
        <h2>{t('Reading photos and scans')}</h2>
      </div>
      <p className={styles.panelDesc}>
        {t('StarkLLM reads photos of letters and scanned pages on this PC. English and German come with the program. For other languages, download the language first; this is the only time something is fetched from the internet, and nothing about you or your documents is sent.')}
      </p>
      {!info.available && (
        <p className={styles.panelDesc}>{t('Text recognition is not available on this installation. Pictures are described by the image model instead.')}</p>
      )}
      {info.missing.length > 0 && (
        <p className={own.warn}>{t('Not installed: {codes}. They are skipped.', { codes: list(info.missing.map((c) => ocrLanguageName(c, UI_LOCALE, c))) })}</p>
      )}
      {!canManage && (
        <p className={own.warn}>{t('Only the administrator of this StarkLLM (its first account) can add languages or choose which ones are read. Please ask them.')}</p>
      )}
      {canManage && info.offline && (
        <p className={own.warn}>{failureText('offline')}</p>
      )}
      <ul className={own.list}>
        {info.catalog.map((lang) => (
          <li key={lang.code} className={own.row}>
            <label className={own.name}>
              <input
                type="checkbox"
                checked={chosen.includes(lang.code)}
                disabled={!lang.installed || busy !== null || !canManage}
                onChange={() => toggle(lang.code)}
              />
              <span>{ocrLanguageName(lang.code, UI_LOCALE, lang.name)}</span>
              <code>{lang.code}</code>
            </label>
            {lang.installed ? (
              lang.downloaded && canManage ? (
                <button className={own.small} disabled={busy !== null} onClick={() => call(`/api/v1/ocr/languages/${lang.code}`, { method: 'DELETE' }, lang.code)} title={t('Remove')}>
                  <Trash2 size={14} /> {t('Remove')}
                </button>
              ) : (
                <span className={own.state}>{lang.bundled ? t('Comes with StarkLLM') : t('Installed')}</span>
              )
            ) : (
              <button className={own.small} disabled={busy !== null || !info.available} onClick={() => download(lang)} title={canManage ? undefined : failureText('admin')}>
                {busy === lang.code ? <Loader size={14} className="spinner" /> : <Download size={14} />} {t('Download')}
              </button>
            )}
            {lang.code === failure?.key && <p className={own.failure} role="alert">{failure.text}</p>}
          </li>
        ))}
      </ul>
      <button className="btn-primary" onClick={save} disabled={busy !== null || chosen.length === 0 || !info.available || !canManage}>
        {saved ? <><CheckCircle size={14} /> {t('Saved')}</> : t('Save languages')}
      </button>
      {failure?.key === 'save' && <p className={own.failure} role="alert">{failure.text}</p>}
      <p className={styles.panelDesc}>{t('Up to {count} languages at once: more make reading slower and less sure. A page is read again only when you add it again.', { count: info.max_languages })}</p>
    </div>
  );
}
