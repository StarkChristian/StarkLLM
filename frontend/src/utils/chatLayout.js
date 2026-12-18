// The layout of the chat page (chat page F, issue #575), apart from the colour theme: where the parts of the page are
// and how answers are set, not their colours. 'standard' is F, the default. 'paper' (answers as sheets) and 'focus'
// (no avatar column, the box in the middle of the start page) come later as choices under Settings › Appearance; until
// then every saved value means 'standard'. main.jsx puts the layout on <html data-chat-layout> before the first
// render, like data-theme, so a layout is CSS of its own ([data-chat-layout="…"]) and needs no change of the markup.
export const CHAT_LAYOUT_KEY = 'starkllm_chat_layout';
export const CHAT_LAYOUTS = ['standard'];
export const DEFAULT_CHAT_LAYOUT = 'standard';

export function savedChatLayout(storage) {
  let value = null;
  try { value = storage ? storage.getItem(CHAT_LAYOUT_KEY) : null; } catch { value = null; }
  return CHAT_LAYOUTS.includes(value) ? value : DEFAULT_CHAT_LAYOUT;
}

export function applyChatLayout(root, layout) {
  const value = CHAT_LAYOUTS.includes(layout) ? layout : DEFAULT_CHAT_LAYOUT;
  if (root && root.setAttribute) root.setAttribute('data-chat-layout', value);
  return value;
}
