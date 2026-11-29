import React, { useState, useRef, useEffect, useId } from 'react';
import { Plus, Paperclip, ImagePlus, FileCode, Loader } from 'lucide-react';
import styles from './AddMenu.module.css';
import { t } from '../i18n';
import { menuKeys } from '../utils/menuKeys';
import { ADD_MENU_OPEN_DELAY, ADD_MENU_CLOSE_DELAY, menuButtonKey, addMenuItems, clickResult } from '../utils/addMenu';

// The "+" of the message box (utils/addMenu.js): one button instead of the separate buttons for files, images and
// prompt templates. The menu opens upwards (the box sits at the bottom of the window) and starts at the inline start,
// so it is on the right in Arabic and Persian.
export default function AddMenu({ onAddFile, onAddImage, onAddTemplate, uploading = false }) {
  const [open, setOpen] = useState(false);
  const openedBy = useRef(null); // 'hover' | 'click' | 'key'
  const timer = useRef(null);
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const focusOnOpen = useRef(null); // 'first' | 'last'
  const menuId = useId();

  const clearTimer = () => { if (timer.current) { clearTimeout(timer.current); timer.current = null; } };
  const show = (by, focus = null) => { clearTimer(); openedBy.current = by; focusOnOpen.current = focus; setOpen(true); };
  const hide = (returnFocus = false) => {
    clearTimer(); openedBy.current = null; setOpen(false);
    if (returnFocus) buttonRef.current?.focus();
  };

  useEffect(() => () => clearTimer(), []);

  // the keyboard opened it: the focus goes to the first (or last) item
  useEffect(() => {
    if (!open || !focusOnOpen.current) return;
    const items = [...(menuRef.current?.querySelectorAll('[role="menuitem"]') || [])].filter((el) => !el.disabled);
    const el = focusOnOpen.current === 'last' ? items[items.length - 1] : items[0];
    focusOnOpen.current = null;
    el?.focus();
  }, [open]);

  // a click or tap anywhere else closes it
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (wrapRef.current && !wrapRef.current.contains(e.target)) hide(); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);

  // hover: only a real mouse (a tap sends pointerenter too, the click handles it)
  const onPointerEnter = (e) => {
    if (e.pointerType !== 'mouse') return;
    clearTimer();
    if (!open) timer.current = setTimeout(() => show('hover'), ADD_MENU_OPEN_DELAY);
  };
  const onPointerLeave = (e) => {
    if (e.pointerType !== 'mouse') return;
    clearTimer();
    if (open && openedBy.current === 'hover') timer.current = setTimeout(() => hide(), ADD_MENU_CLOSE_DELAY);
  };

  const onButtonClick = () => {
    const r = clickResult(open, openedBy.current);
    if (r.open) show(r.openedBy); else hide();
  };

  const onButtonKeyDown = (e) => {
    if (e.key === 'Escape' && open) { e.preventDefault(); hide(); return; }
    const where = menuButtonKey(e.key);
    if (!where) return;
    e.preventDefault();
    if (open) {
      const items = [...(menuRef.current?.querySelectorAll('[role="menuitem"]') || [])].filter((el) => !el.disabled);
      (where === 'last' ? items[items.length - 1] : items[0])?.focus();
    } else show('key', where);
  };

  const onMenuKeyDown = (e) => {
    if (e.key === 'Tab') { hide(true); return; }
    menuKeys(e, () => hide(true));
  };

  const choose = (action) => () => { hide(true); action?.(); };

  const ids = addMenuItems({ image: Boolean(onAddImage), templates: Boolean(onAddTemplate) });
  const ITEMS = {
    file: { icon: uploading ? <Loader size={18} className="spinner" /> : <Paperclip size={18} />, label: t('Add a file'), action: onAddFile, disabled: uploading,
      title: t('Attach files (PDF, Word, Excel, CSV, Markdown, text, JSON, XML, HTML, images) or drop them on the window') },
    image: { icon: <ImagePlus size={18} />, label: t('Add an image'), action: onAddImage, title: t('Ask about an image (or paste a screenshot into the message box)') },
    template: { icon: <FileCode size={18} />, label: t('Add a prompt template'), action: onAddTemplate },
  };

  return (
    <div className={styles.wrap} ref={wrapRef} onPointerEnter={onPointerEnter} onPointerLeave={onPointerLeave}>
      <button
        ref={buttonRef}
        type="button"
        className={`${styles.plus} ${open ? styles.plusOpen : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={t('Add a file, an image or a prompt template')}
        title={open ? undefined : t('Add a file, an image or a prompt template')}
        onClick={onButtonClick}
        onKeyDown={onButtonKeyDown}
      >
        {uploading ? <Loader size={22} className="spinner" /> : <Plus size={24} className={styles.plusIcon} aria-hidden="true" />}
      </button>
      {open && (
        <div className={styles.popup}>
          <div className={styles.panel}>
            <div id={menuId} ref={menuRef} role="menu" aria-label={t('Add to your message')} className={styles.menu} onKeyDown={onMenuKeyDown}>
              {ids.map((id) => (
                <button key={id} type="button" role="menuitem" tabIndex={-1} className={styles.item} disabled={ITEMS[id].disabled} title={ITEMS[id].title} onClick={choose(ITEMS[id].action)}>
                  <span className={styles.itemIcon} aria-hidden="true">{ITEMS[id].icon}</span>
                  <span>{ITEMS[id].label}</span>
                </button>
              ))}
            </div>
            <p className={styles.hint}>{onAddImage ? t('You can also drop files on the window or paste a screenshot into the message box.') : t('You can also drop files on the window.')}</p>
          </div>
        </div>
      )}
    </div>
  );
}
