import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { followTheme } from './utils/browserTheme'
import './index.css'
import './a11y.css'
import './themes-extra.css'
import './chatLayout.css'
import './fonts.css'
import { savedTheme, schemeOf } from './utils/themeIds'
import { savedChatLayout, applyChatLayout } from './utils/chatLayout'
import { installLineBreakKey } from './utils/lineBreakKey'
import { applyTextLook, savedTextLook, installTextSizeKeys } from './utils/textLook'
import App from './App.jsx'

// Apply saved theme before first render to avoid flash
// (a removed theme moves to its replacement; data-scheme lets the styles of all light themes share one selector)
const startTheme = savedTheme(localStorage);
document.documentElement.setAttribute('data-theme', startTheme);
document.documentElement.setAttribute('data-scheme', schemeOf(startTheme));
followTheme(); // the browser window of the desktop app wears the same colours
// the layout of the chat page (utils/chatLayout.js), apart from the colours: also before the first render
applyChatLayout(document.documentElement, savedChatLayout(localStorage));
// the size and the font of the text (Settings > Look); Ctrl/Cmd + Plus, Minus and 0 change the size
applyTextLook(document.documentElement, savedTextLook(localStorage));
installTextSizeKeys();

// Ctrl+Enter starts a new line, and choosing a Japanese or Chinese word sends nothing: in every text field
installLineBreakKey();

import { ToastProvider } from './components/Toast';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ToastProvider>
      <App />
    </ToastProvider>
  </StrictMode>,
)
