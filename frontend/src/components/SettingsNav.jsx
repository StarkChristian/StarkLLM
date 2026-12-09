// Settings in groups (owner's choice, 7 Dec): an overview of the groups as cards with a search on top; a card opens
// its group with a short list of its pages and a way back to the overview. Groups: utils/settingsGroups.js.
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

function SettingsSearch({ value, onChange, onFirst, listId }) {
  return (
    <div className={styles.search}>
      <Search size={15} className={styles.searchIcon} aria-hidden="true" />
      <input
        type="search"
        className={styles.searchInput}
        placeholder={t('Search settings')}
        aria-label={t('Search settings')}
        aria-controls={value.trim() ? listId : undefined}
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
  if (!hits.length) return <p id={listId} className={styles.noHit} role="status">{t('No setting matches "{query}".', { query })}</p>;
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

/* ── the overview: the groups as cards; a card opens its group ── */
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

/* ── inside a group: the short list of its pages ── */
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
