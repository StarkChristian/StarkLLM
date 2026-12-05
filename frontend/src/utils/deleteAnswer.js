import { t } from '../i18n';

// What the engine says when something could not be deleted, or not completely (backend: core/index_retry.py). Only a
// store that is in use says so; a damaged one and a locked protection have their own words.
export function deleteProblem(status, detail, fallback) {
  if (status === 423) return t('StarkLLM is locked. Please unlock it first.');
  if (detail && detail.code === 'index_busy') return t('The search index is in use right now, so nothing was deleted. Please try again in a moment.');
  if (detail && detail.code === 'index_damaged') return t('The search index could not be changed; it may be damaged. Nothing was deleted. Close StarkLLM completely and open it again; if this stays, restore a backup or delete the whole workspace.');
  return (typeof detail === 'string' && detail) || (detail && detail.message) || fallback;
}

// the text of something that was deleted is still to be removed from the index
export function deletedLater(body) {
  return body && body.index === 'later' ? t('Deleted. Its search data could not be removed now; StarkLLM does it at the next start.') : null;
}
