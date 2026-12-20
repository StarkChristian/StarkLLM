// Settings > Answers and AI model > For experts: web search with the user's own key (docs/search-key.md). The field is only
// for a new key; a saved one is never shown.
import React, { useEffect, useState } from 'react';
import styles from './SettingsParts.module.css';
import { SettingRow, Segments, nameOf } from './SettingsParts';
import { SEARCH_SERVICES, removeSearchKey, saveSearchKey, searchKeyStatus, searchServiceName, testSearchKey } from '../utils/searchKey';
import { searchKeyProblem } from '../utils/searchKeyText';
import { isolate } from '../utils/bidi';
import { language, t } from '../i18n';

export default function SearchKeyRow({ token, saved }) {
  const [state, setState] = useState(null);      // what the desktop app says (utils/searchKey.js)
  const [chosen, setChosen] = useState('');
  const [newKey, setNewKey] = useState('');
  const [changes, setChanges] = useState(0);
  const [test, setTest] = useState(null);        // null, 'running', { reason }
  useEffect(() => {
    let here = true;
    searchKeyStatus(token).then((s) => { if (here) { setState(s); setChosen((c) => c || s.service); } });
    return () => { here = false; };
  }, [token, changes]);

  if (!state?.here) return null;                 // only the desktop app has a place for a key
  const service = SEARCH_SERVICES.find((s) => s.id === chosen);
  const name = service ? isolate(service.name) : '';
  const own = state?.service;
  const change = async (work) => {
    setTest(null);
    const done = await work();
    if (done) { setNewKey(''); setChanges((n) => n + 1); }
    return done;
  };
  const submit = (e) => { e.preventDefault(); saved.save('search-key', () => change(() => saveSearchKey(token, newKey, chosen))); };
  const runTest = async () => { setTest('running'); setTest({ reason: await testSearchKey(token) }); };

  return (
    <SettingRow id="search-key" note={saved.note('search-key')}
      hint={t('When web search is on, StarkLLM asks this service first. Without a key of your own, nothing changes.')}
      below={service ? (
        <form className={styles.form} onSubmit={submit}>
          <p className={styles.warning}>{t('{service} receives your question, but no documents and nothing else of the chat. The service may charge you for it; StarkLLM earns nothing from it.', { service: name })}</p>
          <p className={styles.hint}>{t('StarkLLM shows the pages found under the answer. The service does not allow keeping them: when you open the chat again later, only the answer is there.')}</p>
          <p className={styles.hint}>{t('Key, prices and rules:')} <a href={service.page} target="_blank" rel="noreferrer" dir="ltr" style={{ textDecoration: 'underline' }}>{service.page.replace('https://', '')}</a></p>
          <div className={styles.field}>
            <label htmlFor="set-search-key"><b>{t('Key')}</b> <span className={styles.technical} dir="ltr">{'API Key'}</span></label>
            <input id="set-search-key" type="password" className={styles.input} autoComplete="off" dir="ltr" required aria-describedby="set-search-key-state"
              placeholder={own === chosen ? '\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022' : ''} value={newKey} onChange={(e) => setNewKey(e.target.value)} />
            <div id="set-search-key-state" role="status">
              {own && <p className={styles.hint}>{t('A key for {host} is saved in the protected key store of this computer. It is not shown again; a new key replaces it.', { host: isolate(searchServiceName(own)) })}</p>}
              {state && !state.safe && <p className={styles.hint}>{t('This computer has no protected place for the key. It is kept only until StarkLLM is closed.')}</p>}
              {test === 'running' && <p className={styles.hint}>{t('The key is being tested…')}</p>}
              {test?.reason === '' && <p className={styles.saved}>{t('{service} answers: the key works.', { service: name })}</p>}
              {test?.reason && <p className={styles.failed}>{searchKeyProblem(language(), test.reason, own)}</p>}
            </div>
          </div>
          <div className={styles.buttons}>
            <button type="submit" className="btn-primary">{t('Save')}</button>
            {own === chosen && <button type="button" className={styles.button} disabled={test === 'running'} onClick={runTest}>{t('Test the key')}</button>}
            {own && <button type="button" className={styles.button} onClick={() => saved.save('search-key', () => change(() => removeSearchKey(token)))}>{t('Remove key')}</button>}
            {own === chosen && <span className={styles.hint}>{t('The test is one search for the word “test”; the service counts it.')}</span>}
          </div>
        </form>
      ) : null}>
      <Segments choices={SEARCH_SERVICES.map((s) => [s.id, s.name])} value={chosen} onChange={(v) => { setChosen(v); setNewKey(''); setTest(null); }} label={nameOf('search-key')} />
    </SettingRow>
  );
}
