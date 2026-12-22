// The page whose button the user clicked in the chat ("Open starkllm.com", docs/open-website-from-chat.md), in
// StarkLLM's own browser window: in the start tab of a window that was just opened, else in a tab of its own, so a page
// the user is reading stays. Without an address the window opens as before. No Electron here.
async function show(url, { isWeb, hasTabs, openWindow, openPage }) {
  if (url && !isWeb(url)) return { error: 'address' };
  const before = hasTabs();
  const r = openWindow();
  if (url && r && r.ok) await openPage(url, { fresh: before });
  return r;
}

module.exports = { show };
