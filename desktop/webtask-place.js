// The chat window while a web task works beside it (MSI demo film v2, 17 Dec: the task window on the right half covered
// the chat's question and confirm cards, "Diesen Klick erlauben", while its bar said "Sie sind dran"). The chat goes to
// the part of the work area left of the task window, once a task, unless it is maximised, full screen or minimised; its
// old place comes back when the task window goes away at the end, unless the user moved the chat in the meantime.
// screen: () => Electron's screen (used once the app is ready); beside(area, taskBounds): browser-core.chatBesideTask.
// The chat window has a minimum width (main.js: 1080 px) that would make it wider than the space left of the task window
// (MSI film v3: 1080 instead of 840 px, 240 px under the task window): it is lowered for the task and put back after.
// Where the chat really is after the move is what counts for "the user moved it" (Windows may round the bounds).
const near = (a, b) => ['x', 'y', 'width', 'height'].every((k) => Math.abs(a[k] - b[k]) <= 2);
function createChatPlace(screen, beside) {
  let before = null; // { chat, old, min, set }
  const place = {
    arrange(chat, task) {
      const s = screen();
      if (!s || chat.isMaximized() || chat.isFullScreen() || chat.isMinimized()) return false;
      const set = beside(s.getDisplayMatching(chat.getBounds()).workArea, task.getBounds());
      if (!set) return false;
      if (!before || before.chat !== chat) before = { chat, old: chat.getBounds(), min: chat.getMinimumSize() };
      chat.setMinimumSize(Math.min(before.min[0], set.width), Math.min(before.min[1], set.height));
      chat.setBounds(set);
      before.set = chat.getBounds();
      return true;
    },
    restore() {
      const c = before;
      before = null;
      if (!c || c.chat.isDestroyed()) return;
      if (near(c.chat.getBounds(), c.set)) c.chat.setBounds(c.old);
      c.chat.setMinimumSize(c.min[0], c.min[1]);
    },
    // a question or a confirm card waits in the chat: the chat above the task window, without taking the keyboard
    front(chat) {
      if (chat.isMinimized() || !chat.isVisible()) chat.showInactive();
      chat.moveTop();
    },
    // the task window is closed, hidden or minimised (by the user or at the end of the task, also one the user had
    // brought up himself): the chat goes back to its earlier size and place, unless the user moved it (restore). A
    // task that goes on arranges the chat again when its window comes back. current: () => the running task or null.
    follow(task, current) {
      const back = () => { const now = current(); if (now) now.arranged = false; place.restore(); };
      for (const event of ['hide', 'minimize', 'closed']) task.on(event, back);
    },
  };
  return place;
}

module.exports = { createChatPlace };
