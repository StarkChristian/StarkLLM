import React, { useState, useEffect, useCallback, useRef } from 'react';
import { X, Trash2, Plus, BrainCircuit, Pin, PinOff, Edit2, Check, Download, AlertTriangle, Lightbulb, Undo2, Globe } from 'lucide-react';
import styles from './MemoryManager.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import HelpButton from './HelpButton';
import { useEscape } from '../utils/useEscape';
import { UI_LOCALE, day } from '../utils/locale';
import { downloadFile } from '../utils/download';
import { savedFileName, shownChatTitle } from '../utils/givenNames';
import { rejectionText } from '../utils/memoryTexts';
import { provenance, sendMemoryText, sortMemories, groupMemories, usage, whyHere, sourceChatId, createPendingDeletes, MEMORY_MAX_CHARS } from '../utils/memory';
import DialogBox from './DialogBox';
import ConfirmDialog from './ConfirmDialog';
import { useSecretSaveAsk } from './SecretSaveAsk';
import MemorySwitches from './MemorySwitches';
import MemoryEarlier from './MemoryEarlier';
import MemoryAboutYou from './MemoryAboutYou';
import { canMoveToGlobal, MAX_GLOBAL } from '../utils/memoryCard';

// Long-term memory (2.8): every entry with where it came from; the user edits, pins, deletes, exports. New memory only
// comes from the user: typed here, "Remember this" on a message, or a suggestion the user accepts.

function when(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString(UI_LOCALE, { dateStyle: 'medium', timeStyle: 'short' });
}

function provenanceLine(entry) {
  const { kind, chat: title } = provenance(entry);
  const chat = shownChatTitle(title, t);
  const date = when(entry.created_at);
  switch (kind) {
    case 'userMessage': return t('Saved by you from your message in “{chat}” · {date}', { chat, date });
    case 'answer': return t('Saved by you from an answer in “{chat}” · {date}', { chat, date });
    case 'chat': return t('Saved by you from the chat “{chat}” · {date}', { chat, date });
    case 'deletedChat': return t('Saved by you from a chat that was deleted · {date}', { date });
    case 'acceptedFrom': return t('Suggestion you accepted, from “{chat}” · {date}', { chat, date });
    case 'accepted': return t('Suggestion you accepted · {date}', { date });
    case 'suggestedFrom': return t('Suggested from your messages in “{chat}” · {date}', { chat, date });
    case 'suggested': return t('Suggested from your messages · {date}', { date });
    case 'legacy': return t('Saved by an older version of StarkLLM · {date}', { date });
    default: return t('Written by you · {date}', { date });
  }
}

/** "Used in answers: 3, last on 12 Dec 2026", or that no answer used it yet (entries of older versions too). */
function usageLine(entry) {
  const u = usage(entry);
  if (!u.used) return t('Not used in an answer yet');
  return t('Used in answers: {count}, last on {date}', { count: u.count, date: day(u.last, { dateStyle: 'medium' }) });
}

/** "Why is this here?" in one sentence, from where the entry came from. */
function whyLine(entry) {
  const { kind, chat: title } = whyHere(entry);
  const chat = shownChatTitle(title, t);
  const reason = {
    userMessage: t('You chose “Remember this” on your message in “{chat}”.', { chat }),
    answer: t('You chose “Remember this” on an answer in “{chat}”.', { chat }),
    chat: t('You chose “Remember this” in the chat “{chat}”.', { chat }),
    deletedChat: t('You chose “Remember this” in a chat that has since been deleted.'),
    acceptedFrom: t('StarkLLM suggested it from your messages in “{chat}” and you accepted it.', { chat }),
    accepted: t('StarkLLM suggested it and you accepted it.'),
    legacy: t('An older version of StarkLLM saved it.'),
  }[kind] || t('You wrote it yourself.');
  return t('Why is this here? {reason}', { reason });
}

