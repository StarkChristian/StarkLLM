// The question before a password, PIN, code, card number or IBAN becomes memory ("Remember this" and the memory
// panel): the engine does not save such text until the user says yes here. Cancel, Escape and closing mean no.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import ConfirmDialog from './ConfirmDialog';
import { t } from '../i18n';

/** [ask, dialog]: ask() opens the question and resolves to true (save) or false; render dialog in the component. */
export function useSecretSaveAsk() {
  const [open, setOpen] = useState(false);
  const resolver = useRef(null);
  const answer = useCallback((yes) => {
    const resolve = resolver.current;
    resolver.current = null;
    setOpen(false);
    if (resolve) resolve(yes === true);
  }, []);
  const ask = useCallback(() => new Promise((resolve) => {
    if (resolver.current) resolver.current(false); // a second question answers the first with no
    resolver.current = resolve;
    setOpen(true);
  }), []);
  useEffect(() => () => { if (resolver.current) resolver.current(false); resolver.current = null; }, []); // closed: no
  const dialog = open ? (
    <ConfirmDialog
      title={t('Save this in memory?')}
      message={t('This text looks like a password, PIN, code, card number or bank account number (IBAN). If you save it, StarkLLM keeps it in memory and uses it in later chats.')}
      confirmLabel={t('Save anyway')}
      cancelLabel={t('Do not save')}
      onConfirm={() => answer(true)}
      onCancel={() => answer(false)}
    />
  ) : null;
  return [ask, dialog];
}
