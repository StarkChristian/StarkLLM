// Design study (owner, 7 Dec): three calmer ways to show the settings pages, behind a temporary switch
// (utils/settingsGroups.js). A: one list in groups with a search. B: an overview of six cards, a card opens its group.
// C: the groups as tabs on top, the pages of a tab as a short list.
import React, { useEffect, useRef, useState } from 'react';
import { SlidersHorizontal, BrainCircuit, FileText, ShieldCheck, Plug, Info, Search, ChevronRight, ArrowLeft } from 'lucide-react';
import styles from './SettingsNav.module.css';
import { t } from '../i18n';
import { searchSections } from '../utils/settingsGroups';

const GROUP_TEXT = {
  general: { label: t('General'), desc: t('Look, language and keyboard'), icon: SlidersHorizontal },
  ai: { label: t('AI and answers'), desc: t('How the assistant answers and which model it uses'), icon: BrainCircuit },
  documents: { label: t('Documents and letters'), desc: t('Search, scans, and letters that come in'), icon: FileText },
  safety: { label: t('Privacy and safety'), desc: t('What may leave this PC, the lock and backups'), icon: ShieldCheck },
  connections: { label: t('Apps and connections'), desc: t('Other programs, local tools and your phone'), icon: Plug },
  about: { label: t('About'), desc: t('Version and licences'), icon: Info },
};
export const groupLabel = (id) => GROUP_TEXT[id]?.label || id;

const isRtl = () => typeof document !== 'undefined' && document.documentElement.dir === 'rtl';

function SettingsSearch({ value, onChange, onFirst, listId }) {
  return (
    <div className={styles.search}>
      <Search size={15} className={styles.searchIcon} aria-hidden="true" />
      <input
        type="search"
        className={styles.searchInput}
        placeholder={t('Search settings')}
        aria-label={t('Search settings')}
        aria-controls={listId}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && value) { e.preventDefault(); onChange(''); }
          if (e.key === 'Enter') { e.preventDefault(); onFirst('open'); }
          if (e.key === 'ArrowDown') { e.preventDefault(); onFirst('focus'); }
        }}
      />
    </div>
  );
}

function Results({ hits, query, onOpen, listId, showGroup = true }) {
  if (!hits.length) return <p className={styles.noHit} role="status">{t('No setting matches "{query}".', { query })}</p>;
  return (
    <div id={listId} className={styles.list}>
      {hits.map(({ group, section }) => (
        <button key={section.id} className={styles.row} data-hit onClick={() => onOpen(section.id)}
          onKeyDown={(e) => moveInList(e)}>
          <span className={styles.rowLabel}>{section.label}</span>
          {showGroup && <span className={styles.rowGroup}>{groupLabel(group)}</span>}
        </button>
      ))}
    </div>
  );
}

// arrow up/down walk the rows of the same list (Tab still works as before)
function moveInList(e) {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  const box = e.currentTarget.closest('[data-navlist]');
  if (!box) return;
  const rows = [...box.querySelectorAll('button[data-hit], button[data-row]')];
  const i = rows.indexOf(e.currentTarget);
  const next = rows[i + (e.key === 'ArrowDown' ? 1 : -1)];
  if (next) { e.preventDefault(); next.focus(); }
}

function useSearch(groups) {
  const [query, setQuery] = useState('');
  const hits = searchSections(groups, groupLabel, query);
  return { query, setQuery, hits };
}

function firstHit(boxRef, hits, onOpen, how) {
  if (!hits || !hits.length) return;
  if (how === 'open') onOpen(hits[0].section.id);
  else boxRef.current?.querySelector('button[data-hit]')?.focus();
}

/* ── A: the same list on the side, in groups with small headings, no icon per row, a search above ── */
export function GroupedNav({ groups, shown, onOpen }) {
  const { query, setQuery, hits } = useSearch(groups);
  const box = useRef(null);
  return (
    <nav className={styles.sideNav} aria-label={t('Settings')} ref={box} data-navlist>
      <SettingsSearch value={query} onChange={setQuery} listId="settings-hits" onFirst={(how) => firstHit(box, hits, onOpen, how)} />
      {hits ? <Results hits={hits} query={query.trim()} onOpen={(id) => { onOpen(id); setQuery(''); }} listId="settings-hits" /> : groups.map((g) => (
        <div key={g.id} className={styles.group} role="group" aria-labelledby={`sg-${g.id}`}>
          <h3 id={`sg-${g.id}`} className={styles.groupHeading}>{groupLabel(g.id)}</h3>
          {g.sections.map(({ id, label }) => (
            <button key={id} data-row className={`${styles.row} ${shown === id ? styles.rowActive : ''}`}
              aria-current={shown === id ? 'page' : undefined} onClick={() => onOpen(id)} onKeyDown={moveInList}>
              <span className={styles.rowLabel}>{label}</span>
            </button>
          ))}
        </div>
      ))}
    </nav>
  );
}

