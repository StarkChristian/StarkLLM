import React, { useState, useEffect, useRef } from 'react';
import styles from './DocumentManager.module.css';
import { 
  X, FileText, Trash2, Eye, Calendar, HardDrive, File, 
  CheckCircle2, AlertTriangle, RefreshCw, Loader, XCircle,
  Globe, ArrowRight, Video, GitBranch, StickyNote, Search, Upload, ExternalLink, Stethoscope, Mic, ListChecks, VolumeX, WifiOff, Mail, Paperclip
} from 'lucide-react';
import MeetingRecorder from './MeetingRecorder';
import MeetingSummary from './MeetingSummary';
import DocumentViewerModal from './DocumentViewerModal';
import DocumentHealthModal from './DocumentHealthModal';
import PictureNote from './PictureNote';
import AddReadingLanguage from './AddReadingLanguage';
import { useEscape } from '../utils/useEscape';
import { UPLOAD_ACCEPT } from '../utils/uploadTypes';
import { useToast } from './Toast';
import { bytes } from '../utils/locale';
import { formatRelativeDate, formatDateFull } from '../utils/documentDates';
import { pagesLeftOut } from '../utils/pagesLeftOut';
import { t } from '../i18n';
import HelpButton from './HelpButton';
import { indexingError, missingLanguages } from '../utils/indexingError';
import { engineText } from '../utils/engineTexts';
import DialogBox from './DialogBox';
import { inputDirection } from '../utils/bidi';
import { deleteForGood, moveToTrash, useTrashChanged } from '../utils/trash';
import { LetterStatusBadge, LetterStatusEditor, LetterStatusFilter } from './LetterStatus';
import { matchesStatus, withMark } from '../utils/letterStatus';

/* --- Status Badge --- */
const STATUS_CONFIG = {
  uploading:  { label: t('Uploading'),  color: 'var(--accent-color)',   spin: true  },
  extracting: { label: t('Extracting'), color: '#f59e0b',               spin: true  },
  chunking:   { label: t('Chunking'),   color: '#f59e0b',               spin: true  },
  embedding:  { label: t('Embedding'),  color: '#a855f7',               spin: true  },
  indexed:    { label: t('Indexed'),    color: 'var(--success)',         spin: false },
  failed:     { label: t('Failed'),     color: 'var(--error, #ef4444)', spin: false },
  missing:    { label: t('Missing'),    color: '#f97316',               spin: false },
};

function StatusBadge({ status, className }) {
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.indexed;
  return (
    <span
      className={className}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '4px',
        padding: '2px 8px',
        borderRadius: '20px',
        fontSize: '0.7rem',
        fontWeight: 600,
        letterSpacing: '0.02em',
        background: `${cfg.color}22`,
        color: cfg.color,
        border: `1px solid ${cfg.color}44`,
      }}
    >
      {cfg.spin
        ? <Loader size={11} style={{ animation: 'spin 1s linear infinite' }} />
        : status === 'indexed' ? <CheckCircle2 size={11} />
        : status === 'failed'  ? <XCircle size={11} />
        : <AlertTriangle size={11} />
      }
      {cfg.label}
    </span>
  );
}

function StatusDot({ status }) {
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.indexed;
  if (cfg.spin) {
    return <Loader size={10} style={{ color: cfg.color, animation: 'spin 1s linear infinite', flexShrink: 0 }} />;
  }
  return (
    <span
      style={{
        width: 8,
        height: 8,
        borderRadius: '50%',
        background: cfg.color,
        flexShrink: 0,
        display: 'inline-block',
      }}
      title={cfg.label}
    />
  );
}

const IN_PROGRESS_STATUSES = ['uploading', 'extracting', 'chunking', 'embedding'];

