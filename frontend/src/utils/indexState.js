// The state of the search index that comes with the lists of dates (backend: dashboard.index_state). An engine of an
// older version sends none: then nothing is known, and nothing is shown.
export function indexUnreadable(index) {
  return index?.state === 'unreadable';
}
