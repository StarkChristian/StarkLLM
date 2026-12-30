// No imports: the tests run this file in Node. The note after "Add a letter or document" in the Inbox
// (components/Inbox.jsx): the letter is read first, then it shows up under New.
export function readingNote(reading, t) {
  if (!reading) return '';
  if (reading.failed) return t('Upload failed');
  return reading.files > 1
    ? t('Reading your letters… they will appear under New.')
    : t('Reading your letter… it will appear under New.');
}