export default function DocumentManager({ 
  isOpen, 
  onClose, 
  workspaceId, 
  documents, 
  onUpload,
  onDocumentsChanged,
  onOpenSettings = null,
  token,
  offline = false // the privacy switch is not on Connected: nothing is read from the internet
}) {
  const toast = useToast();
  const fileInputRef = useRef(null);
  const [viewing, setViewing] = useState(null);
  const [health, setHealth] = useState(null); // id of the document whose "Document health" is open
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [previewText, setPreviewText] = useState("");
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [picture, setPicture] = useState(null); // { id, read_by_model, reading_hint } of the selected document
  
  // State for actions
  const [reindexingIds, setReindexingIds] = useState(new Set());
  const [reindexSuccessIds, setReindexSuccessIds] = useState(new Set());

  // Connectors State ('web' | 'youtube' | 'github' | 'note' | null)
  const [activeConnector, setActiveConnector] = useState(null);
  const [webUrl, setWebUrl] = useState('');
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [isIngesting, setIsIngesting] = useState(false);

  // Meetings (2.8): which documents are recorded meetings, the recorder and the summary
  const [meetingsByDoc, setMeetingsByDoc] = useState({});
  const [recording, setRecording] = useState(false);
  const [summaryOf, setSummaryOf] = useState(null);
  const [audioConfirm, setAudioConfirm] = useState(null);
  const loadMeetings = async () => {
    if (!token || !workspaceId) return;
    try {
      const res = await fetch(`/api/v1/meetings?workspace_id=${workspaceId}`, { headers: { Authorization: `Bearer ${token}` } });
      if (res.ok) setMeetingsByDoc(Object.fromEntries(((await res.json()).meetings || []).map((m) => [m.document_id, m])));
    } catch { /* no meeting buttons */ }
  };
  useEffect(() => { if (isOpen) loadMeetings(); }, [isOpen, workspaceId, documents]);
  const deleteAudio = async (meeting) => {
    if (audioConfirm !== meeting.id) { setAudioConfirm(meeting.id); return; }
    setAudioConfirm(null);
    const res = await fetch(`/api/v1/meetings/${meeting.id}/audio`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
    if (res.ok) { toast.success?.(t('The audio was deleted. The text of the meeting stays.')); loadMeetings(); }
    else toast.error(t('The audio could not be deleted.'));
  };

  // Escape closes the recorder or the summary first, never the list under a running recording
  useEscape(onClose, isOpen && !recording && !summaryOf && !health);

  // Search & Filter State
  const [searchQuery, setSearchQuery] = useState('');
  const [filterType, setFilterType] = useState('all');
  const [statusFilter, setStatusFilter] = useState('any'); // letter status: replied, waiting, paid, none, due

  const handleIngestUrl = async (e) => {
    e.preventDefault();
    if (!webUrl.trim()) return;
    setIsIngesting(true);
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/ingest-url`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ url: webUrl.trim() })
      });
      if (res.ok) {
        toast.success(t('Webpage queued for indexing!'));
        setWebUrl('');
        setActiveConnector(null);
      } else {
        const err = await res.json();
        toast.error(t('Import failed: {error}', { error: engineText(err.detail) || t('Could not fetch URL') }));
      }
    } catch (err) {
      console.error("Error ingesting URL:", err);
      toast.error(t('Network error while connecting to URL.'));
    } finally {
      setIsIngesting(false);
    }
  };

  const handleIngestYoutube = async (e) => {
    e.preventDefault();
    if (!youtubeUrl.trim()) return;
    setIsIngesting(true);
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/ingest-youtube`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ url: youtubeUrl.trim() })
      });
      if (res.ok) {
        toast.success(t('YouTube transcript queued for indexing!'));
        setYoutubeUrl('');
        setActiveConnector(null);
      } else {
        const err = await res.json();
        toast.error(t('Import failed: {error}', { error: err.detail || t('Could not fetch YouTube transcript') }));
      }
    } catch (err) {
      console.error("Error ingesting YouTube:", err);
      toast.error(t('Network error while fetching YouTube video.'));
    } finally {
      setIsIngesting(false);
    }
  };

  const handleIngestGithub = async (e) => {
    e.preventDefault();
    if (!githubUrl.trim()) return;
    setIsIngesting(true);
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/ingest-github`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ repo_url: githubUrl.trim() })
      });
      if (res.ok) {
        toast.success(t('GitHub repository queued for indexing!'));
        setGithubUrl('');
        setActiveConnector(null);
      } else {
        const err = await res.json();
        toast.error(t('Import failed: {error}', { error: err.detail || t('Could not fetch GitHub repo') }));
      }
    } catch (err) {
      console.error("Error ingesting GitHub:", err);
      toast.error(t('Network error while connecting to GitHub.'));
    } finally {
      setIsIngesting(false);
    }
  };

  const handleIngestNote = async (e) => {
    e.preventDefault();
    if (!noteContent.trim()) return;
    setIsIngesting(true);
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/ingest-note`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          title: noteTitle.trim() || t('Quick Note'),
          content: noteContent.trim()
        })
      });
      if (res.ok) {
        toast.success(t('Note saved and queued for indexing!'));
        setNoteTitle('');
        setNoteContent('');
        setActiveConnector(null);
      } else {
        const err = await res.json();
        toast.error(t('Import failed: {error}', { error: err.detail || t('Could not save note') }));
      }
    } catch (err) {
      console.error("Error ingesting note:", err);
      toast.error(t('Network error while saving note.'));
    } finally {
      setIsIngesting(false);
    }
  };

  useEffect(() => {
    if (!isOpen) {
      setSelectedDoc(null);
      setPreviewText("");
      setActiveConnector(null);
      setWebUrl('');
      setYoutubeUrl('');
      setGithubUrl('');
      setNoteTitle('');
      setNoteContent('');
    }
  }, [isOpen]);

  const itemOf = (doc) => ({ kind: 'document', id: doc.id, name: doc.filename, workspaceId });
  useTrashChanged(({ kind, id, gone }) => { if (gone && kind === 'document') setSelectedDoc((doc) => (doc?.id === id ? null : doc)); });

  // When selected doc changes, fetch preview and reset action states
  useEffect(() => {
    if (selectedDoc) {
      // Only fetch preview if doc is fully indexed
      if (selectedDoc.status === 'indexed') {
        fetchPreview(selectedDoc.id);
      } else {
        setPreviewText("");
      }
    } else {
      setPreviewText("");
    }
  }, [selectedDoc?.id]);

  // If documents array changes (e.g. after deletion or status update), update selectedDoc
  useEffect(() => {
    if (selectedDoc) {
      const stillExists = documents.find(d => d.id === selectedDoc.id);
      if (!stillExists) {
        setSelectedDoc(null);
      } else {
        setSelectedDoc(stillExists);
        // If doc just became indexed, auto-fetch preview
        if (stillExists.status === 'indexed' && selectedDoc.status !== 'indexed') {
          fetchPreview(stillExists.id);
        }
      }
    }
  }, [documents]);

  // pages an AI model read, and the language that is missing for a picture (engine: services/picture_text.py)
  const fetchPicture = async (docId) => {
    setPicture(null);
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/documents/${docId}/facts`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) setPicture(await res.json());
    } catch { /* the preview says what is wrong */ }
  };

  const fetchPreview = async (docId) => {
    fetchPicture(docId);
    setLoadingPreview(true);
    setPreviewText("");
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/preview/${docId}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (!res.ok) throw new Error('Failed to load preview');
      const data = await res.json();
      setPreviewText(data.preview || t('No text preview available.'));
    } catch {
      setPreviewText(t('Error loading preview.'));
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleReindex = async (docId) => {
    setReindexingIds(prev => new Set([...prev, docId]));
    setReindexSuccessIds(prev => { const s = new Set(prev); s.delete(docId); return s; });
    try {
      const res = await fetch(`/api/v1/documents/${workspaceId}/documents/${docId}/reindex`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body.detail === 'string' ? body.detail: t('Re-index failed'));
      }
      setReindexSuccessIds(prev => new Set([...prev, docId]));
      setTimeout(() => setReindexSuccessIds(prev => { const s = new Set(prev); s.delete(docId); return s; }), 3000);
    } catch (err) {
      toast.error(t('Re-indexing failed: {error}', { error: err.message }));
    } finally {
      setReindexingIds(prev => { const s = new Set(prev); s.delete(docId); return s; });
    }
  };

  if (!isOpen) return null;

  const isInProgress = (doc) => IN_PROGRESS_STATUSES.includes(doc.status);
  // the page a long scan is read at (backend services/read_progress.py): [page, pages in all]
  const readingPage = (doc) => (Array.isArray(doc.reading_page) ? ` (${t('Page {page} of {total}', { page: doc.reading_page[0], total: doc.reading_page[1] })})` : '');
  // layered summaries of large documents (backend services/summaries.py): "queued" or "<done>/<total>"
  const summaryProgress = (s) => {
    if (s === 'queued') return t('Summary waiting');
    const m = /^(\d+)\/(\d+)$/.exec(s || '');
    return m ? t('Summary {percent} %', { percent: Math.floor((100 * Number(m[1])) / Number(m[2])) }) : '';
  };

  const filteredDocuments = documents.filter(doc => {
    if (!matchesStatus(doc, statusFilter)) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const name = (doc.filename || '').toLowerCase();
      if (!name.includes(q)) return false;
    }
    if (filterType === 'all') return true;
    const fname = (doc.filename || '').toLowerCase();
    if (filterType === 'youtube') return fname.includes('youtube');
    if (filterType === 'github') return fname.includes('_repo.md');
    if (filterType === 'note') return fname.endsWith('.md') && !fname.includes('youtube') && !fname.includes('_repo.md') && !fname.includes('webpage');
    if (filterType === 'web') return fname.includes('webpage') || doc.file_type === 'html';
    if (filterType === 'files') {
      const ext = fname.split('.').pop();
      return ['pdf', 'txt', 'csv', 'docx', 'xlsx', 'epub', 'pptx', 'json'].includes(ext);
    }
    return true;
  });

  return (
    <div className={styles.overlay} onClick={onClose}>
      <DialogBox className={styles.modal} onClick={e => e.stopPropagation()} onClose={onClose} labelledBy="dlg-documents-title">
        {/* ── Header ── */}
        <div className={styles.header}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <h2 id="dlg-documents-title">{t('Workspace Documents')}</h2>

            {onUpload && (
              <>
                <button className={styles.uploadBtn} onClick={() => fileInputRef.current && fileInputRef.current.click()}>
                  <Upload size={14} />
                  <span>{t('Upload files')}</span>
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept={UPLOAD_ACCEPT}
                  hidden
                  onChange={async (e) => {
                    const files = [...(e.target.files || [])];
                    e.target.value = '';
                    for (const f of files) {
                      try { await onUpload(f); } catch { /* the chat shows the error */ }
                    }
                  }}
                />
              </>
            )}

            {onUpload && (
              <button className={styles.uploadBtn} onClick={() => setRecording(true)} title={t('Record a meeting on this PC and write it down')}>
                <Mic size={14} />
                <span>{t('Record a meeting')}</span>
              </button>
            )}

            <button 
              className="badge badge-accent"
              style={{ 
                cursor: 'pointer', 
                padding: '5px 10px', 
                display: 'inline-flex', 
                alignItems: 'center', 
                gap: '5px',
                background: activeConnector === 'web' ? 'var(--accent-primary)' : undefined,
                color: activeConnector === 'web' ? '#fff' : undefined
              }}
              onClick={() => setActiveConnector(activeConnector === 'web' ? null : 'web')}
              disabled={offline}
              aria-describedby={offline ? 'connectors-offline' : undefined}
            >
              <Globe size={13} />
              <span>{activeConnector === 'web' ? t('Close Web') : t('+ Web URL')}</span>
            </button>

            <button 
              className="badge badge-accent"
              style={{ 
                cursor: 'pointer', 
                padding: '5px 10px', 
                display: 'inline-flex', 
                alignItems: 'center', 
                gap: '5px',
                background: activeConnector === 'youtube' ? '#ef4444' : undefined,
                color: activeConnector === 'youtube' ? '#fff' : undefined,
                borderColor: activeConnector === 'youtube' ? '#ef4444' : undefined
              }}
              onClick={() => setActiveConnector(activeConnector === 'youtube' ? null : 'youtube')}
              disabled={offline}
              aria-describedby={offline ? 'connectors-offline' : undefined}
            >
              <Video size={13} />
              <span>{activeConnector === 'youtube' ? t('Close YouTube') : t('+ YouTube Video')}</span>
            </button>

            <button 
              className="badge badge-accent"
              style={{ 
                cursor: 'pointer', 
                padding: '5px 10px', 
                display: 'inline-flex', 
                alignItems: 'center', 
                gap: '5px',
                background: activeConnector === 'github' ? '#10b981' : undefined,
                color: activeConnector === 'github' ? '#fff' : undefined,
                borderColor: activeConnector === 'github' ? '#10b981' : undefined
              }}
              onClick={() => setActiveConnector(activeConnector === 'github' ? null : 'github')}
              disabled={offline}
              aria-describedby={offline ? 'connectors-offline' : undefined}
            >
              <GitBranch size={13} />
              <span>{activeConnector === 'github' ? t('Close GitHub') : t('+ GitHub Repo')}</span>
            </button>

            <button 
              className="badge badge-accent"
              style={{ 
                cursor: 'pointer', 
                padding: '5px 10px', 
                display: 'inline-flex', 
                alignItems: 'center', 
                gap: '5px',
                background: activeConnector === 'note' ? '#f59e0b' : undefined,
                color: activeConnector === 'note' ? '#fff' : undefined,
                borderColor: activeConnector === 'note' ? '#f59e0b' : undefined
              }}
              onClick={() => setActiveConnector(activeConnector === 'note' ? null : 'note')}
            >
              <StickyNote size={13} />
              <span>{activeConnector === 'note' ? t('Close Note') : t('+ New Note')}</span>
            </button>
          </div>
          <HelpButton topic="documents#manage" label={t('Manage Documents')} className={styles.closeBtn} size={18} />
          <button className={styles.closeBtn} onClick={onClose} title={t('Close')}>
            <X size={20} />
          </button>
        </div>

        {offline && (
          <p id="connectors-offline" className={styles.offlineNote}>
            <WifiOff size={14} aria-hidden="true" />
            <span>{t('Reading web pages, videos and repositories from the internet is off while StarkLLM is fully offline. Notes and files work as usual.')}</span>
          </p>
        )}

        {/* ── Ingest Web URL Form ── */}
        {activeConnector === 'web' && !offline && (
          <form onSubmit={handleIngestUrl} style={{
            padding: '12px 24px',
            background: 'rgba(140, 20, 252, 0.08)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            gap: '10px',
            alignItems: 'center'
          }}>
            <Globe size={16} color="var(--accent-bright)" />
            <input 
              type="url"
              className="input-field"
              placeholder="https://example.com/article-or-documentation..."
              value={webUrl}
              onChange={e => setWebUrl(e.target.value)}
              disabled={isIngesting}
              autoFocus
              style={{ flex: 1, padding: '8px 12px', fontSize: '0.85rem' }}
            />
            <button 
              type="submit"
              className="btn-primary"
              disabled={!webUrl.trim() || isIngesting}
              style={{ padding: '8px 16px', fontSize: '0.85rem', display: 'flex', alignItems: 'center', gap: '6px', whiteSpace: 'nowrap' }}
            >
              {isIngesting ? <Loader size={14} className="animate-spin" /> : <ArrowRight size={14} />}
              <span>{isIngesting ? t('Crawling...') : t('Index Webpage')}</span>
            </button>
          </form>
        )}

        {/* ── Ingest YouTube Video Form ── */}
        {activeConnector === 'youtube' && !offline && (
          <form onSubmit={handleIngestYoutube} style={{
            padding: '12px 24px',
            background: 'rgba(239, 68, 68, 0.08)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            gap: '10px',
            alignItems: 'center'
          }}>
            <Video size={16} color="#ef4444" />
            <input 
              type="url"
              className="input-field"
              placeholder="https://www.youtube.com/watch?v=... or youtu.be/..."
              value={youtubeUrl}
              onChange={e => setYoutubeUrl(e.target.value)}
              disabled={isIngesting}
              autoFocus
              style={{ flex: 1, padding: '8px 12px', fontSize: '0.85rem' }}
            />
            <button 
              type="submit"
              className="btn-primary"
              disabled={!youtubeUrl.trim() || isIngesting}
              style={{ 
                padding: '8px 16px', 
                fontSize: '0.85rem', 
                display: 'flex', 
                alignItems: 'center', 
                gap: '6px', 
                whiteSpace: 'nowrap',
                background: '#ef4444'
              }}
            >
              {isIngesting ? <Loader size={14} className="animate-spin" /> : <ArrowRight size={14} />}
              <span>{isIngesting ? t('Fetching Transcript...') : t('Index Video')}</span>
            </button>
          </form>
        )}

        {/* ── Ingest GitHub Repo Form ── */}
        {activeConnector === 'github' && !offline && (
          <form onSubmit={handleIngestGithub} style={{
            padding: '12px 24px',
            background: 'rgba(16, 185, 129, 0.08)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            gap: '10px',
            alignItems: 'center'
          }}>
            <GitBranch size={16} color="#10b981" />
            <input 
              type="text"
              className="input-field"
              placeholder="https://github.com/owner/repo or owner/repo..."
              value={githubUrl}
              onChange={e => setGithubUrl(e.target.value)}
              disabled={isIngesting}
              autoFocus
              style={{ flex: 1, padding: '8px 12px', fontSize: '0.85rem' }}
            />
            <button 
              type="submit"
              className="btn-primary"
              disabled={!githubUrl.trim() || isIngesting}
              style={{ 
                padding: '8px 16px', 
                fontSize: '0.85rem', 
                display: 'flex', 
                alignItems: 'center', 
                gap: '6px', 
                whiteSpace: 'nowrap',
                background: '#10b981'
              }}
            >
              {isIngesting ? <Loader size={14} className="animate-spin" /> : <ArrowRight size={14} />}
              <span>{isIngesting ? t('Analyzing Repo...') : t('Index Repository')}</span>
            </button>
          </form>
        )}

        {/* ── Ingest Quick Note Form ── */}
        {activeConnector === 'note' && (
          <form onSubmit={handleIngestNote} style={{
            padding: '12px 24px',
            background: 'rgba(245, 158, 11, 0.08)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px'
          }}>
            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <StickyNote size={16} color="#f59e0b" />
              <input 
                type="text"
                className="input-field"
                placeholder={t('Note Title (e.g. API Architecture Notes, Meeting Summary)...')}
                value={noteTitle}
                onChange={e => setNoteTitle(e.target.value)}
                disabled={isIngesting}
                autoFocus
                style={{ flex: 1, padding: '7px 12px', fontSize: '0.85rem' }}
              />
              <button 
                type="submit"
                className="btn-primary"
                disabled={!noteContent.trim() || isIngesting}
                style={{ 
                  padding: '7px 16px', 
                  fontSize: '0.85rem', 
                  display: 'flex', 
                  alignItems: 'center', 
                  gap: '6px', 
                  whiteSpace: 'nowrap',
                  background: '#f59e0b'
                }}
              >
                {isIngesting ? <Loader size={14} className="animate-spin" /> : <ArrowRight size={14} />}
                <span>{isIngesting ? t('Saving Note...') : t('Save & Index Note')}</span>
              </button>
            </div>
            <textarea
              className="input-field"
              placeholder={t('Paste or write your raw text, code snippet, or markdown notes here...')}
              value={noteContent}
              onChange={e => setNoteContent(e.target.value)}
              disabled={isIngesting}
              rows={3}
              style={{ width: '100%', padding: '8px 12px', fontSize: '0.82rem', fontFamily: 'monospace', resize: 'vertical' }}
            />
          </form>
        )}
        
        {/* ── Body ── */}
        <div className={styles.content}>
          
          {/* ── Master List (Left) ── */}
          <div className={styles.masterList}>
            {/* ── Search & Filter Controls ── */}
            <div style={{
              padding: '10px 14px',
              borderBottom: '1px solid var(--border-color)',
              display: 'flex',
              flexDirection: 'column',
              gap: '8px',
              background: 'var(--bg-hover)'
            }}>
              <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
                <Search size={13} color="var(--text-muted)" style={{ position: 'absolute', insetInlineStart: '10px' }} />
                <input
                  type="text"
                  placeholder={t('Search documents by name...')}
                  value={searchQuery}
                  dir={inputDirection(searchQuery)}
                  onChange={e => setSearchQuery(e.target.value)}
                  style={{
                    width: '100%',
                    paddingBlock: '6px', paddingInline: '30px', // both sides: the search icon and the clear button, also when a typed text has the other direction (dir)
                    background: 'var(--bg-primary)',
                    border: '1px solid var(--border-color)',
                    borderRadius: '6px',
                    color: 'var(--text-primary)',
                    fontSize: '0.78rem'
                  }}
                />
                {searchQuery && (
                  <button
                    onClick={() => setSearchQuery('')}
                    style={{
                      position: 'absolute',
                      insetInlineEnd: '8px',
                      background: 'transparent',
                      border: 'none',
                      color: '#8b949e',
                      cursor: 'pointer',
                      fontSize: '0.75rem'
                    }}
                  >
                    ✕
                  </button>
                )}
              </div>

              <div style={{ display: 'flex', gap: '5px', overflowX: 'auto', paddingBottom: '2px' }}>
                {[
                  { id: 'all', label: t('All ({count})', { count: documents.length }) },
                  { id: 'files', label: t('Files') },
                  { id: 'web', label: t('Web') },
                  { id: 'youtube', label: t('YouTube') },
                  { id: 'github', label: t('GitHub') },
                  { id: 'note', label: t('Notes') }
                ].map(f => (
                  <button
                    key={f.id}
                    onClick={() => setFilterType(f.id)}
                    style={{
                      padding: '2px 8px',
                      borderRadius: '12px',
                      fontSize: '0.7rem',
                      fontWeight: 500,
                      cursor: 'pointer',
                      whiteSpace: 'nowrap',
                      border: '1px solid',
                      borderColor: filterType === f.id ? 'var(--accent-bright)' : 'var(--border-color)',
                      background: filterType === f.id ? 'var(--bg-active)' : 'transparent',
                      color: filterType === f.id ? 'var(--accent-bright)' : 'var(--text-secondary)'
                    }}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
              <LetterStatusFilter value={statusFilter} onChange={setStatusFilter} />
            </div>

            {filteredDocuments.length === 0 ? (
              <div className={styles.emptyList}>
                <FileText size={32} className={styles.emptyListIcon} />
                <p>{searchQuery || filterType !== 'all' || statusFilter !== 'any' ? t('No matching documents found.') : t('No documents uploaded yet.')}</p>
              </div>
            ) : (
              filteredDocuments.map(doc => {
                const isSelected = selectedDoc?.id === doc.id;
                return (
                  <div 
                    key={doc.id} 
                    className={`${styles.docItem} ${isSelected ? styles.docItemActive : ''}`}
                    onClick={() => setSelectedDoc(doc)}
                  >
                    <div className={styles.docItemIconWrap}>
                      {doc.file_type === 'eml'
                        ? <Mail size={18} className={styles.docItemIcon} aria-label={t('E-mail')} />
                        : <FileText size={18} className={styles.docItemIcon} />}
                      <div style={{ position: 'absolute', bottom: -2, insetInlineEnd: -2 }}>
                        <StatusDot status={doc.status} />
                      </div>
                    </div>
                    <div className={styles.docItemBody}>
                      <span className={styles.docItemName} title={doc.filename} dir="auto">{doc.filename}</span>
                      <div className={styles.docItemMeta}>
                        <span>{bytes(doc.file_size)}</span>
                        <span className={styles.metaDot}>•</span>
                        <span>{formatRelativeDate(doc.created_at)}</span>
                        {doc.parent_name && ( // an attachment of a saved mail (backend services/mail_files.py)
                          <>
                            <span className={styles.metaDot}>•</span>
                            <span className={styles.docParent} title={doc.parent_name} dir="auto">
                              <Paperclip size={11} aria-hidden="true" /> {t('Attachment of {name}', { name: doc.parent_name })}
                            </span>
                          </>
                        )}
                        <LetterStatusBadge doc={doc} />
                        {isInProgress(doc) && (
                          <>
                            <span className={styles.metaDot}>•</span>
                            <span style={{ color: '#f59e0b', fontSize: '0.7rem' }}>
                              {STATUS_CONFIG[doc.status]?.label ?? doc.status}…{readingPage(doc)}
                            </span>
                          </>
                        )}
                        {!isInProgress(doc) && summaryProgress(doc.summary_status) && (
                          <>
                            <span className={styles.metaDot}>•</span>
                            <span style={{ fontSize: '0.7rem', opacity: 0.8 }} title={t('StarkLLM summarizes large documents in the background, so it can answer questions about the whole document.')}>
                              {summaryProgress(doc.summary_status)}
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
          
          {/* ── Details Panel (Right) ── */}
          <div className={styles.detailsPanel}>
            {selectedDoc ? (
              <div className={styles.detailsContent}>
                
                {/* Details Header & Actions */}
                <div className={styles.detailsHeader}>
                  <div className={styles.detailsTitleWrap}>
                    <h3 className={styles.detailsTitle} dir="auto">{selectedDoc.filename}</h3>
                    <StatusBadge status={selectedDoc.status} />
                  </div>

                  <div className={styles.actionButtons}>
                    {selectedDoc.status === 'indexed' && (
                      <button className={styles.actionBtnSecondary} onClick={() => setViewing(selectedDoc.id)}>
                        <ExternalLink size={14} />
                        {t('Open')}
                      </button>
                    )}
                    {!isInProgress(selectedDoc) && (
                      <button
                        className={styles.actionBtnSecondary}
                        onClick={() => setHealth(selectedDoc.id)}
                        title={t('What StarkLLM could read from this document, and what may be missing')}
                      >
                        <Stethoscope size={14} />
                        {t('Document health')}
                      </button>
                    )}
                    <button 
                      className={styles.actionBtnSecondary}
                      onClick={() => handleReindex(selectedDoc.id)}
                      disabled={reindexingIds.has(selectedDoc.id) || isInProgress(selectedDoc) || selectedDoc.status === 'missing'}
                      title={t('Read the file again and update the search')}
                    >
                      {reindexingIds.has(selectedDoc.id) ? <Loader size={14} className={styles.spinner} /> : 
                       reindexSuccessIds.has(selectedDoc.id) ? <CheckCircle2 size={14} style={{ color: 'var(--success)' }} /> : 
                       <RefreshCw size={14} />}
                      {reindexingIds.has(selectedDoc.id) ? t('Re-indexing...') : reindexSuccessIds.has(selectedDoc.id) ? t('Done') : t('Re-index')}
                    </button>

                    {meetingsByDoc[selectedDoc.id] && selectedDoc.status === 'indexed' && (
                      <button className={styles.actionBtnSecondary} onClick={() => setSummaryOf(meetingsByDoc[selectedDoc.id])}>
                        <ListChecks size={14} />
                        {t('Summarize the meeting')}
                      </button>
                    )}
                    {meetingsByDoc[selectedDoc.id]?.has_audio && meetingsByDoc[selectedDoc.id].status !== 'transcribing' && (
                      <button
                        className={styles.actionBtnSecondary}
                        onClick={() => deleteAudio(meetingsByDoc[selectedDoc.id])}
                        title={t('Delete the recording; the text of the meeting stays')}
                      >
                        <VolumeX size={14} />
                        {audioConfirm === meetingsByDoc[selectedDoc.id].id ? t('Delete the audio for good?') : t('Delete audio, keep text')}
                      </button>
                    )}

                    <button className={styles.actionBtnSecondary} onClick={() => moveToTrash(itemOf(selectedDoc))}>
                      <Trash2 size={14} />
                      {t('Move to the trash')}
                    </button>
                    <button className={styles.actionBtnDanger} onClick={() => deleteForGood(itemOf(selectedDoc))}>
                      {t('Delete for good')}
                    </button>
                  </div>
                </div>

                {/* Error message if failed */}
                {selectedDoc.status === 'failed' && selectedDoc.error_message && (
                  <div style={{
                    padding: '10px 14px',
                    background: 'rgba(239,68,68,0.08)',
                    border: '1px solid rgba(239,68,68,0.25)',
                    borderRadius: '8px',
                    fontSize: '0.8rem',
                    color: '#ef4444',
                    marginBottom: 12,
                  }}>
                    <strong>{t('Indexing error:')}</strong> {indexingError(selectedDoc.error_message)}
                    {missingLanguages(selectedDoc.error_message) && (
                      <AddReadingLanguage hint={missingLanguages(selectedDoc.error_message)} token={token} onAdded={() => handleReindex(selectedDoc.id)} />
                    )}
                  </div>
                )}

                {pagesLeftOut(selectedDoc) && (
                  <div role="note" style={{ padding: '10px 14px', background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.25)', borderRadius: '8px', fontSize: '0.8rem', color: 'var(--text-primary)', marginBottom: 12 }}>
                    {pagesLeftOut(selectedDoc)}
                  </div>
                )}

                {/* In-progress hint */}
                {isInProgress(selectedDoc) && (
                  <div style={{
                    padding: '10px 14px',
                    background: 'rgba(245,158,11,0.08)',
                    border: '1px solid rgba(245,158,11,0.25)',
                    borderRadius: '8px',
                    fontSize: '0.8rem',
                    color: '#f59e0b',
                    marginBottom: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                  }}>
                    <Loader size={13} style={{ animation: 'spin 1s linear infinite', flexShrink: 0 }} />
                    {t('Indexing in progress:')} <strong>{STATUS_CONFIG[selectedDoc.status]?.label}</strong>…{readingPage(selectedDoc)}
                    {' '}{t('The preview and answers from this document are available once indexing is complete.')}
                  </div>
                )}

                {/* Letter status: replied, waiting, paid, and a due date (owner 29 Nov) */}
                {!isInProgress(selectedDoc) && (
                  <LetterStatusEditor doc={selectedDoc} token={token} onSaved={(mark) => { setSelectedDoc(withMark(mark)); onDocumentsChanged?.(); }} />
                )}

                {/* Metadata Grid */}
                <div className={styles.metaGrid}>
                  <div className={styles.metaItem}>
                    <HardDrive size={14} className={styles.metaIcon} />
                    <div className={styles.metaData}>
                      <span className={styles.metaLabel}>{t('Size')}</span>
                      <span className={styles.metaValue}>{bytes(selectedDoc.file_size)}</span>
                    </div>
                  </div>
                  <div className={styles.metaItem}>
                    <File size={14} className={styles.metaIcon} />
                    <div className={styles.metaData}>
                      <span className={styles.metaLabel}>{t('Type')}</span>
                      <span className={styles.metaValue}>{selectedDoc.file_type ? selectedDoc.file_type.toUpperCase() : 'Unknown'}</span>
                    </div>
                  </div>
                  <div className={styles.metaItem}>
                    <Calendar size={14} className={styles.metaIcon} />
                    <div className={styles.metaData}>
                      <span className={styles.metaLabel}>{t('Added')}</span>
                      <span className={styles.metaValue}>{formatDateFull(selectedDoc.created_at)}</span>
                    </div>
                  </div>
                </div>

                {selectedDoc.status === 'indexed' && picture?.id === selectedDoc.id && (
                  <PictureNote doc={picture} token={token} onOpenSettings={onOpenSettings} />
                )}

                {/* Text Preview Card */}
                {selectedDoc.status === 'indexed' && (
                  <div className={styles.previewCard}>
                    <div className={styles.previewCardHeader}>
                      <Eye size={14} />
                      <span>{t('Parsed Text Preview')}</span>
                    </div>
                    <div className={styles.previewCardBody}>
                      {loadingPreview ? (
                        <div className={styles.loadingState}>
                          <Loader size={20} className={styles.spinner} />
                          <span>{t('Loading preview...')}</span>
                        </div>
                      ) : (
                        <pre className={styles.previewText}>{previewText}</pre>
                      )}
                    </div>
                  </div>
                )}

              </div>
            ) : (
              <div className={styles.emptyPanel}>
                <FileText size={48} className={styles.emptyPanelIcon} />
                <p className={styles.emptyPanelTitle}>{t('No document selected')}</p>
                <p className={styles.emptyPanelHint}>{t('Select a document from the list to view its details and parsed text.')}</p>
              </div>
            )}
          </div>

        </div>
      </DialogBox>
      {viewing && (
        <DocumentViewerModal
          isOpen
          onClose={() => setViewing(null)}
          workspaceId={workspaceId}
          documentId={viewing}
          token={token}
        />
      )}
      {health && (
        <DocumentHealthModal
          workspaceId={workspaceId}
          documentId={health}
          token={token}
          onClose={() => setHealth(null)}
        />
      )}
      {(recording || summaryOf) && (
        <div onClick={(e) => e.stopPropagation()}>
          {recording && (
            <MeetingRecorder
              token={token}
              workspaceId={workspaceId}
              onClose={() => setRecording(false)}
              onRecorded={() => { onDocumentsChanged?.(); loadMeetings(); }}
            />
          )}
          {summaryOf && (
            <MeetingSummary
              token={token}
              meeting={summaryOf}
              filename={documents.find((d) => d.id === summaryOf.document_id)?.filename || ''}
              onClose={() => setSummaryOf(null)}
            />
          )}
        </div>
      )}
    </div>
  );
}