export default function MemoryManager({ workspace, token, onClose, onOpenChat, onOpenSettings }) {
  useEscape(onClose, true);
  const toast = useToast();
  const [memories, setMemories] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [newMemory, setNewMemory] = useState('');
  const [adding, setAdding] = useState(false);
  const [warning, setWarning] = useState(null);
  const [askSecret, secretDialog] = useSecretSaveAsk();
  const [editing, setEditing] = useState(null); // { id, text, suggestion }
  const [deleted, setDeleted] = useState([]);    // ids deleted a moment ago: "Undo" is still possible
  const [confirmAll, setConfirmAll] = useState(false);
  const [earlier, setEarlier] = useState([]);       // facts a newer one replaced (kept, not used in answers)
  const [blocked, setBlocked] = useState(0);        // kinds of suggestions the user turned off

  const base = `/api/v1/chat/memory/${workspace.id}`;
  const headers = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };

  const fetchAll = useCallback(async () => {
    try {
      setLoading(true);
      const auth = { headers: { Authorization: `Bearer ${token}` } };
      const [m, s, e, b] = await Promise.all([fetch(base, auth), fetch(`${base}/suggestions`, auth), fetch(`${base}/earlier`, auth), fetch(`${base}/blocked`, auth)]);
      if (!m.ok) throw new Error('memories');
      setMemories(sortMemories(await m.json()));
      setSuggestions(s.ok ? await s.json() : []);
      setEarlier(e.ok ? await e.json() : []);
      setBlocked(b.ok ? Number((await b.json()).count) || 0 : 0);
      setError(null);
    } catch {
      setError(t('The memories could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, [base, token]);

  useEffect(() => { fetchAll(); }, [fetchAll]);

  // a refused text shows its warning in the panel; anything else is a short message
  const send = async (url, method, body) => {
    // a password, PIN, code, card number or IBAN: the panel asks first, and "Do not save" changes nothing
    const out = await sendMemoryText(fetch, url, { method, headers }, body, askSecret);
    if (out.saved) return out.saved;
    if (out.cancelled) return null;
    if (out.code) {
      setWarning(rejectionText(out.code));
      return null;
    }
    throw new Error(String(out.status));
  };

  const handleAddMemory = async (e) => {
    e.preventDefault();
    if (!newMemory.trim()) return;
    setWarning(null);
    try {
      setAdding(true);
      const saved = await send(base, 'POST', { content: newMemory.trim() });
      if (!saved) return;
      setMemories((prev) => sortMemories([saved, ...prev]));
      setNewMemory('');
    } catch {
      toast.error(t('The memory could not be saved.'));
    } finally {
      setAdding(false);
    }
  };

  const saveEdit = async () => {
    if (!editing || !editing.text.trim()) return;
    setWarning(null);
    try {
      if (editing.suggestion) {
        const saved = await send(`${base}/${editing.id}/accept`, 'POST', { content: editing.text.trim() });
        if (!saved) return;
        setSuggestions((prev) => prev.filter((s) => s.id !== editing.id));
        setMemories((prev) => sortMemories([saved, ...prev]));
      } else {
        const saved = await send(`${base}/${editing.id}`, 'PATCH', { content: editing.text.trim() });
        if (!saved) return;
        setMemories((prev) => sortMemories(prev.map((m) => (m.id === saved.id ? { ...m, ...saved } : m))));
      }
      setEditing(null);
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  const togglePin = async (mem) => {
    try {
      const saved = await send(`${base}/${mem.id}`, 'PATCH', { pinned: !mem.pinned });
      if (saved) setMemories((prev) => sortMemories(prev.map((m) => (m.id === saved.id ? { ...m, ...saved } : m))));
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  const accept = async (sug) => {
    setWarning(null);
    try {
      const saved = await send(`${base}/${sug.id}/accept`, 'POST', {});
      if (!saved) return;
      setSuggestions((prev) => prev.filter((s) => s.id !== sug.id));
      setMemories((prev) => sortMemories([saved, ...prev]));
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  // "all my workspaces" or "this workspace" for one memory; "Still true? Yes" starts the 180 days again
  const changeScope = async (mem, toGlobal) => {
    setWarning(null);
    try {
      const saved = await send(`${base}/${mem.id}/scope`, 'PUT', { scope: toGlobal ? 'global' : 'workspace' });
      if (saved) setMemories((prev) => sortMemories(prev.map((m) => (m.id === saved.id ? { ...m, ...saved } : m))));
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  const confirmStillTrue = async (mem) => {
    try {
      const saved = await send(`${base}/${mem.id}/still-true`, 'POST');
      if (saved) setMemories((prev) => sortMemories(prev.map((m) => (m.id === saved.id ? { ...m, ...saved } : m))));
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  const allowSuggestionsAgain = async () => {
    try {
      const res = await fetch(`${base}/blocked`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new Error(String(res.status));
      setBlocked(0);
    } catch {
      toast.error(t('The setting could not be saved.'));
    }
  };

  const deleteNow = async (id) => {
    try {
      const res = await fetch(`${base}/${id}`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new Error(String(res.status));
      return true;
    } catch {
      toast.error(t('The memory could not be deleted.'));
      return false;
    }
  };

  // a memory is deleted a few seconds after the click; until then its place shows "Undo" (also by keyboard)
  const deleteNowRef = useRef(deleteNow);
  deleteNowRef.current = deleteNow;
  const pending = useRef(null);
  if (!pending.current) pending.current = createPendingDeletes({ commit: (id) => deleteNowRef.current(id) });
  useEffect(() => () => pending.current.flush(), []); // closing the dialog deletes what is still waiting

  const remove = async (id, isSuggestion) => {
    if (isSuggestion) {
      if (await deleteNow(id)) setSuggestions((prev) => prev.filter((s) => s.id !== id));
      return;
    }
    setDeleted((prev) => [...prev, id]);
    pending.current.schedule(id, () => {
      setDeleted((prev) => prev.filter((d) => d !== id));
      setMemories((prev) => prev.filter((m) => m.id !== id));
    });
  };

  const undoDelete = (id) => {
    pending.current.undo(id);
    setDeleted((prev) => prev.filter((d) => d !== id));
  };

  const handleExport = async () => {
    const day = new Date().toISOString().slice(0, 10);
    const ok = await downloadFile(`${base}/export`, { Authorization: `Bearer ${token}` }, savedFileName(`${t('Memory')} ${workspace.id}`, 'json', day))
      .catch(() => false);
    if (!ok) toast.error(t('The memory could not be exported.'));
  };

  const handleClearAll = async () => {
    setConfirmAll(false);
    deleted.forEach((id) => pending.current.undo(id)); // everything goes now; nothing is left to delete later
    setDeleted([]);
    try {
      const res = await fetch(base, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new Error(String(res.status));
      setMemories([]);
      setSuggestions([]);
    } catch {
      toast.error(t('The memory could not be deleted.'));
    }
  };

  const nothing = loading || (!memories.length && !suggestions.length);

  const editor = (
    <div className={styles.editArea}>
      <textarea
        className={styles.editInput}
        value={editing ? editing.text : ''}
        maxLength={MEMORY_MAX_CHARS}
        onChange={(e) => setEditing({ ...editing, text: e.target.value })}
        aria-label={t('Edit memory')}
        autoFocus
      />
      <div className={styles.editButtons}>
        <button type="button" className={styles.secondaryBtn} onClick={() => setEditing(null)}>{t('Cancel')}</button>
        <button type="button" className={styles.addBtn} onClick={saveEdit} disabled={!editing || !editing.text.trim()}>
          <Check size={14} /> {editing && editing.suggestion ? t('Accept') : t('Save')}
        </button>
      </div>
    </div>
  );

  const groups = groupMemories(memories);

  const renderMemory = (mem) => (deleted.includes(mem.id) ? (
    <div key={mem.id} className={`${styles.memoryItem} ${styles.deletedItem}`}>
      <div className={styles.memoryBody} role="status">{t('Memory deleted.')}</div>
      <div className={styles.itemActions}>
        <button type="button" className={styles.secondaryBtn} onClick={() => undoDelete(mem.id)} autoFocus>
          <Undo2 size={14} /> {t('Undo')}
        </button>
      </div>
    </div>
  ) : (
    <div key={mem.id} className={`${styles.memoryItem} ${mem.pinned ? styles.pinnedItem : ''}`}>
      {editing && editing.id === mem.id ? editor : (
        <>
          <div className={styles.memoryBody}>
            <div className={styles.memoryContent}>{mem.content}</div>
            <div className={styles.provenance}>
              {mem.pinned && <span className={styles.badge}>{t('Pinned')}</span>}
              {mem.scope === 'global' && <span className={styles.badge}><Globe size={10} /> {t('All my workspaces')}</span>}
              {mem.edited && <span className={styles.badge}>{t('Edited')}</span>}
              {provenanceLine(mem)}
            </div>
            <div className={styles.provenance}>{whyLine(mem)}</div>
            {mem.still_true && (
              <div className={styles.stillTrue} data-testid="memory-still-true">
                <span>{t('Still true? Nothing has used this memory for more than half a year.')}</span>
                <button type="button" className={styles.linkBtn} onClick={() => confirmStillTrue(mem)}>{t('Yes, still true')}</button>
                <button type="button" className={styles.linkBtn} onClick={() => setEditing({ id: mem.id, text: mem.content, suggestion: false })}>{t('Change it')}</button>
                <button type="button" className={styles.linkBtn} onClick={() => remove(mem.id, false)}>{t('Delete')}</button>
              </div>
            )}
            <div className={styles.provenance} data-testid="memory-usage">
              {usageLine(mem)}
              {onOpenChat && sourceChatId(mem) && (
                <button type="button" className={styles.linkBtn} onClick={() => onOpenChat(sourceChatId(mem))}>{t('Open the chat')}</button>
              )}
            </div>
          </div>
          <div className={styles.itemActions}>
            <button
              type="button"
              className={`${styles.iconBtn} ${mem.pinned ? styles.iconBtnActive : ''}`}
              onClick={() => togglePin(mem)}
              title={mem.pinned ? t('Unpin') : t('Pin: use this memory in every answer')}
              aria-label={t('Pin: use this memory in every answer')}
              aria-pressed={mem.pinned}
            >
              {mem.pinned ? <PinOff size={15} /> : <Pin size={15} />}
            </button>
            <button type="button" className={styles.iconBtn} onClick={() => setEditing({ id: mem.id, text: mem.content, suggestion: false })} title={t('Edit memory')} aria-label={t('Edit memory')}>
              <Edit2 size={15} />
            </button>
            {(mem.scope === 'global' || canMoveToGlobal(memories)) && (
              <button
                type="button"
                className={`${styles.iconBtn} ${mem.scope === 'global' ? styles.iconBtnActive : ''}`}
                onClick={() => changeScope(mem, mem.scope !== 'global')}
                title={mem.scope === 'global' ? t('Use only in this workspace') : t('Use in all my workspaces')}
                aria-label={mem.scope === 'global' ? t('Use only in this workspace') : t('Use in all my workspaces')}
                aria-pressed={mem.scope === 'global'}
              >
                <Globe size={15} />
              </button>
            )}
            <button type="button" className={styles.deleteBtn} onClick={() => remove(mem.id, false)} title={t('Delete memory')} aria-label={t('Delete memory')}>
              <Trash2 size={16} />
            </button>
          </div>
        </>
      )}
    </div>
  ));

  return (
    <div className={styles.overlay}>
      <DialogBox className={styles.modal} onClose={onClose} labelledBy="dlg-memory-title">
        <div className={styles.header}>
          <div className={styles.titleArea}>
            <BrainCircuit size={24} className={styles.icon} />
            <h2 id="dlg-memory-title">{t('What StarkLLM knows about you')}</h2>
          </div>
          <HelpButton topic="memory#memory" label={t('Long-Term Memory')} className={styles.closeBtn} size={18} />
          <button type="button" className={styles.closeBtn} onClick={onClose} title={t('Close')} aria-label={t('Close')}>
            <X size={20} />
          </button>
        </div>

        <div className={styles.description}>
          {t('Memory is a short list of facts that StarkLLM adds to your questions. Only you add to it: type a fact here, use “Remember this” on a message, or accept a suggestion. Text from documents, web pages, mail or tools never becomes memory on its own. The list stays on this computer. You can switch memory off for this workspace with the switch below.')}
        </div>
        <MemorySwitches workspaceId={workspace.id} token={token} />
        <MemoryAboutYou token={token} onOpenSettings={onOpenSettings} />
        <div className={styles.description}>
          {t('Facts such as your name, your language or your address can be used in all your workspaces: choose the globe on a memory. You can keep up to {count} of them. Other people in your household never see them.', { count: MAX_GLOBAL })}
        </div>

        <form onSubmit={handleAddMemory} className={styles.addForm}>
          <input
            type="text"
            placeholder={t('E.g., I prefer Python over JavaScript...')}
            value={newMemory}
            maxLength={MEMORY_MAX_CHARS}
            onChange={(e) => { setNewMemory(e.target.value); setWarning(null); }}
            disabled={adding}
            className={styles.input}
            aria-label={t('New memory')}
          />
          <button type="submit" disabled={!newMemory.trim() || adding} className={styles.addBtn}>
            <Plus size={16} />
            {t('Add')}
          </button>
        </form>

        {warning && (
          <div className={styles.warning} role="alert">
            <AlertTriangle size={16} className={styles.warningIcon} />
            <span>{warning}</span>
          </div>
        )}

        <div className={styles.memoryList}>
          {loading ? (
            <div className={styles.emptyState}>{t('Loading memories...')}</div>
          ) : error ? (
            <div className={styles.errorState}>{error}</div>
          ) : (
            <>
              {suggestions.length > 0 && (
                <div className={styles.suggestions}>
                  <div className={styles.sectionTitle}>
                    <Lightbulb size={14} /> {t('Suggestions')}
                  </div>
                  <div className={styles.sectionHint}>
                    {t('StarkLLM suggests these facts from your own messages. They are not used until you accept them.')}
                  </div>
                  {suggestions.map((sug) => (
                    <div key={sug.id} className={`${styles.memoryItem} ${styles.suggestionItem}`}>
                      {editing && editing.id === sug.id ? editor : (
                        <>
                          <div className={styles.memoryBody}>
                            <div className={styles.memoryContent}>{sug.content}</div>
                            <div className={styles.provenance}>{provenanceLine(sug)}</div>
                          </div>
                          <div className={styles.itemActions}>
                            <button type="button" className={styles.acceptBtn} onClick={() => accept(sug)} title={t('Accept')}>
                              <Check size={14} /> {t('Accept')}
                            </button>
                            <button type="button" className={styles.iconBtn} onClick={() => setEditing({ id: sug.id, text: sug.content, suggestion: true })} title={t('Edit memory')} aria-label={t('Edit memory')}>
                              <Edit2 size={15} />
                            </button>
                            <button type="button" className={styles.deleteBtn} onClick={() => remove(sug.id, true)} title={t('Dismiss')} aria-label={t('Dismiss')}>
                              <X size={16} />
                            </button>
                          </div>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {memories.length === 0 ? (
                <div className={styles.emptyState}>{t('No memories saved yet. Use “Remember this” on a message or add a fact here.')}</div>
              ) : (
                [['pinned', t('Pinned memories')], ['other', t('Other memories')]].map(([key, title]) => (
                  groups[key].length > 0 && (
                    <div key={key} className={styles.group}>
                      {groups.pinned.length > 0 && <div className={styles.sectionTitle}>{title}</div>}
                      {groups[key].map(renderMemory)}
                    </div>
                  )
                ))
              )}
              <MemoryEarlier
                items={earlier}
                base={base}
                token={token}
                onChange={(next, restored) => { setEarlier(next); if (restored) setMemories((prev) => sortMemories([restored, ...prev])); }}
              />
              {blocked > 0 && (
                <div className={styles.provenance}>
                  {t('Kinds of suggestions you turned off: {count}', { count: blocked })}
                  <button type="button" className={styles.linkBtn} onClick={allowSuggestionsAgain}>{t('Allow them again')}</button>
                </div>
              )}
            </>
          )}
        </div>

        <div className={styles.footer}>
          <button type="button" className={styles.secondaryBtn} onClick={() => { if (!nothing) handleExport(); }} aria-disabled={nothing}>
            <Download size={14} /> {t('Export memory (JSON)')}
          </button>
          <button type="button" className={styles.clearBtn} onClick={() => { if (!nothing) setConfirmAll(true); }} aria-disabled={nothing}>
            {t('Delete all memory')}
          </button>
        </div>
      </DialogBox>
      {confirmAll && (
        <ConfirmDialog
          title={t('Delete all memory')}
          message={t('Do you really want to delete all memories and suggestions of this workspace? This cannot be undone.')}
          confirmLabel={t('Delete all memory')}
          onConfirm={handleClearAll}
          onCancel={() => setConfirmAll(false)}
        />
      )}
      {secretDialog}
    </div>
  );
}
