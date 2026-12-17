// The chat window while a web task works beside it (MSI demo film v2, 17 Dec: the task window on the right half covered
// the chat's question and confirm cards, "Diesen Klick erlauben", while its bar said "Sie sind dran"). The chat goes to
// the part of the work area left of the task window, once a task, unless it is maximised, full screen or minimised; its
// old place comes back when the task window goes away at the end, unless the user moved the chat in the meantime.
// screen: () => Electron's screen (used once the app is ready); beside(area, taskBounds): browser-core.chatBesideTask.
function createChatPlace(screen, beside) {
  let before = null; // { chat, old, set }
  return {
    arrange(chat, task) {
      const s = screen();
      if (!s || chat.isMaximized() || chat.isFullScreen() || chat.isMinimized()) return false;
      const set = beside(s.getDisplayMatching(chat.getBounds()).workArea, task.getBounds());
      if (!set) return false;
      if (!before || before.chat !== chat) before = { chat, old: chat.getBounds() };
      before.set = set;
      chat.setBounds(set);
      return true;
    },
    restore() {
      const c = before;
      before = null;
      if (c && !c.chat.isDestroyed() && JSON.stringify(c.chat.getBounds()) === JSON.stringify(c.set)) c.chat.setBounds(c.old);
    },
    // a question or a confirm card waits in the chat: the chat above the task window, without taking the keyboard
    front(chat) {
      if (chat.isMinimized() || !chat.isVisible()) chat.showInactive();
      chat.moveTop();
    },
  };
}

module.exports = { createChatPlace };
