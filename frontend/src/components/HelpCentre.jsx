// The help centre (2.8.1): every help article of the interface language, with a search, inside the app. It works
// offline: the articles are part of the app (frontend/help/, utils/helpArticles.js). Opened by the "?" of the sidebar,
// the "?" of a page or dialog (at the article that explains it) and F1. From here the guided tour can be started again.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { X, Search, Compass, ArrowLeft, LifeBuoy, Lightbulb } from 'lucide-react';
import DialogBox from './DialogBox';
import styles from './HelpCentre.module.css';
import { t } from '../i18n';
import { searchArticles, splitTopic } from '../utils/help';
import { loadHelpArticles } from '../utils/helpArticles';
import { helpMarkdown } from './helpMarkdown';
import HelpAsk from './HelpAsk';
import WhatElse from './WhatElse';
import SupportForm from './SupportForm';

// Ask Lucy (HelpAsk.jsx) answers from these articles on this PC; the support form (SupportForm.jsx) is the one part
// of the help that sends something, and only when the user sends it.
export default function HelpCentre({ topic = '', onClose, onStartTour, token = '', level = 'connected' }) {
  const [articles, setArticles] = useState(null);
  const [current, setCurrent] = useState(() => splitTopic(topic));
  const [query, setQuery] = useState('');
  const [support, setSupport] = useState(null);    // { kind, message } while the support form is open
  const md = useMemo(helpMarkdown, []);
  const bodyRef = useRef(null);

  useEffect(() => {
    let alive = true;
    loadHelpArticles().then((list) => alive && setArticles(list)).catch(() => alive && setArticles([]));
    return () => { alive = false; };
  }, []);
  useEffect(() => { setCurrent(splitTopic(topic)); setQuery(''); }, [topic]);

  const hits = useMemo(() => (articles ? searchArticles(articles, query) : null), [articles, query]);
  const list = hits || articles || [];
  const article = articles?.find((a) => a.id === current.id) || null;
  const html = useMemo(() => (article ? md.render(article.body) : ''), [article, md]);

  // to the section a "?" asked for (or the top of the article)
  useEffect(() => {
    const box = bodyRef.current;
    if (!box || !article) return;
    const target = current.anchor && box.querySelector(`#help-sec-${CSS.escape(current.anchor)}`);
    if (target) { target.scrollIntoView({ block: 'start' }); target.focus({ preventScroll: true }); }
    else box.scrollTop = 0;
  }, [article, current]);

  const open = (id, anchor = '') => { setCurrent({ id, anchor }); };
  const onBodyClick = (e) => {
    const link = e.target.closest?.('a[data-help]');
    if (!link) return;
    e.preventDefault();
    const next = splitTopic(link.getAttribute('data-help'));
    open(next.id, next.anchor);
  };

  return (
    <div className={styles.overlay} onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <DialogBox className={styles.box} onClose={onClose} labelledBy="help-centre-title">
        <header className={styles.head}>
          <h2 id="help-centre-title" className={styles.title}>{t('Help centre')}</h2>
          <button type="button" className={styles.iconBtn} onClick={onClose} title={t('Close')} aria-label={t('Close')}>
            <X size={18} aria-hidden="true" />
          </button>
        </header>
        <div className={styles.layout}>
          <nav className={`${styles.side} ${article ? styles.sideWithArticle : ''}`} aria-label={t('Help articles')}>
            <div className={styles.search}>
              <Search size={15} className={styles.searchIcon} aria-hidden="true" />
              <input type="search" className={styles.searchInput} placeholder={t('Search help')} aria-label={t('Search help')}
                value={query} onChange={(e) => setQuery(e.target.value)} data-autofocus={article ? undefined : true}
                aria-controls="help-article-list"
                onKeyDown={(e) => {
                  if (e.key === 'Escape' && query) { e.preventDefault(); e.stopPropagation(); setQuery(''); }
                  if (e.key === 'Enter' && list[0]) { e.preventDefault(); open(list[0].id); }
                }} />
            </div>
            {hits && hits.length === 0 && (
              <>
                <p className={styles.none} role="status">{t('No help article matches "{query}".', { query: query.trim() })}</p>
                <button type="button" className={styles.noneAsk} onClick={() => setSupport({ kind: 'question', message: query.trim() })}>
                  {t('Ask support')}
                </button>
              </>
            )}
            <ul id="help-article-list" className={styles.list}>
              {list.map((a) => (
                <li key={a.id}>
                  <button type="button" className={`${styles.item} ${article?.id === a.id ? styles.itemActive : ''}`}
                    aria-current={article?.id === a.id ? 'true' : undefined} onClick={() => open(a.id)}>
                    <span className={styles.itemTitle}>{a.title}</span>
                    <span className={styles.itemSummary}>{a.summary}</span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <section className={`${styles.main} ${article ? '' : styles.mainEmpty}`} aria-labelledby={article ? 'help-article-title' : undefined}
            aria-label={article ? undefined : t('Help centre')}>
            {article ? (
              <>
                <button type="button" className={styles.back} onClick={() => setCurrent({ id: '', anchor: '' })}>
                  <ArrowLeft size={15} aria-hidden="true" /> {t('Help articles')}
                </button>
                <div ref={bodyRef} className={styles.article} onClick={onBodyClick} tabIndex={-1}>
                  <h3 id="help-article-title" className={styles.articleTitle} lang={article.lang}>{article.title}</h3>
                  <div className={styles.text} lang={article.lang} dangerouslySetInnerHTML={{ __html: html }} />
                </div>
              </>
            ) : (
              <div className={styles.welcome}>
                <HelpAsk articles={articles} token={token} onOpen={(next) => { const n = splitTopic(next); open(n.id, n.anchor); }}
                  onSupport={(kind, message) => setSupport({ kind, message })} />
                <WhatElse onOpen={(next) => { const n = splitTopic(next); open(n.id, n.anchor); }} />
                <p>{t('The help is part of the app and works without the internet.')}</p>
              </div>
            )}
          </section>
        </div>
        <footer className={styles.foot}>
          <button type="button" className="btn-secondary" onClick={onStartTour}>
            <Compass size={15} aria-hidden="true" /> {t('Start the tour again')}
          </button>
          <button type="button" className="btn-secondary" onClick={() => setSupport({ kind: 'question', message: '' })}>
            <LifeBuoy size={15} aria-hidden="true" /> {t('Ask support')}
          </button>
          <button type="button" className="btn-secondary" onClick={() => setSupport({ kind: 'suggestion', message: '' })}>
            <Lightbulb size={15} aria-hidden="true" /> {t('Suggest an improvement')}
          </button>
        </footer>
      </DialogBox>
      {support && (
        <SupportForm token={token} level={level} initialKind={support.kind} initialMessage={support.message}
          onClose={() => setSupport(null)} />
      )}
    </div>
  );
}
