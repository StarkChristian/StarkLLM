// The conversation follows a growing answer only while the reader is at its end (utils/chatScroll.js). A step up stops
// it: the text stays where it is, however much is written below. It follows again when the reader comes back to the end,
// presses "To the newest", asks a question or opens a chat.
//
//   const follow = useChatFollow({ messages, chatId });
//   <div ref={follow.boxRef} onScroll={follow.onScroll}>…</div>
//   follow.away        the reader is further up: show the button
//   follow.toNewest()  to the end, and follow again
//   follow.goTo(key)   to one message (key: messageKey(msg, index) of utils/chatTurn.js); false when it is not there
//   follow.hold()      stand still from now on (after scrolling the box yourself)
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { messageKey } from '../utils/chatTurn';
import { AT_END_PX, distanceToEnd, followsAfterScroll, scrollToEnd, scrollToMessage } from '../utils/chatScroll';

// the newest question of the user: another one means a question was asked, or another chat was opened
export function newestQuestion(messages) {
  for (let k = messages.length - 1; k >= 0; k--) if (messages[k].role === 'user') return messageKey(messages[k], k);
  return '';
}

// gliding to a message takes less than this: coming past the end on the way is not "the reader is at the end"
export const GLIDE_MS = 1000;

export function useChatFollow({ messages, chatId }) {
  const [box, setBox] = useState(null);
  const [away, setAway] = useState(false);
  const state = useRef({ following: true, top: 0, box: null, question: '', chatId: null, glidingUntil: 0 });

  // what the reader did since the last look; also asked right before the box is moved, because the browser reports
  // scrolling a moment later and a word of the answer may come in between
  const look = useCallback(() => {
    const s = state.current;
    if (!box) return;
    if (s.box !== box) { s.box = box; s.following = true; } else if (performance.now() >= s.glidingUntil) s.following = followsAfterScroll(s.following, s.top, box);
    s.top = box.scrollTop;
    setAway(!s.following && distanceToEnd(box) > AT_END_PX);
  }, [box]);

  const stayAtEnd = useCallback(() => {
    look();
    const s = state.current;
    if (!box || !s.following) return;
    scrollToEnd(box);
    s.top = box.scrollTop;
  }, [box, look]);

  useLayoutEffect(() => {
    if (!box) return undefined;
    const s = state.current;
    look();
    const question = newestQuestion(messages);
    // a new chat that gets its number while its first answer is written is not another chat
    if (question !== s.question || (s.chatId != null && chatId !== s.chatId)) { s.following = true; s.glidingUntil = 0; setAway(false); }
    s.question = question;
    s.chatId = chatId;
    stayAtEnd();
    const timer = setTimeout(stayAtEnd, 50); // pictures and cards get their height a moment later
    return () => clearTimeout(timer);
  }, [box, messages, chatId, look, stayAtEnd]);

  // the message box below grows with its text, the window changes its size: the end stays in view
  useEffect(() => {
    if (!box || typeof ResizeObserver === 'undefined') return undefined;
    const seen = new ResizeObserver(stayAtEnd);
    seen.observe(box);
    return () => seen.disconnect();
  }, [box, stayAtEnd]);

  const hold = useCallback(() => {
    if (!box) return;
    Object.assign(state.current, { following: false, top: box.scrollTop, glidingUntil: performance.now() + GLIDE_MS });
    setAway(distanceToEnd(box) > AT_END_PX);
  }, [box]);

  const toNewest = useCallback(() => {
    if (!box) return;
    Object.assign(state.current, { following: true, top: box.scrollTop, glidingUntil: 0 });
    setAway(false);
    scrollToEnd(box, { smooth: true });
    box.focus({ preventScroll: true }); // the button goes away: the keyboard goes on in the conversation
  }, [box]);

  const goTo = useCallback((key, options) => {
    if (!scrollToMessage(box, key, options)) return false;
    hold();
    return true;
  }, [box, hold]);

  return { box, boxRef: setBox, onScroll: look, away, toNewest, goTo, hold };
}
