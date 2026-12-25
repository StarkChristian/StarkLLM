// A click on a deadline notice of the desktop app (desktop/deadline-notice.js) opens the list of deadlines.
import { useEffect, useRef } from 'react';
import { deadlineBridge, openDeadlines } from '../utils/deadlineNotice';

export function useDeadlineNotice(app) {
  const latest = useRef(app);
  useEffect(() => { latest.current = app; });
  useEffect(() => {
    const bridge = deadlineBridge();
    return bridge ? bridge.onOpen((place) => openDeadlines(latest.current, place)) : undefined;
  }, []);
}
