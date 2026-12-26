// The trash: what the user deleted, to bring back or to delete for good. Mounted once in App; the lists and previews
// ask it through utils/trash.js. Nothing is deleted for good without a question that names it.
import React, { useCallback, useEffect, useState } from 'react';
import { FileText, MessageCircle, RotateCcw, Trash2, X } from 'lucide-react';
import ConfirmDialog from './ConfirmDialog';
import DialogBox from './DialogBox';
import EmptyState from './EmptyState';
import { useToast } from './Toast';
import { deleteProblem } from '../utils/deleteAnswer';
import { deleteUrl, namesShown, trashChanged, useTrashChanged, useTrashRequests } from '../utils/trash';
import { isolate } from '../utils/bidi';
import { shownChatTitle, shownWorkspaceName } from '../utils/givenNames';
import { UI_LOCALE, count, list } from '../utils/locale';
import { serverDate } from '../utils/time';
import { t } from '../i18n';
import styles from './Trash.module.css';

const UNDO_MS = 10000;
const day = (iso) => serverDate(iso).toLocaleDateString(UI_LOCALE);
const nameOf = (item) => (item.kind === 'chat' ? shownChatTitle(item.name, t) : item.name); // a file keeps its name
const shown = (item) => isolate(nameOf(item));

export default function Trash({ token, onSignedOut }) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState(null); // { item } or { items } to delete for good
  const [forget, setForget] = useState(false);    // the facts the user saved from these chats go too

  // { ok, body }, after a message when it did not work
  const call = useCallback(async (url, options, problem) => {
    try {
      const res = await fetch(url, { ...options, headers: { Authorization: `Bearer ${token}`, ...(options?.headers || {}) } });
      const body = await res.json().catch(() => ({}));
      if (res.status === 401) onSignedOut?.();
      else if (!res.ok) toast.error(deleteProblem(res.status, body.detail, problem));
      return { ok: res.ok, body };
    } catch {
      toast.error(problem);
      return { ok: false, body: {} };
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const restore = async (item) => {
    const { ok, body } = await call(`/api/v1/trash/${item.kind}/${item.id}/restore`, { method: 'POST' }, t('It could not be restored.'));
    if (!ok) return;
    trashChanged({ ...item, gone: false });
    if (body.reading) toast.info(t('{name} is back. StarkLLM reads it again now.', { name: shown(item) }));
    else toast.success(t('{name} is back.', { name: shown(item) }));
  };

  const move = async (item) => {
    const { ok } = await call(deleteUrl(item), { method: 'DELETE' }, t('Delete failed.'));
    if (!ok) return;
    trashChanged({ ...item, gone: true });
    toast.success(t('{name} is in the trash. It is still on this computer.', { name: shown(item) }), UNDO_MS, [
      { label: t('Undo'), onClick: () => restore(item) },
      { label: t('Delete for good now'), onClick: () => askNow(item) },
    ]);
  };

  const ask = (next) => { setForget(false); setQuestion(next); };
  // right after it went into the trash: the trash knows what was saved to the memory from it
  const askNow = async (item) => {
    const { ok, body } = await call('/api/v1/trash', {}, t('The trash could not be loaded.'));
    if (ok) ask({ item: { ...item, inTrash: true, memories: body.items?.find((i) => i.kind === item.kind && i.id === item.id)?.memories } });
  };

  const deleteNow = async ({ item, items }) => {
    setQuestion(null);
    const query = learned && forget ? '?forget_memories=true' : '';
    if (items) {
      const { ok, body } = await call(`/api/v1/trash${query}`, { method: 'DELETE' }, t('Delete failed.'));
      if (!ok) return;
      trashChanged({ gone: true });
      if (body.left) toast.error(t('{count} could not be deleted and are still in the trash. Maybe a file is open in another program.', { count: count(body.left) }));
      else toast.success(t('The trash is empty.'));
      return;
    }
    const url = item.inTrash ? `/api/v1/trash/${item.kind}/${item.id}${query}` : deleteUrl(item, true);
    const { ok, body } = await call(url, { method: 'DELETE' }, t('Delete failed.'));
    if (ok || body.detail?.code === 'file_in_use') trashChanged({ ...item, gone: true, forever: ok }); // in use: it waits in the trash
    if (!ok) return;
    toast.success(t('{name} is deleted for good.', { name: shown(item) }));
  };

  useTrashRequests(({ action, item }) => {
    if (action === 'open') setOpen(true);
    else if (action === 'move') move(item);
    else if (action === 'forever') ask({ item });
  });

  const learned = (question?.items || [question?.item]).reduce((n, i) => n + (i?.memories || 0), 0);
  const asked = question?.items && namesShown(question.items.map((i) => ({ name: shown(i) })));
  const what = !question ? '' : !asked ? shown(question.item)
    : asked.more ? t('{names} and {count} more', { names: asked.names.join(', '), count: count(asked.more) }) : list(asked.names);

  return (
    <>
      {open && <TrashDialog call={call} onClose={() => setOpen(false)} onRestore={restore} onAsk={ask} />}
      {question && (
        <ConfirmDialog
          title={t('Delete for good?')}
          message={t('This is deleted from this computer: {name}. It cannot be undone. Backups you made before may still contain it.', { name: what })}
          confirmLabel={t('Delete for good')}
          onConfirm={() => deleteNow(question)}
          onCancel={() => setQuestion(null)}
        >
          {learned > 0 && (
            <fieldset className={styles.learned} aria-describedby="trash-learned-help">
              <legend>{t('Lucy learned facts from this that you saved to the memory: {count}. What should happen to them?', { count: count(learned) })}</legend>
              <p id="trash-learned-help" className={styles.note}>{t('If you keep them, Lucy can still use them in later answers; if she forgets them, they are deleted from the memory and cannot be brought back.')}</p>
              <label><input type="radio" name="trash-learned" checked={!forget} onChange={() => setForget(false)} /> {t('Keep them in the memory')}</label>
              <label><input type="radio" name="trash-learned" checked={forget} onChange={() => setForget(true)} /> {t('Forget them too')}</label>
            </fieldset>
          )}
        </ConfirmDialog>
      )}
    </>
  );
}

function TrashDialog({ call, onClose, onRestore, onAsk }) {
  const [data, setData] = useState(null); // { items }
  const [failed, setFailed] = useState(false);
  const load = useCallback(async () => {
    const { ok, body } = await call('/api/v1/trash', {}, t('The trash could not be loaded.'));
    if (ok) setData(body);
    setFailed(!ok);
  }, [call]);
  useEffect(() => { load(); }, [load]);
  useTrashChanged(load);

  const items = (data?.items || []).map((i) => ({ ...i, workspaceId: i.workspace_id, inTrash: true }));
  return (
    <div className={styles.overlay} onClick={onClose}>
      <DialogBox className={styles.box} onClick={(e) => e.stopPropagation()} onClose={onClose} labelledBy="dlg-trash-title">
        <header className={styles.head}>
          <h2 id="dlg-trash-title" className={styles.title}><Trash2 size={18} aria-hidden="true" /> {t('Trash')}</h2>
          <button type="button" className={styles.close} onClick={onClose} aria-label={t('Close')} title={t('Close')}><X size={16} /></button>
        </header>
        <p className={styles.note}>{t('What is here is still on this computer, but StarkLLM does not use it: not in lists, search or answers, not for deadlines, and not on your phone. Restore brings everything back.')}</p>
        <p className={styles.note}>{t('Nothing is deleted from the trash by itself; only you empty it. If you saved facts to the memory from a chat, StarkLLM asks whether Lucy keeps or forgets them.')}</p>
        <div className={styles.body}>
          {!data ? <p role="status" className={styles.note}>{failed ? t('The trash could not be loaded.') : t('Loading…')}</p>
            : items.length === 0 ? <EmptyState icon={Trash2} title={t('The trash is empty.')} hint={t('Chats and documents you delete come here first.')} />
              : (
                <ul className={styles.list}>
                  {items.map((item) => {
                    const Icon = item.kind === 'chat' ? MessageCircle : FileText;
                    return (
                      <li key={`${item.kind}-${item.id}`} className={styles.item}>
                        <Icon size={18} className={styles.icon} aria-hidden="true" />
                        <div className={styles.what}>
                          <bdi className={styles.name} title={nameOf(item)}>{nameOf(item)}</bdi>
                          <span className={styles.meta}>
                            <bdi>{shownWorkspaceName(item.workspace, t)}</bdi> · {t('In the trash since {date}', { date: day(item.deleted_at) })}
                          </span>
                        </div>
                        <div className={styles.actions}>
                          <button type="button" className="btn-secondary" aria-label={t('Restore {name}', { name: shown(item) })} onClick={() => onRestore(item)}><RotateCcw size={14} aria-hidden="true" /> {t('Restore')}</button>
                          <button type="button" className="btn-danger" aria-label={t('Delete {name} for good', { name: shown(item) })} onClick={() => onAsk({ item })}>{t('Delete for good')}</button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
        </div>
        {items.length > 0 && (
          <footer className={styles.foot}>
            <button type="button" className="btn-danger" onClick={() => onAsk({ items })}><Trash2 size={14} aria-hidden="true" /> {t('Empty the trash')}</button>
          </footer>
        )}
      </DialogBox>
    </div>
  );
}
