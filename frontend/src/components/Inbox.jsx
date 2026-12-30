import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Inbox as InboxIcon, FileText, Image, Check, RotateCcw, Pencil, X, FolderOpen, CalendarClock, ShieldAlert, Copy, ChevronDown, ChevronRight, Briefcase, PenLine, ScanText, Trash2, ScanLine } from 'lucide-react';
import DocumentViewerModal from './DocumentViewerModal';
import ReplyLetterModal from './ReplyLetterModal';
import DeadlineHints from './DeadlineHints';
import ActionCards, { useActionCards } from './ActionCards';
import { dueAmounts, replyActionFor, replyModalKey } from '../utils/replyLetter';
import EmptyState from './EmptyState';
import IndexProblem from './IndexProblem';
import Deadlines from './Deadlines';
import TaxPackDialog from './TaxPackDialog';
import ScanDialog from './ScanDialog';
import MeetingTasks from './MeetingTasks';
import { UI_LOCALE, count, gregorian, letterAmount } from '../utils/locale';
import { KIND_LABEL } from '../utils/letterKinds';
import { serverDate, localDay } from '../utils/time';
import { isolate } from '../utils/bidi';
import { t } from '../i18n';
import { accountLabel } from '../utils/accounts';
import PictureNote from './PictureNote';
import AmbiguousDate, { ChosenDate } from './AmbiguousDate';
import { LucyHelper } from './Lucy';
import styles from './Inbox.module.css';
import { tabKeys } from '../utils/menuKeys';
import { moveToTrash, useTrashChanged } from '../utils/trash';
import { UPLOAD_ACCEPT } from '../utils/uploadTypes';
import { readingNote } from '../utils/inboxAdd';

// The document inbox (docs/document-inbox-design.md, B4): what StarkLLM read in each new letter, to check and mark
// done, and the letters grouped into cases by sender. Every fact links to the page it was read from. StarkLLM only
// suggests: titles and cases are the user's to change, and nothing is renamed or moved on disk.

const IMAGE_TYPES = new Set(['png', 'jpg', 'jpeg', 'webp', 'tif', 'tiff']);

const TYPE_LABEL = KIND_LABEL;

const REFERENCE_LABEL = {
  customer_number: t('Customer number'),
  invoice_number: t('Invoice number'),
  contract_number: t('Contract number'),
  policy_number: t('Policy number'),
  tax_number: t('Tax number'),
  file_number: t('File number'),
  member_number: t('Member number'),
  employee_number: t('Employee number'),
  mandate_reference: t('Mandate reference'),
  reference: t('Reference'),
};

const DATE_LABEL = { deadline: t('Deadline'), payment: t('Payment'), appointment: t('Appointment'), change: t('Change'), objection: t('Objection deadline') };

const fmtDate = (iso) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(UI_LOCALE) : '');

// "Stadtwerke Rheinstadt · Reminder · 06.11.2026", or the file name when nothing was understood
function titleParts(doc) {
  const f = doc.facts || {};
  const parts = [f.sender?.value, f.type ? TYPE_LABEL[f.type.value] : null, f.date ? fmtDate(f.date.value) : null].filter(Boolean);
  return parts.length >= 2 ? parts : [doc.filename];
}

export function suggestedTitle(doc) {
  return titleParts(doc).join(' · ');
}

// the title on screen: a sender or file name keeps its own direction in the Arabic and Persian UI (§53: "A.S." was
// shown as ".A.S" and "01-...png" as "...png-01")
function TitleText({ doc }) {
  if (doc.title) return <bdi>{doc.title}</bdi>;
  return titleParts(doc).map((part, i) => <React.Fragment key={i}>{i > 0 && ' · '}<bdi>{part}</bdi></React.Fragment>);
}

