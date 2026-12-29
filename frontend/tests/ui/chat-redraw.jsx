// The chat as App.jsx puts it on the page: the handlers are new with every drawing (chatRedraw.test.mjs).
import React from 'react';
import { flushSync } from 'react-dom';
import { createRoot } from 'react-dom/client';
import ChatArea from '../../src/components/ChatArea.jsx';
import { ToastProvider, useToast } from '../../src/components/Toast.jsx';

export function chatIn(element) {
  const root = createRoot(element);
  const show = (messages, { said = () => {}, ...props } = {}) => flushSync(() => root.render(
    <ToastProvider>
      <ChatArea messages={messages} isGenerating workspaceId={1} chatId={5} token="x"
        onRegenerate={(i) => said('regenerate', i)} onEdit={(i, text) => said('edit', i, text)} onExport={() => {}} onExportAnswer={() => {}}
        onKeepCompared={() => {}} onSummarize={() => {}} onRetryMessage={() => {}} onSelectStarter={() => {}} onOpenChat={() => {}} onOpenMemory={() => {}}
        onUpload={() => {}} webTaskActions={{ onReply: () => {}, onRunAsTask: null, onShowWindow: () => {} }} {...props} />
    </ToastProvider>,
  ));
  show.close = () => root.unmount(); // an open chat tells the engine so every few minutes: without this the test never ends
  return show;
}

// what useToast() hands out, each time the page is drawn (chatRedraw.test.mjs)
export function toastsIn(element) {
  const root = createRoot(element);
  const seen = [];
  const Probe = () => { seen.push(useToast()); return null; };
  const show = () => flushSync(() => root.render(<ToastProvider><Probe /></ToastProvider>));
  show.seen = seen;
  show.close = () => root.unmount();
  return show;
}
