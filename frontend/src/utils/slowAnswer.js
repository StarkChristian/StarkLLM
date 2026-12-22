// An answer that took too long on this computer (small PC, 8 GB, no graphics card, December 2026: such answers were
// lost, and the chat said "*[Response timed out]*" and "You stopped this answer."). The engine ends a silent model
// itself and says so in the language of the chat (backend services/slow_answer.py); with the status note "too_slow"
// the page knows it and shows the button that opens the Model Hub. The page's own wait (180 s without a piece, for
// an engine that says nothing at all) says the same, in the language of the interface. What was written stays.
// No imports: the tests run this file in Node.

export const SLOW_NOTE = 'The answer took too long on this computer. Please ask a shorter or simpler question, or choose a faster model in the Model Hub.';
export const SLOW_CUT_NOTE = 'The answer took too long on this computer and stops here. It is not complete. Please ask a shorter or simpler question, or choose a faster model in the Model Hub.';
export const TOO_SLOW = 'too_slow';

// The note of the page's own wait, for answers.stop(answer, note): it stands behind what was written.
export function slowNote(answer, t) {
  answer.tooSlow = true;
  return t(String(answer.text || '').trim() ? SLOW_CUT_NOTE : SLOW_NOTE);
}

// Whether this answer ended because it took too long (status 'slow': as the engine stored it, after a reload): the Model Hub is offered under it.
export function tookTooLong(msg) {
  return Boolean(msg && msg.role === 'assistant' && (msg.tooSlow || msg.status === 'slow' || msg.streamStatus === TOO_SLOW));
}

// An answer the engine ended as too slow is no text of the model: no speed line, no second model after it.
export const endedTooSlow = (streamStatus) => streamStatus === TOO_SLOW;
