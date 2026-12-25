import React, { useCallback, useEffect, useRef, useState } from 'react';
import MorningBriefCard from './MorningBriefCard';
import { CHECK_MS, briefNotice, briefQuery, briefSections, dueBrief, runReport, wantsNotice } from '../utils/routines';

// Runs the routines while StarkLLM is open (docs/design/safe-agent.md section 8). Once a minute it asks the engine
// whether one is due; the morning brief then reads GET /api/v1/brief, shows its card and reports the run (cause,
// outcome, number of parts: never the content). "Run now" in Settings sends the event below.
export const RUN_NOW_EVENT = 'starkllm:run-routine';

export default function RoutineRunner({ token, workspaceId, onOpenDocument }) {
  const [sections, setSections] = useState(null);
  const busy = useRef(false);

  const run = useCallback(async (forced) => {
    if (!token || busy.current) return;
    busy.current = true;
    const headers = { Authorization: `Bearer ${token}` };
    try {
      const res = await fetch('/api/v1/routines', { headers });
      if (!res.ok) return;
      const view = await res.json();
      const routine = forced ? (view.routines || []).find((r) => r.id === forced) : dueBrief(view);
      if (!routine) return;
      const brief = await fetch(`/api/v1/brief${briefQuery(workspaceId, routine.last_run_at)}`, { headers });
      if (!brief.ok) return; // an engine without the brief: nothing ran, nothing is reported
      const shown = briefSections(await brief.json());
      setSections(shown);
      const report = runReport(forced ? 'run_now' : routine.due, shown);
      const notice = briefNotice();
      if (!forced && notice && wantsNotice(routine, report)) notice.briefReady(); // the text is fixed in the desktop app
      await fetch(`/api/v1/routines/${routine.id}/runs`, {
        method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify(report),
      });
    } catch (_) {
      // the engine is not ready yet: the next check
    } finally {
      busy.current = false;
    }
  }, [token, workspaceId]);

  useEffect(() => {
    if (!token) return undefined;
    run(null);
    const timer = setInterval(() => run(null), CHECK_MS);
    const now = (e) => run(e && e.detail && Number.isInteger(e.detail.id) ? e.detail.id : null);
    window.addEventListener(RUN_NOW_EVENT, now);
    return () => { clearInterval(timer); window.removeEventListener(RUN_NOW_EVENT, now); };
  }, [token, run]);

  if (!sections) return null;
  return <MorningBriefCard sections={sections} onClose={() => setSections(null)} onOpenDocument={onOpenDocument} />;
}
