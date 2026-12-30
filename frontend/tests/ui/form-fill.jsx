// "Fill in" of a PDF form for formFill.test.mjs: the real component, drawn into the small page of miniDom.mjs
import React from 'react';
import { createRoot } from 'react-dom/client';
import FormFill from '../../src/components/FormFill.jsx';

export function formIn(page, form) {
  const root = createRoot(page);
  root.render(<FormFill form={form} workspaceId={1} documentId={2} token="T" />);
  return () => root.unmount();
}
