import { t } from '../i18n';

// A document that is ready, but of which some pages gave no readable text (backend: readable_text.py). The engine keeps
// it as the document's note: "Pages could not be read and were left out: 2, 5".
export function pagesLeftOut(doc) {
  const m = doc && doc.status === 'indexed' && String(doc.error_message || '').match(/^Pages could not be read and were left out: ([\d, ]+)$/);
  return m ? t('Page(s) {pages} could not be read and were left out.', { pages: m[1].trim() }) : null;
}
