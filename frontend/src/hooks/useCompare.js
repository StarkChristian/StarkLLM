// "Compare two models": a second local model answers the same question beside the first, and "Keep this answer"
// makes its answer the one of the chat. Moved out of App.jsx as it was (2.11 split).
import { t } from '../i18n';
import { newTurnId, patchTurn } from '../utils/chatTurn';

export function useCompare({ setMessages, getHeaders, messages, toast, activeChatId }) {
  // ── Two models side by side (docs/roadmap-2026-12.md, R4) ──
  const updateCompare = (turnId, fn) => setMessages(prev => patchTurn(prev, turnId, m => ({ compare: fn(m.compare || {}) })));

  const runComparison = async (body, primaryModel, answer) => {
    const signal = answer.controller.signal;
    const compareId = newTurnId();
    answer.requestIds.push(compareId);
    body = { ...body, request_id: compareId };
    const update = (fn) => updateCompare(answer.turnId, fn);
    update(() => ({ model: body.model, primaryModel: primaryModel || '', content: '', status: 'running' }));
    const started = performance.now();
    try {
      const res = await fetch('/api/v1/chat/', { method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), signal, body: JSON.stringify(body) });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let full = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        full += decoder.decode(value, { stream: true });
        update(c => ({ ...c, content: full }));
      }
      const sec = Math.max(0.1, (performance.now() - started) / 1000);
      const tokens = Math.max(1, Math.round(full.trim().split(/\s+/).filter(Boolean).length * 1.3));
      update(c => ({ ...c, content: full, status: full.trim() ? 'done' : 'error', timeSec: sec.toFixed(1), tokPerSec: (tokens / sec).toFixed(1) }));
    } catch (err) {
      update(c => ({ ...c, status: err.name === 'AbortError' ? 'stopped' : 'error' }));
    }
  };

  // "Keep this answer": the second model's answer becomes the answer of the chat (saved by the engine)
  const handleKeepCompared = async (index, keepSecond) => {
    const msg = messages[index];
    if (!msg || !msg.compare) return;
    if (!keepSecond) {
      setMessages(prev => prev.map((m, k) => (k === index ? { ...m, compare: null } : m)));
      return;
    }
    const c = msg.compare;
    const question = index > 0 && messages[index - 1].role === 'user' ? messages[index - 1].content : '';
    if (!question) { toast.error(t('The answer could not be kept.')); return; }
    try {
      const res = await fetch(`/api/v1/chat/session/${activeChatId}/keep-answer`, {
        method: 'POST', headers: getHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ content: c.content, question }),
      });
      if (!res.ok) throw new Error(`API error: ${res.status}`);
      setMessages(prev => prev.map((m, k) => (k === index ? {
        ...m, content: c.content, compare: null, answeredBy: c.model,
        speedStats: c.tokPerSec ? { tokPerSec: c.tokPerSec, tokens: Math.round(Number(c.tokPerSec) * Number(c.timeSec)), timeSec: c.timeSec } : m.speedStats,
      } : m)));
    } catch (e) {
      console.error('Keeping the answer failed:', e);
      toast.error(t('The answer could not be kept.'));
    }
  };

  return { runComparison, handleKeepCompared };
}
