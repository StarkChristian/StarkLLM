import React from 'react';
import { CheckCircle, Circle, CircleHelp, ExternalLink, LogIn, RefreshCw, ShieldCheck } from 'lucide-react';
import { t } from '../i18n';
import { count } from '../utils/locale';
import { setupSteps, setupReady, ltr } from '../utils/n8nSetup';

const titleOf = (id) => ({
  running: t('Start n8n'),
  account: t('Create an account in your n8n'),
  mcp: t('Switch on the MCP access of n8n'),
  signin: t('Connect StarkLLM to n8n'),
  local: t('Allow your n8n for Lucy by StarkLLM'),
}[id]);

// plain: the setting is copied from here, so no invisible direction marks in it
export const otherAddressText = (o) => t('This n8n calls itself {named}, but here it has the address {address}. For the sign-in both must be the same. Start n8n with the setting N8N_EDITOR_BASE_URL={plain} (in Docker also WEBHOOK_URL={plain}), then check again. Or use an access token below.', { named: ltr(o.named), address: ltr(o.address), plain: o.address });

// what the app found at the address in the field (desktop/n8n-setup.js look). 19 Dec 2026: "n8n does not answer" without
// the address; the user's n8n was on another port, and nothing said so
export const foundText = (found, address) => ({
  none: t('No n8n at {address}. Open n8n in your browser and look at its address bar: the same address must be here, also the number at its end. If n8n does not open there, start it first.', { address: ltr(address) }),
  other: t('Something answers at {address}, but it does not look like n8n. Open n8n in your browser and copy the address from its address bar.', { address: ltr(address) }),
  starting: t('{address} answers, but it is not ready yet. If you have just started n8n, wait a moment and check again.', { address: ltr(address) }),
  unknown: t('Something answers at {address}, but it does not say whether it is n8n.', { address: ltr(address) }),
  n8n: t('n8n found at {address}.', { address: ltr(address) }),
}[found] || '');

const helpOf = (id, { origin, allowedAs }, tokenOnly, other) => ({
  running: t('Start n8n on this PC, or correct the address above.'),
  account: t('n8n opens in your browser. Choose an e-mail address and a password there. The account belongs to your own n8n; StarkLLM does not see the password.'),
  mcp: t('n8n opens its MCP settings in your browser. Click “Enable” there, then come back to StarkLLM. If n8n shows its start page instead: Settings › AI › Instance level MCP.'),
  signin: other ? otherAddressText(other) : tokenOnly ? t('This n8n offers no sign-in for apps. Use an access token instead.') : t('n8n opens in your browser and asks whether StarkLLM may work with it. Allow it there, then come back.'),
  local: allowedAs ? t('Here n8n has the address {address}, but Lucy by StarkLLM may open {allowed}. StarkLLM counts them as two different addresses. Use the allowed one here too, or allow the other one as well.', { address: ltr(origin), allowed: ltr(allowedAs) }) : t('Only needed if you want to watch StarkLLM build a workflow in the n8n editor. Privacy & network opens with the address filled in: click “Add” and answer the question.'),
}[id]);

const ICONS = { done: [CheckCircle, 'var(--success, #10b981)'], now: [Circle, 'var(--accent, #3b82f6)'], ask: [CircleHelp, 'var(--text-secondary)'], later: [Circle, 'var(--text-secondary)'] };
const stateText = (state) => ({ done: t('Done'), now: t('Do this now'), ask: t('Please check in n8n'), later: t('Later') }[state]);

// The first steps with the user's own n8n, in order, each with whether it is done (utils/n8nSetup.js; owner, 19 Dec
// 2026: a beginner got lost between n8n's pages and two pages of Settings). Only the open step shows its help and button.
// tokenOnly: this n8n has no sign-in for apps (the panel then shows the access token way below)
export default function N8nSetupSteps({ setup, checking, signingIn, tokenOnly = false, other = null, onUse, onOpen, onSignIn, onLocal, onCheck }) {
  if (!setup || setup.error) return null;
  const steps = setupSteps(setup);
  if (setupReady(steps)) return <p style={{ fontSize: '0.88rem' }} role="status"><CheckCircle size={14} color={ICONS.done[1]} /> {t('n8n is set up. All steps are done.')}</p>;
  const action = (id) => {
    if (id === 'account') return <button type="button" className="btn-secondary" onClick={() => onOpen('account')}><ExternalLink size={14} /> {t('Create the account in n8n')}</button>;
    if (id === 'mcp') return <button type="button" className="btn-secondary" onClick={() => onOpen('mcp')}><ExternalLink size={14} /> {t('Open the MCP settings of n8n')}</button>;
    if (id === 'signin' && !tokenOnly && !other) return <button type="button" className="btn-primary" onClick={onSignIn} disabled={signingIn}><LogIn size={14} /> {t('Sign in with n8n')}</button>;
    if (id === 'local' && setup.allowedAs) {
      return (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button type="button" className="btn-primary" onClick={() => onUse(setup.allowedAs)} disabled={signingIn}><CheckCircle size={14} /> {t('Use {address}', { address: ltr(setup.allowedAs) })}</button>
          <button type="button" className="btn-secondary" onClick={() => onLocal(setup.origin)}><ShieldCheck size={14} /> {t('Open Privacy & network')}</button>
        </div>
      );
    }
    if (id === 'local') return <button type="button" className="btn-secondary" onClick={() => onLocal(setup.origin)}><ShieldCheck size={14} /> {t('Open Privacy & network')}</button>;
    return null;
  };
  return (
    <section aria-label={t('First steps with n8n')} style={{ margin: '0.4rem 0 0.9rem' }}>
      <strong style={{ fontSize: '0.92rem' }}>{t('First steps with n8n')}</strong>
      <ol style={{ listStyle: 'none', padding: 0, margin: '0.5rem 0', display: 'grid', gap: 8 }}>
        {steps.map(({ id, state }, i) => {
          const [Icon, color] = ICONS[state];
          const open = state === 'now' || state === 'ask';
          return (
            <li key={id} aria-current={state === 'now' ? 'step' : undefined} style={{ display: 'flex', gap: 8, fontSize: '0.88rem' }}>
              <Icon size={16} color={color} aria-hidden="true" style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <span style={{ fontWeight: state === 'now' ? 600 : 400 }}>{count(i + 1)}. {titleOf(id)}</span>
                {' '}<span style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>({stateText(state)})</span>
                {open && (
                  <div style={{ display: 'grid', gap: 6, justifyItems: 'start', marginTop: 4 }}>
                    <span style={{ color: 'var(--text-secondary)' }}>{helpOf(id, setup, tokenOnly, other)}</span>
                    {action(id)}
                  </div>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      <button type="button" className="btn-secondary" onClick={onCheck} disabled={checking}>
        <RefreshCw size={14} className={checking ? 'spin' : ''} /> {checking ? t('Checking…') : t('Check again')}
      </button>
    </section>
  );
}
