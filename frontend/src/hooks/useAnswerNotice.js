// A click on "Your answer is ready" (desktop/answer-notice.js) opens that chat.
import { useEffect, useRef } from 'react';
import { noticeBridge } from '../utils/answerReady';

export { tellReady } from '../utils/answerReady';

// go(item): the way to a chat that the global search uses; show(view): setActiveView
export function openAnswer({ workspaceId, chatId }, { workspaces, activeChatId, show, go }) {
  if (chatId === activeChatId) show('chat'); // it is open: the user keeps the place in it
  else if (workspaces.some((w) => w.id === workspaceId)) go({ type: 'chat', id: chatId, workspace_id: workspaceId });
  // else: the workspace is gone, or another account is signed in
}

export function useAnswerNotice(app) {
  const latest = useRef(app);
  useEffect(() => { latest.current = app; });
  useEffect(() => {
    const bridge = noticeBridge();
    return bridge ? bridge.onOpen((place) => openAnswer(place, latest.current)) : undefined;
  }, []);
}
