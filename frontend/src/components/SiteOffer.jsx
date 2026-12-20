import React, { useState } from 'react';
import { BookOpen, Globe, Search } from 'lucide-react';
import styles from './SiteOffer.module.css';
import { t } from '../i18n';
import { isolate } from '../utils/bidi';
import { webTaskBridge } from '../utils/webTask';
import { pageProblemText } from '../hooks/useSiteOffers';

// The buttons for a web page in the chat (docs/open-website-from-chat.md).
//   offer:  { url, host, kind, question } a page the user named: "Open ...", and "Read ... and answer" for a question
//   search: { question } the web search gave nothing: "Search in the browser", where the user sees the results
// Once StarkLLM's own window shows the page, "Use this page for the answer" reads what it shows.
export default function SiteOffer({ offer, search, actions, disabled }) {
  const [state, setState] = useState({ working: false, opened: false, problem: '' });
  const own = Boolean(webTaskBridge() && webTaskBridge().openBrowser);
  const question = offer ? offer.question : search.question;
  const host = offer ? offer.host : 'duckduckgo.com';
  const shown = isolate(host);
  const off = disabled || state.working;

  const open = async () => {
    const r = await actions.open(offer ? offer.url : actions.searchUrl(question));
    setState({ working: false, opened: r.where === 'own', problem: r.error || '' });
  };
  const answerFrom = async (run) => {
    setState((s) => ({ ...s, working: true, problem: '' }));
    const r = await run();
    setState((s) => ({ ...s, working: false, problem: (r && r.error) || '' }));
  };
  const reading = offer && offer.kind === 'read';
  const usable = state.opened && (search || reading);

  return (
    <div className={styles.box} role="group" aria-label={offer ? t('Open {site}', { site: shown }) : t('Search in the browser')}>
      {search && <p className={styles.note}>{t('You can try again later, or search in the browser yourself. If the search service asks whether you are a human, you answer that there; StarkLLM does not do it for you.')}</p>}
      {offer && offer.url.replace(/^https?:\/\/(?:www\.)?/, '').replace(/\/$/, '') !== offer.host && <p className={styles.address}><bdi dir="ltr">{offer.url}</bdi></p>}
      {usable && <p className={styles.note}>{t('The page is open. When it shows what you want to know, StarkLLM can answer from it.')}</p>}
      <div className={styles.buttons}>
        {usable && (
          <button type="button" className={styles.primary} disabled={off} onClick={() => answerFrom(() => actions.usePage(question))}>
            <BookOpen size={15} aria-hidden="true" /> {t('Use this page for the answer')}
          </button>
        )}
        {reading && !usable && (
          <button type="button" className={styles.primary} disabled={off} onClick={() => answerFrom(() => actions.read(offer))}>
            <BookOpen size={15} aria-hidden="true" /> {state.working ? t('Reading {site} …', { site: shown }) : t('Read {site} and answer', { site: shown })}
          </button>
        )}
        <button type="button" className={usable || reading ? '' : styles.primary} disabled={state.working} onClick={open}
          title={own ? t("Opens in StarkLLM's own browser window") : t('Opens in your browser')}>
          {offer ? <Globe size={15} aria-hidden="true" /> : <Search size={15} aria-hidden="true" />}
          {' '}{offer ? t('Open {site}', { site: shown }) : t('Search in the browser')}
        </button>
      </div>
      {search && <p className={styles.small}>{t('The button opens DuckDuckGo with your question.')}</p>}
      {state.problem && <p className={styles.problem} role="alert">{pageProblemText(state.problem, shown)}</p>}
    </div>
  );
}
