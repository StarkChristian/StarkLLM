// Small helpers of the "Document health" view and the "no good source" notice (2.7). Pure, so tests can import them.
import { formatCount, formatSize, joinList } from '../i18n/locales.js';

/** "1, 2, 3, 7" and, for long lists, "1, 2, 3 … (+12)"; numbers and commas of the locale (§54). */
export function pageList(pages, max = 12, locale = 'en') {
  const list = (pages || []).filter((p) => Number.isFinite(p)).map((p) => formatCount(p, locale, { grouping: false }));
  if (list.length <= max) return joinList(list, locale);
  return `${joinList(list.slice(0, max), locale)} … (+${formatCount(list.length - max, locale)})`;
}

/** Bytes as whole megabytes, the way download sizes are shown ("358 MB"), in the locale's digits (§54: the
 *  reranker's "358 MB" stayed Latin in the Persian UI). Persian writes the word, as its translations do. */
export function megabytes(bytes, locale = 'en') {
  const n = !Number.isFinite(bytes) || bytes <= 0 ? 0 : Math.max(1, Math.round(bytes / 1e6));
  if (/^fa\b/.test(locale)) return `${formatCount(n, locale)} \u0645\u06af\u0627\u0628\u0627\u06cc\u062a`;
  return formatSize(n, 'MB', locale);
}

/** What the "no good source" notice suggests: check the document, rephrase, and web search unless it was on. */
export function noSourceActions(warning) {
  return warning && warning.web ? ['check', 'rephrase'] : ['check', 'rephrase', 'web'];
}

/** Warnings of an answer split for display: serious ones (red), notes (yellow) and the "no good source" notice. */
export function splitWarnings(warnings) {
  const all = warnings || [];
  return {
    noSource: all.find((w) => w.kind === 'no_good_source') || null,
    serious: all.filter((w) => w.kind !== 'account_change' && w.kind !== 'no_good_source'),
    notes: all.filter((w) => w.kind === 'account_change'),
  };
}

/** Download progress of the reranker in percent (0-100), or null when nothing is downloading. */
export function downloadPercent(download) {
  if (!download || download.state !== 'downloading' || !download.total) return null;
  return Math.min(100, Math.floor((download.done / download.total) * 100));
}