// onUpload: the upload of the Dashboard's "Add a letter or document" (App.jsx handleFileUpload); none without a workspace
export default function Inbox({ token, onViewChange, onCountChange, workspace = null, includeKb = false, onUpload = null }) {
  const headers = { Authorization: `Bearer ${token}` };
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  // the dashboard's "All deadlines" link opens this page on the deadlines tab
  const [tab, setTab] = useState(() => {
    try {
      const wanted = sessionStorage.getItem('starkllm_inbox_tab');
      sessionStorage.removeItem('starkllm_inbox_tab');
      return wanted === 'deadlines' ? 'deadlines' : 'new';
    } catch { return 'new'; }
  });
  const [viewing, setViewing] = useState(null);
  const [editing, setEditing] = useState(null); // { key, title }
  const [openCase, setOpenCase] = useState(null);
  const [taxPack, setTaxPack] = useState(false); // the yearly package for the tax advisor
  const [scanning, setScanning] = useState(false); // the Scan window (a scanner on the home network)
  const [replying, setReplying] = useState(null); // the letter a reply letter is written for
  const fileRef = useRef(null);
  const [reading, setReading] = useState(null); // letters just added: { files, before } until they show up, or { failed }
  const actionCards = useActionCards(token); // law & services cards: nothing unless STARKLLM_ACTION_CARDS=on

  const load = async () => {
    try {
      const res = await fetch('/api/v1/dashboard/inbox', { headers });
      if (!res.ok) throw new Error(String(res.status));
      const body = await res.json();
      setData(body);
      setError(false);
      if (onCountChange) onCountChange(body.new_count);
    } catch {
      setError(true);
    }
  };
  useEffect(() => {
    if (!token) return undefined;
    load();
    const timer = setInterval(load, 20000);  // new uploads show up without a reload
    return () => clearInterval(timer);
  }, [token]);

  useTrashChanged(load); // a letter went into the trash or came back

  const save = async (doc, change) => {
    await fetch(`/api/v1/dashboard/inbox/${doc.scope}/${doc.id}`, {
      method: 'POST',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify(change),
    });
    load();
  };
  // an ambiguous date ("03/04/2026"): the user says how to read it (or takes the choice back with null)
  const chooseDate = async (doc, d, reading) => {
    await fetch(`/api/v1/dashboard/inbox/${doc.scope}/${doc.id}/date`, {
      method: 'POST',
      headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ literal: d.literal, reading }),
    });
    load();
  };
  const allDone = async () => {
    await fetch('/api/v1/dashboard/inbox/done', { method: 'POST', headers });
    load();
  };

  const open = (doc, fact) => {
    if (doc.scope === 'ws' && doc.workspace_id) {
      setViewing({ workspaceId: doc.workspace_id, documentId: doc.id, page: fact?.page || 1, highlight: fact?.text });
    } else if (onViewChange) {
      onViewChange('knowledge-base');
    }
  };

  const openDeadline = (d) => open({ scope: d.scope, id: d.document_id, workspace_id: d.workspace_id }, { page: d.page, text: d.text });

  const docs = data?.documents || [];
  // the letters added here are read; the note goes once the list has more documents than before
  useEffect(() => { if (reading && !reading.failed && docs.length > reading.before) setReading(null); }, [docs.length]); // eslint-disable-line react-hooks/exhaustive-deps
  const addLetters = async (e) => {
    const files = [...(e.target.files || [])];
    e.target.value = '';
    let added = 0;
    for (const f of files) {
      try { await onUpload(f); added += 1; } catch { /* the chat shows the error */ }
    }
    if (files.length) setReading(added ? { files: added, before: docs.length } : { failed: true });
    if (added) load();
  };
  const byKey = useMemo(() => Object.fromEntries(docs.map((d) => [`${d.scope}-${d.id}`, d])), [docs]);
  const newDocs = docs.filter((d) => d.status === 'new');
  const cases = data?.cases || [];
  const shown = tab === 'new' ? newDocs : docs;

  const whenText = (iso) => {
    const days = Math.round((new Date(`${iso}T12:00:00`) - new Date(`${data.today}T12:00:00`)) / 86400000);
    if (days === 0) return t('today');
    if (days === 1) return t('tomorrow');
    return t('in {days} days', { days });
  };

  // plain render functions, not components: a component defined in here is new on every render, and the title field
  // lost its focus after each key
  const factLink = (doc, fact, children, key) => (
    <button key={key} dir="auto" className={styles.fact} onClick={() => open(doc, fact)} title={t('Show on page {page}: {text}', { page: fact.page, text: isolate(fact.text) })}>
      {children}
    </button>
  );

  const renderDoc = (doc) => {
    const f = doc.facts || {};
    const key = `${doc.scope}-${doc.id}`;
    const isEditing = editing?.key === key;
    const due = dueAmounts(f);
    const datesShown = (f.dates || []).filter((d) => d.value >= data.today || (d.ambiguous && Object.values(d.readings).some((v) => v >= data.today))).sort((a, b) => a.value.localeCompare(b.value)).slice(0, 3);
    return (
      <li key={key} className={`${styles.doc} ${doc.status === 'done' ? styles.docDone : ''}`}>
        <div className={styles.docHead}>
          <span className={styles.docIcon}>{IMAGE_TYPES.has((doc.file_type || '').toLowerCase()) ? <Image size={18} /> : <FileText size={18} />}</span>
          <div className={styles.docTitleWrap}>
            {isEditing ? (
              <form
                className={styles.titleForm}
                onSubmit={(e) => { e.preventDefault(); save(doc, { title: editing.title }); setEditing(null); }}
              >
                <input
                  autoFocus
                  className={styles.titleInput}
                  value={editing.title}
                  maxLength={200}
                  aria-label={t('Title')}
                  onChange={(e) => setEditing({ key, title: e.target.value })}
                  onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setEditing(null); } }}
                />
                <button type="submit" className={styles.iconBtn} title={t('Save')}><Check size={15} /></button>
                <button type="button" className={styles.iconBtn} title={t('Cancel')} onClick={() => setEditing(null)}><X size={15} /></button>
              </form>
            ) : (
              <button className={styles.docTitle} onClick={() => open(doc, f.type || f.sender)}>
                <TitleText doc={doc} />
              </button>
            )}
            <span className={styles.docMeta}>
              <bdi>{doc.filename}</bdi>
              {doc.scope === 'kb' ? ` · ${t('Knowledge base')}` : doc.workspace ? <> · <bdi>{doc.workspace}</bdi></> : ''}
              {doc.added ? ` · ${t('added {date}', { date: serverDate(doc.added).toLocaleDateString(UI_LOCALE) })}` : ''}
              {doc.shared && doc.added_by ? ` · ${t('Added by {name}', { name: isolate(doc.added_by) })}` : ''}
              {doc.shared && doc.status_by && doc.status === 'done' ? ` · ${t('Marked done by {name}', { name: isolate(doc.status_by) })}` : ''}
            </span>
          </div>
          <div className={styles.docActions}>
            {replyActionFor(doc) === 'reply' && !isEditing && (
              <button className={styles.replyBtn} onClick={() => setReplying(doc)} title={t('Write a reply letter')}>
                <PenLine size={15} /> {t('Reply letter')}
              </button>
            )}
            {!isEditing && (
              <button className={styles.iconBtn} title={t('Rename')} onClick={() => setEditing({ key, title: doc.title || suggestedTitle(doc) })}>
                <Pencil size={15} />
              </button>
            )}
            {!isEditing && doc.can_delete && (
              <button className={styles.iconBtn} title={t('Move to the trash')} onClick={() => moveToTrash({ kind: 'document', id: doc.id, name: doc.filename, workspaceId: doc.workspace_id })}>
                <Trash2 size={15} aria-hidden="true" />
              </button>
            )}
            {doc.status === 'new' ? (
              <button className={styles.doneBtn} onClick={() => save(doc, { status: 'done' })}>
                <Check size={15} /> {t('Done')}
              </button>
            ) : (
              <button className={styles.undoBtn} onClick={() => save(doc, { status: 'new' })} title={t('Back to the new letters')}>
                <RotateCcw size={14} /> {t('New')}
              </button>
            )}
          </div>
        </div>

        <div className={styles.badges}>
          {doc.suspicious && <span className={styles.badgeDanger}><ShieldAlert size={13} /> {t('Possible scam: do not pay before you checked it with the sender')}</span>}
          {doc.ai_note && !doc.suspicious && <span className={styles.badgeCaution}><ShieldAlert size={13} /> {t('Check before paying: the letter contains a note to AI assistants or hidden text')}</span>}
          {doc.read_by_model && <span className={styles.badgeCaution}><ScanText size={13} /> {t('Read by the AI model, please check')}</span>}
          {doc.replaced && <span className={styles.badgeMuted}>{t('Replaced by a newer letter')}</span>}
          {doc.duplicate_of && <span className={styles.badgeMuted}><Copy size={12} /> {t('Same letter as {file}', { file: isolate(doc.duplicate_of.filename) })}</span>}
        </div>
        {replyActionFor(doc) === 'scam' && (
          <p className={styles.scamNote}>{t('No reply letter: this letter shows signs of a scam. Contact the sender only through an address or phone number you already know.')}</p>
        )}

        <PictureNote doc={doc} token={token} onOpenSettings={onViewChange ? () => onViewChange('settings') : null} />

        <dl className={styles.facts}>
          {f.type && (<><dt>{t('Kind')}</dt><dd>{factLink(doc, f.type, TYPE_LABEL[f.type.value] || f.type.value)}</dd></>)}
          {f.sender && (<><dt>{t('From')}</dt><dd>{factLink(doc, f.sender, f.sender.value)}</dd></>)}
          {f.date && (<><dt>{t('Letter date')}</dt><dd>{factLink(doc, f.date, fmtDate(f.date.value))}</dd></>)}
          {(f.references || []).slice(0, 4).map((r, i) => (
            <React.Fragment key={`r${i}`}><dt>{REFERENCE_LABEL[r.kind] || t('Reference')}</dt><dd>{factLink(doc, r, r.value)}</dd></React.Fragment>
          ))}
          {due.length > 0 && (<><dt>{t('Amounts')}</dt><dd className={styles.factList}>{due.map((a, i) => factLink(doc, a, letterAmount(a.value), i))}</dd></>)}
          {(f.accounts || []).length > 0 && (<><dt>{t('Bank account')}</dt><dd className={styles.factList}>{f.accounts.map((a, i) => factLink(doc, a, <span className={styles.mono}>{accountLabel(a.kind) ? `${accountLabel(a.kind)} ${a.value}` : a.value}</span>, i))}</dd></>)}
        </dl>

        {datesShown.length > 0 && !doc.suspicious && !doc.replaced && (
          <ul className={styles.dates}>
            {datesShown.map((d, i) => (
              <li key={i}>
                {d.ambiguous ? (
                  <AmbiguousDate date={d} onChoose={(reading) => chooseDate(doc, d, reading)} onOpen={() => open(doc, d)} />
                ) : factLink(doc, d, (
                  <>
                    <span className={styles[`kind_${d.kind}`] || styles.kind_payment}>{d.notice || d.cancel ? t('Last day to give notice') : d.incoming ? t('You receive') : (DATE_LABEL[d.kind] || d.kind)}</span>
                    <strong title={gregorian(d.value)}>{fmtDate(d.value)}</strong>
                    {gregorian(d.value) && <span className={styles.gregorian}>(<bdi>{gregorian(d.value)}</bdi>)</span>}
                    <span className={styles.dateWhen}>{whenText(d.value)}{d.time ? ` · ${t('at {time}', { time: d.time })}` : ''}{d.notice ? ` · ${t('counted back from the end of the contract on {date}', { date: fmtDate(d.notice.base) })}` : ''}</span>
                    {d.amount && <span><bdi>{letterAmount(d.amount)}</bdi></span>}
                  </>
                ))}
                {d.chosen && <ChosenDate date={d} onUndo={() => chooseDate(doc, d, null)} />}
              </li>
            ))}
          </ul>
        )}
        {!doc.replaced && <ActionCards doc={doc} hub={actionCards} />}
      </li>
    );
  };

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}><InboxIcon size={24} /> {t('Inbox')}</h1>
          <p className={styles.subtitle}>{t('What StarkLLM read in your letters. Click a value to see it on the page; mark a letter done when you have dealt with it.')}</p>
        </div>
        <div className={styles.headerActions}>
          {newDocs.length > 1 && tab === 'new' && (
            <button className="btn-secondary" onClick={allDone}><Check size={15} /> {t('Mark all as done')}</button>
          )}
          <button className="btn-secondary" onClick={() => setScanning(true)}><ScanLine size={15} /> {t('Scan a letter')}</button>
          <button className="btn-secondary" onClick={() => setTaxPack(true)}><Briefcase size={15} /> {t('Export for my tax advisor')}</button>
        </div>
      </header>

      {tab !== 'deadlines' && <IndexProblem index={data?.index} />}
      <div className={styles.tabs} role="tablist" aria-label={t('Inbox')} onKeyDown={tabKeys}>
        <button role="tab" aria-selected={tab === 'new'} className={tab === 'new' ? styles.tabActive : styles.tab} onClick={() => setTab('new')}>
          {t('New')} {newDocs.length > 0 && <span className={styles.count}>{count(newDocs.length)}</span>}
        </button>
        <button role="tab" aria-selected={tab === 'cases'} className={tab === 'cases' ? styles.tabActive : styles.tab} onClick={() => setTab('cases')}>
          {t('Cases')} {cases.length > 0 && <span className={styles.countMuted}>{count(cases.length)}</span>}
        </button>
        <button role="tab" aria-selected={tab === 'deadlines'} className={tab === 'deadlines' ? styles.tabActive : styles.tab} onClick={() => setTab('deadlines')}>
          {t('Deadlines')}
        </button>
        <button role="tab" aria-selected={tab === 'all'} className={tab === 'all' ? styles.tabActive : styles.tab} onClick={() => setTab('all')}>
          {t('All documents')} {docs.length > 0 && <span className={styles.countMuted}>{count(docs.length)}</span>}
        </button>
      </div>

      {tab === 'deadlines' ? (
        <>
          <DeadlineHints token={token} onOpen={openDeadline} workspaceId={workspace?.id ?? null} includeKb={includeKb} withSwitch />
          <MeetingTasks token={token} onOpen={openDeadline} />
          <Deadlines token={token} onOpen={openDeadline} workspaceId={workspace?.id ?? null} workspaceName={workspace?.name || ''} includeKb={includeKb} />
        </>
      ) : !data ? (
        <p className={styles.note}>{error ? t('The inbox could not be loaded. Is StarkLLM running?') : t('Looking through your documents…')}</p>
      ) : tab === 'cases' ? (
        cases.length === 0 ? (
          <>
            <EmptyState icon={FolderOpen} title={t('No cases yet')} hint={t('Letters of the same sender are put together here.')} />
            <LucyHelper text={t('Letters of the same sender will be gathered here, so you see each case in one place.')} state="talk" />
          </>
        ) : (
          <ul className={styles.cases}>
            {cases.map((c) => {
              const isOpen = openCase === c.key;
              // newest letter first (by the date on the letter, else when it was added)
              const letterDate = (d) => d.facts?.date?.value || localDay(d.added);
              const members = c.documents.map((d) => byKey[`${d.scope}-${d.id}`]).filter(Boolean)
                .sort((a, b) => letterDate(b).localeCompare(letterDate(a)));
              return (
                <li key={c.key} className={styles.case}>
                  <button className={styles.caseHead} onClick={() => setOpenCase(isOpen ? null : c.key)} aria-expanded={isOpen}>
                    {isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                    <bdi className={styles.caseName}>{c.name || c.key}</bdi>
                    <span className={styles.caseCount}>{c.documents.length === 1 ? t('1 document') : t('{count} documents', { count: c.documents.length })}</span>
                    {c.suspicious > 0 && <span className={styles.badgeDanger}><ShieldAlert size={13} /> {t('{count} suspicious', { count: c.suspicious })}</span>}
                    {c.next && (
                      <span className={styles.caseNext}>
                        <CalendarClock size={14} /> {c.next.incoming ? t('You receive') : DATE_LABEL[c.next.kind]} <span title={gregorian(c.next.value)}>{fmtDate(c.next.value)}</span>{c.next.amount ? <> · <bdi>{letterAmount(c.next.amount)}</bdi></> : ''}
                      </span>
                    )}
                  </button>
                  {c.references.length > 0 && (
                    <div className={styles.caseRefs}>
                      {c.references.slice(0, 4).map((r, i) => <span key={i}>{REFERENCE_LABEL[r.kind] || t('Reference')}: <bdi className={styles.mono}>{r.value}</bdi></span>)}
                    </div>
                  )}
                  {isOpen && <ul className={styles.list}>{members.map((d) => renderDoc(d))}</ul>}
                </li>
              );
            })}
          </ul>
        )
      ) : shown.length === 0 ? (
        <>
          <EmptyState
            icon={InboxIcon}
            title={tab === 'new' ? t('No new letters') : t('No documents yet')}
            hint={tab === 'new' ? t('New letters and documents show up here with what StarkLLM read in them.') : t('Add a letter, a scan or a photo, or put files into your knowledge base folder.')}
            action={tab === 'new' && onUpload && !reading ? { label: t('Add a letter or document'), onClick: () => fileRef.current && fileRef.current.click() } : undefined}
          />
          {/* how a letter gets here: there is no other add button in the Inbox */}
          {tab === 'new' && <p className={styles.hint}>{t('To add a letter, press "Add a letter or document" or drop the file on this window. Letters can also come in by themselves, from the folder your scanner saves to or from e-mail: see Settings, "Letters from a folder" and "Letters from e-mail".')}</p>}
          <LucyHelper
            text={tab === 'new' ? t('Nothing new here. When a new letter comes in, I will tell you what is in it.') : t('No documents yet. Add a letter or a photo, and I will read it here on your computer.')}
            state={tab === 'new' ? 'talk' : 'point'}
          />
        </>
      ) : (
        <ul className={styles.list}>{shown.map((d) => renderDoc(d))}</ul>
      )}

      {reading && <p className={styles.hint} role="status">{readingNote(reading, t)}</p>}
      {onUpload && <input ref={fileRef} type="file" multiple accept={UPLOAD_ACCEPT} hidden onChange={addLetters} />}
      {data && tab !== 'deadlines' && <p className={styles.hint}>{t('Found by fixed rules, word for word in your documents. Check the letter before you act on it.')}</p>}

      {taxPack && <TaxPackDialog token={token} onClose={() => setTaxPack(false)} />}
      {scanning && <ScanDialog token={token} workspace={workspace} onClose={() => setScanning(false)} onAdded={() => load()} />}
      {replying && (
        <ReplyLetterModal
          key={replyModalKey(replying)}
          token={token}
          doc={replying}
          onClose={() => setReplying(null)}
          onOpenSource={(fact) => open(replying, fact)}
          onOpenSettings={onViewChange ? () => {
            try { sessionStorage.setItem('starkllm_settings_section', 'letters'); } catch { /* private mode */ }
            setReplying(null);
            onViewChange('settings');
          } : null}
        />
      )}

      {viewing && (
        <DocumentViewerModal
          isOpen
          onClose={() => setViewing(null)}
          workspaceId={viewing.workspaceId}
          documentId={viewing.documentId}
          initialPage={viewing.page}
          highlight={viewing.highlight}
          token={token}
        />
      )}
    </div>
  );
}
