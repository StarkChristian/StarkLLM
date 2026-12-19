import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './a11y.css'
import './themes-extra.css'
import './chatLayout.css'
import { savedTheme, schemeOf } from './utils/themeIds'
import { savedChatLayout, applyChatLayout } from './utils/chatLayout'
import { followTheme } from './utils/browserTheme'
import App from './App.jsx'

// Apply saved theme before first render to avoid flash
// (a removed theme moves to its replacement; data-scheme lets the styles of all light themes share one selector)
const startTheme = savedTheme(localStorage);
document.documentElement.setAttribute('data-theme', startTheme);
document.documentElement.setAttribute('data-scheme', schemeOf(startTheme));
// the layout of the chat page (utils/chatLayout.js), apart from the colours: also before the first render
applyChatLayout(document.documentElement, savedChatLayout(localStorage));
followTheme(); // the browser window of the desktop app wears the same colours

import { ToastProvider } from './components/Toast';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ToastProvider>
      <App />
    </ToastProvider>
  </StrictMode>,
)
