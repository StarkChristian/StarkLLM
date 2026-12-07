import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './a11y.css'
import './themes-extra.css'
import { savedTheme, schemeOf } from './utils/themeIds'
import App from './App.jsx'

// Apply saved theme before first render to avoid flash
// (a removed theme moves to its replacement; data-scheme lets the styles of all light themes share one selector)
const startTheme = savedTheme(localStorage);
document.documentElement.setAttribute('data-theme', startTheme);
document.documentElement.setAttribute('data-scheme', schemeOf(startTheme));

import { ToastProvider } from './components/Toast';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ToastProvider>
      <App />
    </ToastProvider>
  </StrictMode>,
)
