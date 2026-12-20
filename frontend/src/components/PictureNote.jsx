import React, { useState } from 'react';
import { ScanText } from 'lucide-react';
import { t, locale } from '../i18n';
import { UI_LOCALE, list } from '../utils/locale';
import { isolate } from '../utils/bidi';
import { pageList } from '../utils/documentHealth';
import { weakPictureModel } from '../utils/indexingError';
import { ocrLanguageName } from '../utils/ocrLanguages';
import AddReadingLanguage from './AddReadingLanguage';
import styles from './PictureNote.module.css';

// What a document's picture could not give (engine: services/picture_text.py): pages an AI model read because their
// text could not be recognized (read_by_model), and the language that is not read here yet (reading_hint). Nothing is
// downloaded from here: the button opens the settings.

export function readByModelText(pages) {
  return pages && pages.length > 0
    ? t('StarkLLM could not recognize the text on page(s) {pages}, so an AI model read them. It may be wrong: StarkLLM takes no dates, amounts or deadlines from these pages. Please read them yourself.', { pages: pageList(pages, 12, locale()) })
    : t('StarkLLM could not recognize the text on this picture, so an AI model read it. It may be wrong: StarkLLM takes no dates, amounts or deadlines from it. Please read the letter itself.');
}

// A scan that was hard to read (hard_scan): its dates and amounts may be missing or wrong, and no list says so by itself.
export const hardScanText = () => t('This scan was hard to read, so dates, amounts and other figures may be wrong or missing. Please check them in the original.');

export function readingHintText(hint) {
  const languages = list((hint.languages || []).map((code) => ocrLanguageName(code, UI_LOCALE, code)));
  if (hint.state === 'read_again') return t('StarkLLM can now read: {languages}. Choose "Re-index" for this document, so that its text is recognized.', { languages });
  if (hint.state === 'off') return t('The writing seems to be in one of these languages, which are installed but not turned on: {languages}. Turn the right one on in Settings > Reading photos and scans, then choose "Re-index" for this document.', { languages });
  return t('The writing seems to be in one of these languages, which are not installed for reading: {languages}. The administrator of this StarkLLM can add the right one in Settings > Reading photos and scans. Nothing is downloaded before that. Then choose "Re-index" for this document.', { languages });
}

/** Letters a list leaves out because only an AI model could read them (deadlines, the package for the tax advisor). */
export function NotInThisList({ files }) {
  if (!files || files.length === 0) return null;
  return (
    <p className={styles.note} role="note">
      <ScanText size={15} className={styles.icon} aria-hidden="true" />
      <span>{t('Not in this list, because only an AI model could read the picture: {files}. Please check these letters yourself.', { files: list(files.map(isolate)) })}</span>
    </p>
  );
}

/** Scans a list shows dates and amounts of although they were hard to read (deadlines). */
export function HardScanList({ files }) {
  if (!files || files.length === 0) return null;
  return (
    <p className={styles.note} role="note">
      <ScanText size={15} className={styles.icon} aria-hidden="true" />
      <span>{t('These scans were hard to read, so a date or an amount may be missing or wrong in this list: {files}. Please check them in the original.', { files: list(files.map(isolate)) })}</span>
    </p>
  );
}

/** The hint with its buttons; after a language was added it says how to go on. */
export function ReadingHint({ hint, token = null, onOpenSettings = null }) {
  const [added, setAdded] = useState([]);
  const now = added.length > 0 ? { ...hint, languages: added, state: 'read_again' } : hint;
  const openLanguages = () => {
    try { sessionStorage.setItem('starkllm_settings_section', 'ocr'); } catch { /* private mode */ }
    onOpenSettings();
  };
  return (
    <>
      <p>{readingHintText(now)}</p>
      {now.state !== 'read_again' && token && <AddReadingLanguage hint={now} token={token} onAdded={(code) => setAdded([code])} />}
      {now.state !== 'read_again' && onOpenSettings && (
        <button type="button" className={styles.open} onClick={openLanguages}>{t('Open Settings')}</button>
      )}
    </>
  );
}

export default function PictureNote({ doc, token = null, onOpenSettings = null }) {
  const read = doc?.read_by_model;
  const hint = doc?.reading_hint;
  const hard = doc?.hard_scan && doc.facts?.letter;  // only a letter has a date or an amount to be missed
  if (!read && !hint && !hard) return null;
  return (
    <div className={styles.note} role="note">
      <ScanText size={15} className={styles.icon} aria-hidden="true" />
      <div>
        {read && <p>{readByModelText(read.all ? [] : read.pages)}</p>}
        {hard && !read && <p>{hardScanText()}</p>}
        {doc.picture_model && <p>{weakPictureModel(doc.picture_model.name, doc.picture_model.better)}</p>}
        {hint && <ReadingHint hint={hint} token={token} onOpenSettings={onOpenSettings} />}
      </div>
    </div>
  );
}
