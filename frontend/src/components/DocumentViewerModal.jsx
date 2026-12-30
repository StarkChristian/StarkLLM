import React, { useState, useEffect, useRef } from 'react';
import styles from './DocumentViewerModal.module.css';
import { FileText, Download, Search, ChevronLeft, ChevronRight, Trash2, Table2, ClipboardList, Languages } from 'lucide-react';
import { t } from '../i18n';
import { useEscape } from '../utils/useEscape';
import { answerLineRange, passageRange } from '../utils/sourceLine';
import DialogBox from './DialogBox';
import TranslateView from './TranslateView';
import { inputDirection } from '../utils/bidi';
import { moveToTrash, useTrashChanged } from '../utils/trash';
import { downloadFile } from '../utils/download';
import { columnName, citedTable, TABLE_PREVIEW_ROWS } from '../utils/docTables';
import FormFields from './FormFields';
import { formUrl, listedFields, viewerDocument } from '../utils/pdfForm';

export default function DocumentViewerModal({
  isOpen,
  onClose,
  workspaceId,
  documentId,
  initialFilename,
  initialPage = 1,
  highlight,
  answer,
  token
}) {
  const [docData, setDocData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [currentPage, setCurrentPage] = useState(initialPage || 1);
  const [searchQuery, setSearchQuery] = useState('');
  const [imageUrl, setImageUrl] = useState(null);
  const markRef = useRef(null);
  // the ruled tables of a PDF (backend services/document_tables.py): a preview with cell names, export as CSV/XLSX
  const [tables, setTables] = useState([]);
  const [showTables, setShowTables] = useState(false);
  // the whole document translated, side by side (components/TranslateView.jsx)
  const [showTranslate, setShowTranslate] = useState(false);
  // the boxes of a PDF form (backend services/pdf_form.py) and "What do I put here?"
  const [form, setForm] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [openedId, setOpenedId] = useState(null);   // the filled copy of a form, opened from the fill list
  const titleRef = useRef(null);
  const focusTitle = useRef(false);   // after the filled copy opens, the focus goes to its title, not the page
  const openCopy = (id) => { focusTitle.current = true; setOpenedId(id); };
  useEffect(() => { setOpenedId(null); }, [documentId, isOpen]);
  useEscape(onClose, isOpen);
  useTrashChanged(({ kind, id, gone }) => { if (gone && kind === 'document' && id === docData?.id) onClose(); });

  useEffect(() => {
    setTables([]);
    setShowTables(false);
    setShowTranslate(false);
    setForm(null);
    setShowForm(false);
    if (!docData?.id || String(docData.file_type || '').toLowerCase().replace('.', '') !== 'pdf') return undefined;
    let alive = true;
    fetch(formUrl(workspaceId, docData.id), { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (alive && (listedFields(d).length || d?.unsupported === 'xfa')) setForm(d); })
      .catch(() => {});
    fetch(`/api/v1/documents/${workspaceId}/documents/${docData.id}/tables`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!alive || !d?.tables?.length) return;
        setTables(d.tables);
        // opened from an answer that cites a table cell: show the tables
        if (citedTable(highlight)) setShowTables(true);
      })
      .catch(() => {});
    return () => { alive = false; };
  }, [docData, workspaceId, token, highlight]);

  // The original photo or recording, loaded with the login token (a plain <img src> would not send it)
  useEffect(() => {
    if (!(docData?.is_image || docData?.is_recording) || !docData?.id) return undefined;
    let url = null;
    let alive = true;
    fetch(`/api/v1/documents/${workspaceId}/documents/${docData.id}/file`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => { if (b && alive) { url = URL.createObjectURL(b); setImageUrl(url); } })
      .catch(() => {});
    return () => { alive = false; if (url) URL.revokeObjectURL(url); };
  }, [docData, workspaceId, token]);

  useEffect(() => {
    if (!isOpen || !workspaceId) return;

    let isMounted = true;
    setLoading(true);
    setError(null);

    const fetchDoc = async () => {
      try {
        const shown = viewerDocument({ openedId, documentId, initialPage });
        let activeDocId = shown.id;

        // If no documentId was passed but filename was passed, lookup documentId
        if (!activeDocId && initialFilename) {
          const lookupRes = await fetch(
            `/api/v1/documents/${workspaceId}/documents/lookup?filename=${encodeURIComponent(initialFilename)}`,
            {
              headers: token ? { Authorization: `Bearer ${token}` } : {}
            }
          );
          if (!lookupRes.ok) {
            throw new Error(t('The document {name} was not found in this workspace.', { name: initialFilename }));
          }
          const lookupData = await lookupRes.json();
          activeDocId = lookupData.id;
        }

        if (!activeDocId) {
          throw new Error(t('No document was chosen.'));
        }

        const res = await fetch(`/api/v1/documents/${workspaceId}/documents/${activeDocId}/content`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {}
        });

        if (!res.ok) {
          throw new Error(t('The document could not be loaded.'));
        }

        const data = await res.json();
        if (isMounted) {
          setDocData(data);
          if (shown.page && shown.page <= (data.page_count || 1)) {
            setCurrentPage(shown.page);
          } else {
            setCurrentPage(1);
          }
        }
      } catch (err) {
        if (isMounted) {
          setError(err.message || t('Error loading document'));
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchDoc();

    return () => {
      isMounted = false;
    };
  }, [isOpen, workspaceId, documentId, openedId, initialFilename, initialPage, token]);

  useEffect(() => {
    if (!loading && focusTitle.current && titleRef.current) {
      focusTitle.current = false;
      titleRef.current.focus();
    }
  }, [loading, docData]);

  const totalPages = docData?.pages?.length || 1;
  const currentText = docData?.pages?.find(p => p.page === currentPage)?.text || docData?.full_text || '';

  // N48: within the cited chunk, the line(s) the answer took its fact from (amount, date); else the chunk start
  const chunk = !searchQuery ? passageRange(currentText, highlight) : null;
  const focus = !searchQuery && answer
    ? answerLineRange(currentText, answer, chunk && [chunk[0], chunk[0] + Math.max(String(highlight).length * 2, 1500)])
    : null;
  const cited = focus || chunk;

  useEffect(() => {
    if (cited && markRef.current) markRef.current.scrollIntoView({ block: 'center' });
  }, [cited && cited[0], currentPage, loading]);

  if (!isOpen) return null;   // after every hook: React needs the same ones at each render

  const renderHighlightedContent = (text, query) => {
    if (cited) {
      return (
        <>
          {text.slice(0, cited[0])}
          <mark ref={markRef} className={styles.highlight}>{text.slice(cited[0], cited[1])}</mark>
          {text.slice(cited[1])}
        </>
      );
    }
    if (!query || !query.trim()) return text;
    const parts = text.split(new RegExp(`(${query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi'));
    return parts.map((part, i) =>
      part.toLowerCase() === query.toLowerCase() ? (
        <mark key={i} className={styles.highlight}>{part}</mark>
      ) : part
    );
  };

  // a side question about a selected passage says where it is from (components/SideQuestion.jsx)
  const shownName = docData?.filename || initialFilename || '';
  const sideSource = totalPages > 1 ? `${shownName} (${currentPage}/${totalPages})` : shownName;

  const exportTable = (format, number) => {
    const stem = String(docData?.filename || 'document').replace(/\.[^.]+$/, '') || 'document';
    const query = number ? `format=${format}&table=${number}` : `format=${format}`;
    const name = number ? `${stem}-table-${number}.${format}` : `${stem}-tables.${format}`;
    downloadFile(`/api/v1/documents/${workspaceId}/documents/${docData.id}/tables/export?${query}`,
      token ? { Authorization: `Bearer ${token}` } : {}, name);
  };
  const citedNumber = citedTable(highlight);

  const handleDownload = async () => {
    if (!docData?.id) return;
    const res = await fetch(`/api/v1/documents/${workspaceId}/documents/${docData.id}/file`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    });
    if (!res.ok) return;
    const url = URL.createObjectURL(await res.blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = docData.filename || 'document';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  };

  return (
    <div className={styles.overlay} onClick={onClose}>
      <DialogBox className={styles.modal} onClick={e => e.stopPropagation()} onClose={onClose} labelledBy="dlg-viewer-title">
        <div className={styles.header}>
          <div className={styles.titleArea}>
            <FileText size={20} color="#b78cff" />
            <h3 id="dlg-viewer-title" ref={titleRef} tabIndex={-1} className={styles.title} title={docData?.filename || initialFilename} dir="auto">
              {docData?.filename || initialFilename || t('Document Viewer')}
            </h3>
            {docData?.file_type && (
              <span className={styles.badge}>{docData.file_type}</span>
            )}
          </div>
          <div className={styles.actions}>
            {docData?.id && (
              <button
                className={styles.iconBtn}
                onClick={handleDownload}
                title={t('Download original file')}
              >
                <Download size={16} />
              </button>
            )}
            {docData?.can_delete && (
              <button
                className={styles.iconBtn}
                onClick={() => moveToTrash({ kind: 'document', id: docData.id, name: docData.filename, workspaceId })}
                title={t('Move to the trash')}
              >
                <Trash2 size={16} aria-hidden="true" />
              </button>
            )}
            <button className={styles.closeBtn} onClick={onClose} title={t('Close')}>
              ✕
            </button>
          </div>
        </div>

        <div className={styles.toolbar}>
          <div className={styles.searchBox}>
            <Search size={14} color="#a1a1aa" aria-hidden="true" />
            <input
              type="text"
              placeholder={t('Search in document...')}
              aria-label={t('Search in document...')}
              value={searchQuery}
              dir={inputDirection(searchQuery)}
              onChange={e => setSearchQuery(e.target.value)}
            />
          </div>

          {form && (
            <button
              type="button"
              className={`${styles.tableToggle} ${showForm ? styles.tableToggleOn : ''}`}
              onClick={() => { setShowForm((v) => !v); setShowTables(false); setShowTranslate(false); }}
            >
              <ClipboardList size={14} aria-hidden="true" />
              {showForm ? t('Text') : t('Form ({count})', { count: listedFields(form).length })}
            </button>
          )}

          {tables.length > 0 && (
            <button
              type="button"
              className={`${styles.tableToggle} ${showTables ? styles.tableToggleOn : ''}`}
              aria-pressed={showTables}
              onClick={() => { setShowTables((v) => !v); setShowForm(false); setShowTranslate(false); }}
            >
              <Table2 size={14} aria-hidden="true" />
              {showTables ? t('Text') : t('Tables ({count})', { count: tables.length })}
            </button>
          )}

          {docData?.full_text?.trim() && (
            <button
              type="button"
              className={`${styles.tableToggle} ${showTranslate ? styles.tableToggleOn : ''}`}
              aria-pressed={showTranslate}
              onClick={() => { setShowTranslate((v) => !v); setShowTables(false); setShowForm(false); }}
            >
              <Languages size={14} aria-hidden="true" />
              {showTranslate ? t('Text') : t('Translate')}
            </button>
          )}

          {totalPages > 1 && !showTables && !showTranslate && !showForm && (
            <div className={styles.pagination}>
              <button
                className={styles.pageBtn}
                disabled={currentPage <= 1}
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                aria-label={t('Previous page')}
              >
                <ChevronLeft size={14} />
              </button>
              <span aria-live="polite">{t('Page {page} of {total}', { page: currentPage, total: totalPages })}</span>
              <button
                className={styles.pageBtn}
                disabled={currentPage >= totalPages}
                onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                aria-label={t('Next page')}
              >
                <ChevronRight size={14} />
              </button>
            </div>
          )}
        </div>

        <div className={styles.content}>
          {loading ? (
            <div className={styles.loading} role="status">
              <div className={styles.spinner} />
              <span>{t('Extracting and loading document passages...')}</span>
            </div>
          ) : error ? (
            <div role="alert" style={{ color: '#ef4444', textAlign: 'center', padding: '2rem' }}>
              {error}
            </div>
          ) : showTranslate ? (
            <TranslateView text={docData.full_text} title={shownName} token={token} />
          ) : showForm ? (
            <FormFields form={form} workspaceId={workspaceId} documentId={docData.id} token={token} onOpen={openCopy} />
          ) : showTables ? (
            <div className={styles.tables}>
              {tables.length > 1 && (
                <button type="button" className={styles.exportBtn} onClick={() => exportTable('xlsx')}>
                  <Download size={14} aria-hidden="true" /> {t('All tables as Excel (XLSX)')}
                </button>
              )}
              {tables.map((tb) => (
                <section key={tb.number} className={`${styles.tableBlock} ${citedNumber === tb.number ? styles.tableCited : ''}`}>
                  <div className={styles.tableHead}>
                    <h4>{t('Table {number} · page {page}', { number: tb.number, page: tb.page })}</h4>
                    <button type="button" className={styles.exportBtn} onClick={() => exportTable('csv', tb.number)}>
                      <Download size={14} aria-hidden="true" /> {t('Download as CSV')}
                    </button>
                    <button type="button" className={styles.exportBtn} onClick={() => exportTable('xlsx', tb.number)}>
                      <Download size={14} aria-hidden="true" /> {t('Download as Excel (XLSX)')}
                    </button>
                  </div>
                  <div className={styles.tableScroll}>
                    {/* cell names as in a spreadsheet (B3): the answers and the XLSX export use the same ones */}
                    <table className={styles.table}>
                      <thead>
                        <tr>
                          <th aria-hidden="true" />
                          {Array.from({ length: tb.columns }, (_, c) => <th key={c} scope="col">{columnName(c)}</th>)}
                        </tr>
                      </thead>
                      <tbody>
                        {tb.rows.slice(0, TABLE_PREVIEW_ROWS).map((row, r) => (
                          <tr key={r}>
                            <th scope="row">{r + 1}</th>
                            {Array.from({ length: tb.columns }, (_, c) => <td key={c} dir="auto">{row[c] || ''}</td>)}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {tb.rows.length > TABLE_PREVIEW_ROWS && (
                    <p className={styles.tableNote}>{t('Showing the first {count} rows.', { count: TABLE_PREVIEW_ROWS })}</p>
                  )}
                </section>
              ))}
            </div>
          ) : (
            <div data-side-ask={sideSource}>
              {imageUrl && docData?.is_recording && currentPage === 1 && (
                // a recording: play it while reading what was said (the times in the text are positions in it)
                <audio className={styles.audio} controls preload="metadata" src={imageUrl} />
              )}
              {imageUrl && !docData?.is_recording && currentPage === 1 && (
                <img
                  className={styles.image}
                  src={imageUrl}
                  alt={docData?.filename || ''}
                  // the photo pushes the text down once loaded: bring the cited passage back into view
                  onLoad={() => markRef.current && markRef.current.scrollIntoView({ block: 'center' })}
                />
              )}
              {/* the document's own text, not the UI: each paragraph takes the direction of its first letters (§53: an
                  English letter was shown right to left in the Arabic UI) */}
              <div className="doc-text" dir="auto">{renderHighlightedContent(currentText, searchQuery)}</div>
            </div>
          )}
        </div>
      </DialogBox>
    </div>
  );
}
