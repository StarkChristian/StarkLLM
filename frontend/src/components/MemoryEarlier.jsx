import React, { useState } from 'react';
import { History } from 'lucide-react';
import styles from './MemoryManager.module.css';
import { useToast } from './Toast';
import { t } from '../i18n';
import { day } from '../utils/locale';

// "Earlier": facts that a newer one replaced. They are kept (not deleted), never used in answers, and the user can
// bring one back or delete it. Collapsed by default. Dates in the UI's calendar (Solar Hijri in Persian).
export default function MemoryEarlier({ items, base, token, onChange }) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  if (!items.length) return null;
  const auth = { Authorization: `Bearer ${token}` };

  const restore = async (item) => {
    try {
      const res = await fetch(`${base}/${item.id}/restore`, { method: 'POST', headers: auth });
      if (!res.ok) throw new Error(String(res.status));
      onChange(items.filter((i) => i.id !== item.id), await res.json());
    } catch {
      toast.error(t('The memory could not be saved.'));
    }
  };

  const remove = async (item) => {
    try {
      const res = await fetch(`${base}/${item.id}`, { method: 'DELETE', headers: auth });
      if (!res.ok) throw new Error(String(res.status));
      onChange(items.filter((i) => i.id !== item.id), null);
    } catch {
      toast.error(t('The memory could not be deleted.'));
    }
  };

  return (
    <div className={styles.group}>
      <button type="button" className={styles.sectionTitle} onClick={() => setOpen(!open)} aria-expanded={open} data-testid="memory-earlier-toggle">
        <History size={14} /> {t('Earlier ({count})', { count: items.length })}
      </button>
      {open && (
        <>
          <div className={styles.sectionHint}>{t('Facts that a newer one replaced. They are kept, but not used in answers.')}</div>
          {items.map((item) => (
            <div key={item.id} className={styles.memoryItem} data-testid="memory-earlier-item">
              <div className={styles.memoryBody}>
                <div className={styles.memoryContent}>{item.content}</div>
                <div className={styles.provenance}>
                  {t('Valid from {from} to {to}', { from: day(item.valid_from, { dateStyle: 'medium' }), to: day(item.valid_to, { dateStyle: 'medium' }) })}
                </div>
              </div>
              <div className={styles.itemActions}>
                <button type="button" className={styles.secondaryBtn} onClick={() => restore(item)}>{t('Restore')}</button>
                <button type="button" className={styles.secondaryBtn} onClick={() => remove(item)}>{t('Delete')}</button>
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
