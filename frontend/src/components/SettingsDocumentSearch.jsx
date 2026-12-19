// Settings > Documents and letters > Document search: the optional reranker, and for experts how passages are found.
// The three switches are kept in this window and go with every question (App.jsx).
import React, { useState } from 'react';
import { Cpu } from 'lucide-react';
import styles from './Settings.module.css';
import { SettingRow, Switch, Experts, useSaved, nameOf } from './SettingsParts';
import RerankerSettings from './RerankerSettings';
import { list } from '../utils/locale';
import { t } from '../i18n';

const SWITCHES = [
  ['hybrid-search', 'rag_hybrid_search', t('Finds passages with the same words as well as passages with the same meaning.')],
  ['query-rewriting', 'rag_query_rewriting', t('The AI puts your question into other words first, so that more passages are found.')],
  ['context-compression', 'rag_context_compression', t('Sentences that several passages share are given to the AI only once.')],
];

export default function SettingsDocumentSearch({ token }) {
  const { save, note } = useSaved();
  const [on, setOn] = useState(() => Object.fromEntries(SWITCHES.map(([id, key]) => [id, localStorage.getItem(key) !== 'false'])));
  const set = (id, key, value) => save(id, () => { localStorage.setItem(key, value); setOn((o) => ({ ...o, [id]: value })); });
  const off = SWITCHES.filter(([id]) => !on[id]).map(([id]) => nameOf(id));
  return (
    <>
      <div className={styles.panel}>
        <div className={styles.panelHeader}>
          <Cpu size={18} />
          <h2>{t('Document search')}</h2>
        </div>
        <p className={styles.panelDesc}>{t('How StarkLLM finds the passages that answer your question.')}</p>
        <RerankerSettings token={token} />
      </div>
      <Experts what={t('How passages are searched')} alert={off.length ? t('Off: {names}', { names: list(off) }) : ''}>
        {SWITCHES.map(([id, key, hint]) => (
          <SettingRow key={id} id={id} hint={hint} note={note(id)}>
            <Switch checked={on[id]} onChange={(value) => set(id, key, value)} label={nameOf(id)} />
          </SettingRow>
        ))}
      </Experts>
    </>
  );
}
