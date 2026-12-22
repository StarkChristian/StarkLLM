import React, { useState } from 'react';
import { X, Check, Lightbulb } from 'lucide-react';
import styles from './MemoryCard.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { itemKind } from '../utils/memoryCard';

// The end-of-chat card (memory step 3): a small card in the corner, never a modal. It lists what StarkLLM noticed in the
// chat the user just left or paused. Each thing needs one click: Keep / Not this / Never suggest this kind, or, when it is
// close to something already kept, Replace / Keep both / No. Nothing is saved before a click; closing the card leaves
// the suggestions in the memory panel.
export default function MemoryCard({ card, token, onDrop, onClose }) {
  const toast = useToast();
  const [busy, setBusy] = useState(null);
  const base = `/api/v1/chat/memory/${card.workspaceId}`;
  const auth = { Authorization: `Bearer ${token}` };

  const act = async (item, kind) => {
    setBusy(item.id);
    try {
      const url = kind === 'delete' ? `${base}/${item.id}` : `${base}/${item.id}/${kind === 'never' ? 'never' : kind === 'replace' ? 'replace' : 'accept'}`;
      const res = await fetch(url, {
        method: kind === 'delete' ? 'DELETE' : 'POST',
        headers: { 'Content-Type': 'application/json', ...auth },
        body: kind === 'replace' ? JSON.stringify({ old_id: item.similar.id }) : kind === 'keep' ? '{}' : undefined,
      });
      if (!res.ok) throw new Error(String(res.status));
      onDrop(item.id);
    } catch {
      toast.error(t('The memory could not be saved.'));
    } finally {
      setBusy(null);
    }
  };

  const count = card.items.length;
  return (
    <aside className={styles.card} role="region" aria-label={t('Things you could keep')} data-testid="memory-card">
      <div className={styles.head}>
        <Lightbulb size={16} className={styles.icon} />
        <strong className={styles.title}>
          {count === 1 ? t('StarkLLM noticed one thing you could keep') : t('StarkLLM noticed {count} things you could keep', { count })}
        </strong>
        <button type="button" className={styles.close} onClick={onClose} title={t('Close')} aria-label={t('Close')}><X size={16} /></button>
      </div>
      <div className={styles.note}>{t('Nothing is saved unless you click.')}</div>
      <ul className={styles.list}>
        {card.items.map((item) => {
          const replace = itemKind(item) === 'replace';
          return (
            <li key={item.id} className={styles.item}>
              {replace ? (
                <div className={styles.text}>{t('Replace “{old}” with “{new}”?', { old: item.similar.content, new: item.content })}</div>
              ) : (
                <div className={styles.text}>{item.content}</div>
              )}
              <div className={styles.actions}>
                {replace ? (
                  <>
                    <button type="button" className={styles.primary} disabled={busy === item.id} onClick={() => act(item, 'replace')}><Check size={13} /> {t('Replace')}</button>
                    <button type="button" className={styles.btn} disabled={busy === item.id} onClick={() => act(item, 'keep')}>{t('Keep both')}</button>
                    <button type="button" className={styles.btn} disabled={busy === item.id} onClick={() => act(item, 'delete')}>{t('No')}</button>
                  </>
                ) : (
                  <>
                    <button type="button" className={styles.primary} disabled={busy === item.id} onClick={() => act(item, 'keep')}><Check size={13} /> {t('Keep')}</button>
                    <button type="button" className={styles.btn} disabled={busy === item.id} onClick={() => act(item, 'delete')}>{t('Not this')}</button>
                  </>
                )}
                <button type="button" className={styles.link} disabled={busy === item.id} onClick={() => act(item, 'never')}
                  title={t('Similar suggestions will not be made again. You can allow them again in the memory panel.')}>
                  {t('Never suggest this kind')}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
      {card.more > 0 && <div className={styles.note}>{t('{count} more are waiting in the memory panel.', { count: card.more })}</div>}
    </aside>
  );
}
