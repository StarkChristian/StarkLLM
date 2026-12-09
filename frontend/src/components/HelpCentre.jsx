// The help centre (2.8.1): every help article of the interface language, with a search, inside the app. It works
// offline: the articles are part of the app (frontend/help/, utils/helpArticles.js). Opened by the "?" of the sidebar,
// the "?" of a page or dialog (at the article that explains it) and F1. From here the guided tour can be started again.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import MarkdownIt from 'markdown-it';
import { X, Search, Compass, ArrowLeft } from 'lucide-react';
import DialogBox from './DialogBox';
import styles from './HelpCentre.module.css';
import { t } from '../i18n';
import { headingAnchor, searchArticles, splitTopic } from '../utils/help';
import { loadHelpArticles } from '../utils/helpArticles';
import { cjkEmphasis } from '../utils/markdownCjk';

// The help text is ours, but it is still rendered without HTML; "## Title {#id}" gets the id, help: links open
// another article, nothing else is a link (the help never sends anyone to the internet).
function helpMarkdown() {
  const md = cjkEmphasis(new MarkdownIt({ html: false, linkify: false, typographer: false }));
  md.core.ruler.push('help_anchors', (state) => {
    const tokens = state.tokens;
    for (let i = 0; i < tokens.length; i++) {
      const tok = tokens[i];
      if (tok.type !== 'heading_open') continue;
      // the article title is a heading of the dialog's level 3, so "##" in the file is a level 4 here
      const level = Math.min(6, Number(tok.tag.slice(1)) + 2);
      tok.tag = `h${level}`;
      const close = tokens.slice(i).find((x) => x.type === 'heading_close');
      if (close) close.tag = `h${level}`;
      const inline = tokens[i + 1];
      const { id } = headingAnchor(inline.content);
      if (!id) continue;
      tok.attrSet('id', `help-sec-${id}`);
      tok.attrSet('tabindex', '-1');
      const last = inline.children[inline.children.length - 1];
      if (last && last.type === 'text') last.content = headingAnchor(last.content).text.trimEnd();
    }
  });
  const renderToken = (tokens, idx, options, env, self) => self.renderToken(tokens, idx, options);
  md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
    const tok = tokens[idx];
    const href = tok.attrGet('href') || '';
    if (href.startsWith('help:')) {
      tok.attrs = [['href', '#'], ['data-help', href.slice(5)]];
      return renderToken(tokens, idx, options, env, self);
    }
    tok.attrs = [];
    tok.tag = 'span';
    return renderToken(tokens, idx, options, env, self);
  };
  md.renderer.rules.link_close = (tokens, idx, options, env, self) => {
    const open = [...tokens.slice(0, idx)].reverse().find((x) => x.type === 'link_open');
    if (open && open.tag === 'span') tokens[idx].tag = 'span';
    return renderToken(tokens, idx, options, env, self);
  };
  return md;
}

export default function HelpCentre({ topic = '', onClose, onStartTour }) {
  const [articles, setArticles] = useState(null);
  const [current, setCurrent] = useState(() => splitTopic(topic));
  const [query, setQuery] = useState('');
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
              <p className={styles.none} role="status">{t('No help article matches "{query}".', { query: query.trim() })}</p>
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
                  <ArrowLeft size={15} className={styles.flip} aria-hidden="true" /> {t('Help articles')}
                </button>
                <div ref={bodyRef} className={styles.article} onClick={onBodyClick} tabIndex={-1}>
                  <h3 id="help-article-title" className={styles.articleTitle} lang={article.lang}>{article.title}</h3>
                  <div className={styles.text} lang={article.lang} dangerouslySetInnerHTML={{ __html: html }} />
                </div>
              </>
            ) : (
              <div className={styles.welcome}>
                <p>{t('The help is part of the app and works without the internet.')}</p>
              </div>
            )}
          </section>
        </div>
        <footer className={styles.foot}>
          <button type="button" className="btn-secondary" onClick={onStartTour}>
            <Compass size={15} aria-hidden="true" /> {t('Start the tour again')}
          </button>
        </footer>
      </DialogBox>
    </div>
  );
}
