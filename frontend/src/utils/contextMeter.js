// The context meter of a chat (components/ContextMeter.jsx): how full the AI model's window was in the last request,
// and the running summary of the older messages (backend services/chat_summary.py). Pure functions, tested without React.

export const contextUrl = (chatId) => `/api/v1/chat/session/${encodeURIComponent(chatId)}/context`;
export const contextSummaryUrl = (chatId) => `${contextUrl(chatId)}/summary`;

// 'ok' below 65 % (the engine summarises from there), 'high' up to 90 %, 'full' above
export function contextLevel(percent) {
  if (percent === null || percent === undefined || percent === '') return '';
  const p = Number(percent);
  if (!Number.isFinite(p)) return '';
  return p >= 90 ? 'full' : p >= 65 ? 'high' : 'ok';
}

// what the meter shows, from the engine's state; null: nothing (no request measured yet and no summary)
export function meterView(state, { generating = false } = {}) {
  if (!state || typeof state !== 'object') return null;
  const percent = Number.isFinite(state.percent) ? Math.max(0, Math.min(100, Math.round(state.percent))) : null;
  const summary = typeof state.summary === 'string' && state.summary.trim() ? state.summary : '';
  if (percent === null && !summary) return null;
  return {
    percent,
    level: contextLevel(percent),
    summary,
    folded: Number(state.summarised_messages) || 0,
    // "summarise now": a chat that is half full, without a summary, while no answer is being written
    offerSummary: !summary && !generating && percent !== null && percent >= 50,
  };
}
