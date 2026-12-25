// What the app window may open and which page may use the desktop bridge (roadmap phase 0, "secure Electron").
// The bridge (preload) hands out the local session token: a foreign page that got it could read every document.
// So only StarkLLM's own page (same origin, not just the same text prefix) may use it, links to other sites open in
// the user's browser, and the window never navigates away from the app.

function originOf(url) {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

function sameOrigin(url, appUrl) {
  const a = originOf(url);
  return !!a && a !== 'null' && a === originOf(appUrl);
}

function isWebLink(url) {
  return /^https?:\/\//i.test(url || '');
}

// Permissions a page may get: only the app's own page, and only what StarkLLM uses (microphone for voice input,
// writing to the clipboard, full screen). Electron grants everything to every page unless told otherwise.
const APP_PERMISSIONS = new Set(['media', 'clipboard-sanitized-write', 'fullscreen']);

function permissionAllowed(permission, requestingUrl, appUrl, details = {}) {
  if (!sameOrigin(requestingUrl, appUrl) || !APP_PERMISSIONS.has(permission)) return false;
  if (permission === 'media' && Array.isArray(details.mediaTypes) && details.mediaTypes.some((t) => t !== 'audio')) {
    return false; // voice input needs the microphone, never the camera
  }
  return true;
}

// "Record a meeting" with the sound of this PC (2.8): a screen capture gives Windows' loopback sound. Allowed only on
// Windows, only to the app's own page, and only within a few seconds after the page armed it through the bridge (the
// recorder does that right before it asks), so no other code path gets a picture of the screen.
const DISPLAY_ARM_MS = 15000;

function displayCaptureAllowed(requestingUrl, appUrl, armedAt, now = Date.now(), platform = process.platform) {
  if (platform !== 'win32' || !sameOrigin(requestingUrl, appUrl)) return false;
  if (typeof armedAt !== 'number') return false;
  return now >= armedAt && now - armedAt <= DISPLAY_ARM_MS;
}

// The app is one page. Other addresses of the same origin (the engine's answers, files) are never opened in the window.
function isAppPage(url, appUrl) {
  if (!sameOrigin(url, appUrl)) return false;
  return ['/', '/index.html'].includes(new URL(url).pathname);
}

// What a link or a script in the window may do (will-navigate, will-redirect). current: the page that is shown.
// 'allow'; 'browser' (a web link: the user's browser opens it); 'retry', 'continue', 'settings', 'install-ollama', 'update' (the buttons of the
// app's own start-problem page, which only the main process can show: a page of the app or a document cannot use them);
// 'deny' for everything else.
const OWN_ACTIONS = { 'starkllm-retry:': 'retry', 'starkllm-continue:': 'continue', 'starkllm-install-ollama:': 'install-ollama', 'starkllm-update:': 'update', 'starkllm-settings:': 'settings' };
function navigation(url, { current, appUrl, ownPages = [] }) {
  const own = String(current || '').startsWith('data:text/html;charset=utf-8,') || ownPages.includes(String(current || '').split(/[?#]/)[0]);
  const action = Object.keys(OWN_ACTIONS).find((scheme) => String(url).startsWith(scheme));
  if (action) return own ? OWN_ACTIONS[action] : 'deny';
  if (isAppPage(url, appUrl)) return 'allow';
  if (isWebLink(url) && !sameOrigin(url, appUrl)) return 'browser';
  return ownPages.includes(String(url).split(/[?#]/)[0]) && own ? 'allow' : 'deny';
}

module.exports = { isAppPage, navigation, sameOrigin, isWebLink, permissionAllowed, originOf, displayCaptureAllowed, DISPLAY_ARM_MS };
