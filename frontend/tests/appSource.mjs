// The source of the app window as one text: App.jsx and the parts moved out of it (2.11 split). Tests that look for
// code in "the app" read this, so moving code out of App.jsx does not change what they check.
import { readFileSync } from 'node:fs';

export const APP_PARTS = ['App.jsx', 'components/AppModals.jsx', 'hooks/useCompare.js', 'hooks/useImageQuestion.js', 'hooks/useWorkspaceDocs.js', 'hooks/useWebTaskRun.js'];

export const appSource = () =>
  APP_PARTS.map((f) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n')).join('\n');
