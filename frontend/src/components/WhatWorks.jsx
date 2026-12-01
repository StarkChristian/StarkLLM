import React, { useCallback, useEffect, useState } from 'react';
import { Check, CircleSlash, Contrast, Download, HelpCircle, Pause } from 'lucide-react';
import styles from './WhatWorks.module.css';
import { t, language, locale } from '../i18n';
import { UI_LOCALE } from '../utils/locale';
import { ocrLanguageName } from '../utils/ocrLanguages';
import { loadWhatWorks } from '../utils/whatWorks';
import PrepareList from './PrepareList';

// Settings > Privacy & network: what works at the connection level in force and, while connected, what will work when it
// is closed and what is missing for that on this PC. The table is the engine's (backend/app/services/what_works.py);
// here are only the words. The state is a word and a sign, never only a colour.

function rowText(key) {
  switch (key) {
    case 'ask': return [t('Questions about your documents'), ''];
    case 'documents': return [t('Adding and reading documents'), ''];
    case 'scans': return [t('Photos and scans'), ''];
    case 'pictures': return [t('Questions about a picture'), ''];
    case 'dates': return [t('Deadlines, reminders and new letters'), ''];
    case 'dictation': return [t('Dictation'), ''];
    case 'meetings': return [t('Recording a meeting'), ''];
    case 'backup': return [t('Backup'), t("A copy in a synced folder is uploaded by that folder's own program.")];
    case 'terminal': return [t('Commands in a project folder'), t('Commands that look like network access are refused. A program you allow can still connect by itself.')];
    case 'phone_home': return [t('Phone at home'), t('The phone keeps your question and sends it when the PC answers again.')];
    case 'phone_away': return [t('Phone away from home'), t('The phone keeps your question and sends it when the PC answers again.')];
    case 'tools': return [t('Connected tools'), t('Stopped. Those that ran start again when you connect.')];
    case 'other_apps': return [t('Other programs with a key'), t('They can still ask StarkLLM. What they do with the answer is up to them.')];
    case 'mail': return [t('Letters from e-mail'), t('Goes on by itself when you connect.')];
    case 'web_schedule': return [t('Repeated web tasks'), t('What is due runs once when you connect.')];
    case 'links': return [t('Reading links, videos and repositories'), ''];
    case 'downloads': return [t('Downloads of models and languages, updates'), ''];
    case 'web': return [t('Web search, web tasks and online AI'), t('Your question is not kept and is not sent later.')];
    default: return [key, ''];
  }
}

export function partName(part, info) {
  switch (part) {
    case 'chat_model': return t('AI model for chat');
    case 'search_model': return t('search model');
    case 'image_model': return t('model for pictures');
    case 'ocr': return t('text recognition');
    case 'ocr_language': return t('scan language: {language}', { language: ocrLanguageName(info?.code, UI_LOCALE, info?.name || '') });
    case 'speech_small': return t('speech model for dictation');
    case 'speech_large': return t('speech model for meetings');
    case 'reranker': return t('closer document search');
    default: return part;
  }
}

const SIGNS = {
  works: [Check, () => t('works')],
  partly: [Contrast, () => t('partly')],
  waits: [Pause, () => t('waits')],
  off: [CircleSlash, () => t('not now')],
  missing: [Download, () => t('missing')],
  unknown: [HelpCircle, () => t('not checked')],
};

export function State({ state }) {
  const [Icon, word] = SIGNS[state] || SIGNS.unknown;
  return <span className={`${styles.state} ${styles[state] || ''}`}><Icon size={14} aria-hidden="true" /> {word()}</span>;
}

const list = (names) => {
  try { return new Intl.ListFormat(locale(), { type: 'conjunction' }).format(names); } catch (_) { return names.join(', '); }
};

export default function WhatWorks({ token, offline }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [prepared, setPrepared] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await loadWhatWorks(token, { offline, language: language() }));
      setFailed(false);
    } catch (_) {
      setFailed(true);
    }
  }, [token, offline]);
  useEffect(() => { load(); }, [load]);

  if (failed) return <p className={styles.note}>{t('This list could not be loaded.')}</p>;
  if (!data) return null;
  const names = (parts) => list(parts.map((p) => partName(p, data.parts[p])));
  const closed = data.shown !== 'connected';
  return (
    <>
    <section className={styles.box} aria-labelledby="what-works-title">
      <h3 id="what-works-title" tabIndex={-1}>{offline ? t('What works now') : t('What works when you go to Confidential')}</h3>
      {!offline && <p className={styles.note}>{t('Look before you turn it on: what is missing on this PC can only be downloaded while it is off.')}</p>}
      {!data.ollama && <p className={styles.note}>{t('The AI engine (Ollama) on this PC does not answer, so its models could not be checked.')}</p>}
      <ul className={styles.list}>
        {data.rows.map((r) => {
          const [name, note] = rowText(r.key);
          return (
            <li key={r.key}>
              <span className={styles.name}>
                {name}
                {closed && note && <span className={styles.sub}>{note}</span>}
                {r.missing.length > 0 && <span className={styles.sub}>{t('Not on this PC yet: {list}', { list: names(r.missing) })}</span>}
                {r.better.length > 0 && <span className={styles.sub}>{t('Better with: {list}', { list: names(r.better) })}</span>}
              </span>
              <State state={r.state} />
            </li>
          );
        })}
      </ul>
    </section>
    {!offline && data.plan && <PrepareList token={token} data={data} onChanged={load} onClosed={() => setPrepared(true)} />}
    <p className={styles.note} role="status">{offline && prepared && t('Everything you chose is here. Confidential is on now.')}</p>
    </>
  );
}