/* ── B: an overview of the groups as cards; a card opens its group ── */
export function SettingsOverview({ groups, onOpenGroup, onOpen, focusGroup }) {
  const { query, setQuery, hits } = useSearch(groups);
  const box = useRef(null);
  useEffect(() => {
    if (focusGroup) document.getElementById(`sg-card-${focusGroup}`)?.focus();
  }, [focusGroup]);
  return (
    <div className={styles.overview} ref={box} data-navlist>
      <div className={styles.overviewSearch}>
        <SettingsSearch value={query} onChange={setQuery} listId="settings-hits" onFirst={(how) => firstHit(box, hits, onOpen, how)} />
      </div>
      {hits ? (
        <div className={styles.overviewHits}><Results hits={hits} query={query.trim()} onOpen={onOpen} listId="settings-hits" /></div>
      ) : (
        <div className={styles.cards}>
          {groups.map((g) => {
            const { icon: Icon, desc } = GROUP_TEXT[g.id] || {};
            return (
              <section key={g.id} className={styles.card} aria-labelledby={`sg-card-${g.id}`}>
                <button id={`sg-card-${g.id}`} className={styles.cardHead} onClick={() => onOpenGroup(g.id)}>
                  <span className={styles.cardIcon} aria-hidden="true">{Icon && <Icon size={20} />}</span>
                  <span className={styles.cardText}>
                    <span className={styles.cardTitle}>{groupLabel(g.id)}</span>
                    <span className={styles.cardDesc}>{desc}</span>
                  </span>
                  <ChevronRight size={16} className={`${styles.flip} ${styles.cardChevron}`} aria-hidden="true" />
                </button>
                <ul className={styles.cardItems}>
                  {g.sections.map((s) => (
                    <li key={s.id}><button className={styles.cardItem} onClick={() => onOpen(s.id)}>{s.label}</button></li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ── B (inside a group) and C: the short list of one group's pages ── */
export function GroupNav({ group, shown, onOpen, onBack }) {
  const Icon = GROUP_TEXT[group.id]?.icon;
  return (
    <nav className={styles.sideNav} aria-label={groupLabel(group.id)} data-navlist>
      {onBack && (
        <button className={styles.back} onClick={onBack}>
          <ArrowLeft size={15} className={styles.flip} aria-hidden="true" />
          <span>{t('All settings')}</span>
        </button>
      )}
      {onBack && (
        <h3 className={styles.groupTitle}>{Icon && <Icon size={16} aria-hidden="true" />}{groupLabel(group.id)}</h3>
      )}
      {group.sections.map(({ id, label }) => (
        <button key={id} id={`sg-row-${id}`} data-row className={`${styles.row} ${shown === id ? styles.rowActive : ''}`}
          aria-current={shown === id ? 'page' : undefined} onClick={() => onOpen(id)} onKeyDown={moveInList}>
          <span className={styles.rowLabel}>{label}</span>
        </button>
      ))}
    </nav>
  );
}

/* ── C: the groups as tabs across the top (arrow keys move between tabs, mirrored in right-to-left) ── */
export function SettingsTabs({ groups, activeGroup, onSelect }) {
  const refs = useRef({});
  const keyDown = (e, i) => {
    const fwd = isRtl() ? 'ArrowLeft' : 'ArrowRight';
    const back = isRtl() ? 'ArrowRight' : 'ArrowLeft';
    let j = null;
    if (e.key === fwd) j = (i + 1) % groups.length;
    else if (e.key === back) j = (i - 1 + groups.length) % groups.length;
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = groups.length - 1;
    if (j === null) return;
    e.preventDefault();
    onSelect(groups[j].id);
    refs.current[groups[j].id]?.focus();
  };
  return (
    <div className={styles.tabs} role="tablist" aria-label={t('Settings')}>
      {groups.map((g, i) => (
        <button key={g.id} ref={(el) => { refs.current[g.id] = el; }} id={`sg-tab-${g.id}`} role="tab"
          aria-selected={activeGroup === g.id} aria-controls="sg-tabpanel" tabIndex={activeGroup === g.id ? 0 : -1}
          className={`${styles.tab} ${activeGroup === g.id ? styles.tabActive : ''}`}
          onClick={() => onSelect(g.id)} onKeyDown={(e) => keyDown(e, i)}>
          {groupLabel(g.id)}
        </button>
      ))}
    </div>
  );
}
