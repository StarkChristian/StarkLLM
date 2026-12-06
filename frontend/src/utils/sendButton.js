// Send and Stop are one button: Stop stands where Send was the moment a question is sent. A double click on Send (MSI,
// 2.7.1-t1, B13: 90 ms between the clicks) sent the question with its first click and stopped the answer with its
// second, and a double click on Stop sent the next question that was being typed.
// The system's own limit for a double click is 500 ms. No imports: the tests run this file in Node.
export const SEND_STOP_GUARD_MS = 600;

// What a click (or Enter/Space on the button) does: 'send', 'stop' or 'nothing'. The times are those of the last change
// of the button: when the answer began (Stop appeared) and when Stop was pressed (Send came back).
export function sendButtonAction({ isGenerating, now, startedAt = -Infinity, stoppedAt = -Infinity, guard = SEND_STOP_GUARD_MS }) {
  if (isGenerating) return now - startedAt < guard ? 'nothing' : 'stop';
  return now - stoppedAt < guard ? 'nothing' : 'send';
}
