import { t, tIn } from '../i18n';
import { list } from './locale';

export { citedSources } from './citedSources.js';

// The backend labels a source as "file (locator)" in English: "letter.pdf (Page 2 (OCR))", "IMG_1.jpg (Image (OCR))",
// "notes.md (Chunk 3)". These turn the locator into words in the UI language.
const LOCATOR = /^(.*?\.[A-Za-z0-9]{1,8})\s*\((.*)\)\s*$/;

// lang: the language of the answer the source belongs to (its chip follows it, like the other notices of the answer);
// without it, the interface language
export function readableLocator(locator, lang) {
  const tr = (text, values) => (lang ? tIn(lang, text, values) : t(text, values));
  let how = '';
  let rest = String(locator || '').trim();
  const m = rest.match(/^(.*?)\s*\((OCR|Vision)\)$/);
  if (m) {
    rest = m[1];
    how = m[2] === 'OCR' ? tr('read from the image') : tr('described by the image model');
  }
  let where = rest;
  let p;
  if ((p = rest.match(/^Page (\d+)$/))) where = tr('Page {page}', { page: Number(p[1]) });
  else if (rest === 'Image') where = tr('Photo');
  else if ((p = rest.match(/^Chunk (\d+)$/))) where = tr('Part {part}', { part: Number(p[1]) });
  else if ((p = rest.match(/^Time (\d{2}:\d{2}:\d{2})$/))) where = tr('at {time}', { time: p[1] });
  else if ((p = rest.match(/^Sheet '(.+)' \(chunk (\d+)\)$/))) where = tr('Sheet "{sheet}"', { sheet: p[1] });
  else if ((p = rest.match(/^Section: '(.+)'(?: \(chunk \d+\)| Chunk \d+)?$/))) where = tr('Section "{section}"', { section: p[1] });
  return how ? list([where, how]) : where;
}

export function readableSource(label, lang) {
  const m = String(label).match(LOCATOR);
  if (!m) return String(label);
  return `${m[1]} · ${readableLocator(m[2], lang)}`;
}
