// The frame of Settings (issue #704, draft A): the list of pages that stands in the place of the side bar, the search,
// and the rows of a page. Which pages there are: utils/settingsPages.js.
import React from 'react';
import { createPortal } from 'react-dom';
import { Search, ChevronRight, ArrowLeft, X } from 'lucide-react';
import styles from './SettingsNav.module.css';
import { t } from '../i18n';
import { fold } from '../utils/settingsSearch';
import BrandMark from './BrandMark';

function SettingsSearch({ value, onChange, onEnter, onDown }) {
  return (
    <div className={styles.search}>
      <Search size={17} className={styles.searchIcon} aria-hidden="true" />
      <input
        type="search"
        className={styles.searchInput}
        placeholder={t('Search settings')}
        aria-label={t('Search settings')}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && value) { e.preventDefault(); e.stopPropagation(); onChange(''); }
          if (e.key === 'Enter') { e.preventDefault(); onEnter(); }
          if (e.key === 'ArrowDown') { e.preventDefault(); onDown(); }
        }}
      />
      {value && <button type="button" className={styles.clear} onClick={() => onChange('')} title={t('Clear')} aria-label={t('Clear')}><X size={16} /></button>}
    </div>
  );
}

// arrow up/down walk the rows (Tab still works as before)
function walk(e) {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  const box = e.currentTarget.closest('[data-rows]');
  const rows = box ? [...box.querySelectorAll('button[data-row]')] : [];
  const next = rows[rows.indexOf(e.currentTarget) + (e.key === 'ArrowDown' ? 1 : -1)];
  if (next) { e.preventDefault(); next.focus(); }
}
const firstResult = () => document.querySelector('[data-results] button[data-row]')?.focus();

/* ── the list of pages. It is drawn into #app-nav, where App.jsx has the side bar; the side bar steps aside as long as
      this list is there (SettingsNav.module.css) and keeps its state ── */
export function SettingsList({ pages, current, onOpen, onLeave, search }) {
  const slot = document.getElementById('app-nav');
  if (!slot) return null;
  return createPortal((
    <nav className={`settings-list ${styles.side}`} aria-label={t('Settings')} data-rows>
      <button type="button" className={styles.home} onClick={onLeave}>
        <ArrowLeft size={18} aria-hidden="true" />
        <BrandMark small className={styles.logo} />
        <span>{t('Back to StarkLLM')}</span>
      </button>
      <div className={styles.sideSearch}><SettingsSearch {...search} onDown={firstResult} /></div>
      {pages.map(({ id, label, icon: Icon, apart }, i) => (
        <React.Fragment key={id}>
          {apart && !pages[i - 1].apart && <hr className={styles.line} />}
          <button type="button" data-row className={styles.page} aria-current={current === id ? 'page' : undefined} onClick={() => onOpen(id)} onKeyDown={walk}>
            <Icon size={19} aria-hidden="true" /><span>{label}</span>
          </button>
        </React.Fragment>
      ))}
    </nav>
  ), slot);
}

/* ── a narrow window: the side bar is closed there, so the search and the list stand above the page ── */
export function SettingsPick({ pages, current, onOpen, search }) {
  return (
    <div className={styles.pick}>
      <SettingsSearch {...search} onDown={firstResult} />
      <select className={styles.select} value={current} onChange={(e) => onOpen(e.target.value)} aria-label={t('Settings page')}>
        {pages.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
      </select>
    </div>
  );
}

// the words searched for, marked in a name
function Marked({ text, query }) {
  const words = fold(query).split(' ').filter(Boolean);
  const parts = text.split(/(\s+)/);
  return parts.map((part, i) => (words.some((w) => fold(part).includes(w)) ? <mark key={i} className={styles.mark}>{part}</mark> : part));
}

/* ── what the search found, under the page each setting is on ── */
export function Results({ hits, query, pages, onOpen }) {
  return (
    <div data-results data-rows>
      <p className={styles.count} role="status">{hits.length ? t('{count} settings found', { count: hits.length }) : t('No setting matches "{query}".', { query })}</p>
      {pages.filter((p) => hits.some((h) => h.page === p.id)).map(({ id, label, icon: Icon }) => (
        <section key={id} className={styles.section}>
          <h2 className={styles.from}><Icon size={16} aria-hidden="true" />{label}</h2>
          <div className={styles.rows}>
            {hits.filter((h) => h.page === id).map((hit) => (
              <Row key={hit.id} id={`hit-${hit.id}`} label={<Marked text={hit.label} query={query} />} hint={hit.place} tag={hit.expert ? t('For experts') : ''} onOpen={() => onOpen(hit)} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

/* ── one row that opens something: a panel one step below the page, or a result ── */
export function Row({ id, label, hint, state, tag, icon: Icon, onOpen }) {
  return (
    <button type="button" data-row id={id} className={styles.row} onClick={onOpen} onKeyDown={walk}>
      {Icon && <Icon size={20} className={styles.rowIcon} aria-hidden="true" />}
      <span className={styles.text}>
        <span className={styles.name}>{label}</span>
        {hint && <span className={styles.hint}>{hint}</span>}
      </span>
      {state && <span className={styles.state}>{state}</span>}
      {tag && <span className={styles.tag}>{tag}</span>}
      <ChevronRight size={18} className={styles.go} aria-hidden="true" />
    </button>
  );
}

export function Rows({ title, children }) {
  return (
    <section className={styles.section}>
      {title && <h2 className={styles.heading}>{title}</h2>}
      <div className={styles.rows} data-rows>{children}</div>
    </section>
  );
}
