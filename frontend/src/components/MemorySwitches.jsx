import React, { useState, useEffect, useCallback } from 'react';
import styles from './MemorySwitches.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { memorySwitches } from '../utils/memory';
import ConfirmDialog from './ConfirmDialog';

// The two memory switches of a workspace (memory step 2): "Use memory" (off in a new workspace until the user turns it
// on; on in a workspace of before that rule) and "Look into earlier chats" (off unless the user turns it on). Shown at the top of the memory panel and on the settings page of the
// workspace. Turning the second off stops it at once and asks whether its search index should go too.
export default function MemorySwitches({ workspaceId, token, onChanged }) {
  const toast = useToast();
  const [state, setState] = useState(null);
  const [askDelete, setAskDelete] = useState(false);
  const url = `/api/v1/chat/memory/${workspaceId}/settings`;

  useEffect(() => {
    let gone = false;
    fetch(url, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (!gone) setState(memorySwitches(d)); })
      .catch(() => { if (!gone) setState(memorySwitches(null)); });
    return () => { gone = true; };
  }, [url, token]);

  const change = useCallback(async (key, value) => {
    try {
      const r = await fetch(url, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ [key]: value }),
      });
      if (!r.ok) throw new Error(String(r.status));
      const next = memorySwitches(await r.json());
      setState(next);
      if (onChanged) onChanged(next);
      if (key === 'recall' && !value && next.indexed > 0) setAskDelete(true);
    } catch {
      toast.error(t('The setting could not be saved.'));
    }
  }, [url, token, toast, onChanged]);

  const deleteIndex = async () => {
    setAskDelete(false);
    try {
      const r = await fetch(`${url}/recall-index`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
      if (!r.ok) throw new Error(String(r.status));
      setState((s) => ({ ...s, indexed: 0 }));
    } catch {
      toast.error(t('The search index of your earlier chats could not be deleted.'));
    }
  };

  if (!state) return null;
  const row = (key, label, hint) => (
    <label className={styles.row}>
      <input type="checkbox" role="switch" checked={state[key]} onChange={(e) => change(key, e.target.checked)} />
      <span className={styles.text}>
        <span className={styles.label}>{label}</span>
        <span className={styles.hint}>{hint}</span>
      </span>
    </label>
  );
  return (
    <div className={styles.switches} data-testid="memory-switches">
      {row('memory', t('Use memory'), t('The saved facts of this workspace go with your questions.'))}
      {!state.memory && <p className={styles.off} role="note">{t('Memory is off in this workspace. The facts below are kept, but no answer uses them until you turn it on.')}</p>}
      {row('recall', t('Look into earlier chats'), t('StarkLLM searches your own earlier chats in this workspace and adds up to three short passages to an answer, with the chat and its date. Nothing is saved to memory by this.'))}
      {askDelete && (
        <ConfirmDialog
          title={t('Look into earlier chats')}
          message={t('StarkLLM no longer looks into your earlier chats. Should it also delete their search index? Your chats stay.')}
          confirmLabel={t('Delete the index')}
          cancelLabel={t('Keep it')}
          onConfirm={deleteIndex}
          onCancel={() => setAskDelete(false)}
        />
      )}
    </div>
  );
}
