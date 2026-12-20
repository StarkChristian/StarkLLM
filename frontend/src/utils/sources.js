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
  else if (rest === 'summary of the whole document') where = tr('Summary of the whole document');
  else if ((p = rest.match(/^Chunk (\d+)$/))) where = tr('Part {part}', { part: Number(p[1]) });
  else if ((p = rest.match(/^Time (\d{2}:\d{2}:\d{2})$/))) where = tr('at {time}', { time: p[1] });
  else if ((p = rest.match(/^Sheet '(.+)' \(chunk (\d+)\)$/))) where = tr('Sheet "{sheet}"', { sheet: p[1] });
  else if ((p = rest.match(/^Section: '(.+)'(?: \(chunk \d+\)| Chunk \d+)?$/))) where = tr('Section "{section}"', { section: p[1] });
  return how ? list([where, how]) : where;
}

// A source in two parts: the file name and the place in it, in words ("" when the label has no place). The chip under
// an answer shows them as two isolates (components/SourceChipText.js): a Latin file name must not pull the place of a
// Persian answer to its side (rc3: "rc2-test-anbar.txt · Part 1" read as "Part 1 · rc2-test-anbar.txt").
export function sourceParts(label, lang) {
  const m = String(label).match(LOCATOR);
  if (!m) return { file: String(label), place: '' };
  return { file: m[1], place: readableLocator(m[2], lang) };
}

export function readableSource(label, lang) {
  const { file, place } = sourceParts(label, lang);
  return place ? `${file} · ${place}` : file;
}
