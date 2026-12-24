import React, { useState, useRef, useEffect, useId } from 'react';
import { Plus, Paperclip, FolderOpen, ImagePlus, FileCode, Loader, Check } from 'lucide-react';
import styles from './AddMenu.module.css';
import { t } from '../i18n';
import HintButton from './HoverHint';
import { menuKeys } from '../utils/menuKeys';
import { ADD_MENU_OPEN_DELAY, ADD_MENU_CLOSE_DELAY, menuButtonKey, addMenuItems, clickResult } from '../utils/addMenu';

// The "+" of the message box (utils/addMenu.js): one button instead of the separate buttons for files, letters already
// in the documents, images and prompt templates, and below the heading "Modes" the ways of working that change what Send does (chat page F,
// issue #575): web task, compare models, terminal, each with one line that says what it does and a check mark while it
// is on. The menu opens upwards (the box sits at the bottom of the window) and starts at the inline start, so it is on
// the right in Arabic and Persian.
// modes: { webtask?, compare?, terminal? }, each { label, description, icon, checked, disabled (the reason), action }
export default function AddMenu({ onAddFile, onAddFromDocuments, onAddImage, onAddTemplate, uploading = false, modes = {}, modesNote = '', tour }) {
  const [open, setOpen] = useState(false);
  const openedBy = useRef(null); // 'hover' | 'click' | 'key'
  const timer = useRef(null);
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const focusOnOpen = useRef(null); // 'first' | 'last'
  const menuId = useId();
  const modesId = useId();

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
    const items = [...(menuRef.current?.querySelectorAll('[role^="menuitem"]') || [])].filter((el) => !el.disabled);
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
      const items = [...(menuRef.current?.querySelectorAll('[role^="menuitem"]') || [])].filter((el) => !el.disabled);
      (where === 'last' ? items[items.length - 1] : items[0])?.focus();
    } else show('key', where);
  };

  const onMenuKeyDown = (e) => {
    if (e.key === 'Tab') { hide(true); return; }
    menuKeys(e, () => hide(true));
  };

  const choose = (action) => () => { hide(true); action?.(); };

  const ids = addMenuItems({ docs: Boolean(onAddFromDocuments), image: Boolean(onAddImage), templates: Boolean(onAddTemplate), webTask: Boolean(modes.webtask), compare: Boolean(modes.compare), terminal: Boolean(modes.terminal) });
  const ITEMS = {
    file: { icon: uploading ? <Loader size={18} className="spinner" /> : <Paperclip size={18} />, label: t('Add a file'), action: onAddFile, disabled: uploading,
      title: t('Attach files (PDF, Word, Excel, CSV, Markdown, text, JSON, XML, HTML, images) or drop them on the window') },
    // a letter that is already in the workspace, for the next question (DocPicker.jsx)
    docs: { icon: <FolderOpen size={18} />, label: t('From my documents'), action: onAddFromDocuments, title: t('Attach a letter that is already in your documents to your next question') },
    image: { icon: <ImagePlus size={18} />, label: t('Add an image'), action: onAddImage, title: t('Ask about an image (or paste a screenshot into the message box)') },
    template: { icon: <FileCode size={18} />, label: t('Add a prompt template'), action: onAddTemplate },
  };
  const cut = ids.indexOf('|');
  const addIds = cut < 0 ? ids : ids.slice(0, cut);
  const modeIds = cut < 0 ? [] : ids.slice(cut + 1);
  const buttonName = modeIds.length ? t('Add to your message, or choose a mode') : t('Add a file, an image or a prompt template');
  // a mode that is off here (Offline, Confidential) stays in the list and can be reached with the keyboard; its second
  // line says why (aria-disabled, not disabled)
  const chooseMode = (m) => () => { if (m.disabled) return; hide(true); m.action?.(); };

  return (
    <div className={styles.wrap} ref={wrapRef} onPointerEnter={onPointerEnter} onPointerLeave={onPointerLeave}>
      <HintButton
        ref={buttonRef}
        className={`${styles.plus} ${open ? styles.plusOpen : ''}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        name={buttonName}
        text={t('Opens the list of what you can add to your message.')}
        data-tour={tour}
        onClick={onButtonClick}
        onKeyDown={onButtonKeyDown}
      >
        {uploading ? <Loader size={22} className="spinner" /> : <Plus size={24} className={styles.plusIcon} aria-hidden="true" />}
      </HintButton>
      {open && (
        <div className={styles.popup}>
          <div className={styles.panel}>
            <div id={menuId} ref={menuRef} role="menu" aria-label={t('Add to your message')} className={styles.menu} onKeyDown={onMenuKeyDown}>
              {addIds.map((id) => (
                <button key={id} type="button" role="menuitem" tabIndex={-1} className={styles.item} disabled={ITEMS[id].disabled} title={ITEMS[id].title} onClick={choose(ITEMS[id].action)}>
                  <span className={styles.itemIcon} aria-hidden="true">{ITEMS[id].icon}</span>
                  <span>{ITEMS[id].label}</span>
                </button>
              ))}
              {modeIds.length > 0 && (
                <div role="group" aria-labelledby={`${modesId}h`} className={styles.modes}>
                  <div id={`${modesId}h`} className={styles.heading} aria-hidden="true">{t('Modes')}</div>
                  {modeIds.map((id) => {
                    const m = modes[id];
                    return (
                      <button key={id} type="button" role="menuitemcheckbox" aria-checked={Boolean(m.checked)} aria-disabled={m.disabled ? true : undefined} tabIndex={-1}
                        className={`${styles.item} ${styles.modeItem}`} aria-labelledby={`${modesId}${id}`} aria-describedby={`${modesId}${id}d`} onClick={chooseMode(m)}>
                        <span className={`${styles.itemIcon} ${styles[`tone_${id}`] || ''}`} aria-hidden="true">{m.icon}</span>
                        <span className={styles.itemText}>
                          <span id={`${modesId}${id}`} className={styles.itemLabel}>{m.label}</span>
                          <span id={`${modesId}${id}d`} className={styles.itemDesc}>{m.disabled || m.description}</span>
                        </span>
                        {m.checked && <Check size={16} className={styles.check} aria-hidden="true" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
            {modesNote && <p className={styles.hint}>{modesNote}</p>}
            <p className={styles.hint}>{onAddImage ? t('You can also drop files on the window or paste a screenshot into the message box.') : t('You can also drop files on the window.')}</p>
          </div>
        </div>
      )}
    </div>
  );
}
