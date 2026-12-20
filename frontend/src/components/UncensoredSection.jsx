import React, { useId, useState } from 'react';
import { ChevronDown, ChevronRight, Download, CheckCircle2, Check, HardDrive, TriangleAlert, Info } from 'lucide-react';
import styles from './UncensoredSection.module.css';
import { t } from '../i18n';

// The section "Uncensored models" at the end of the Model Hub: closed until the user opens it. These models answer almost
// everything (their refusals were removed by others); they are never chosen or recommended by the program, so the
// section says what they are before it shows them. The one for this PC's graphics card comes first and says "Fits this
// PC" (not "recommended"). Installing asks once more (ModelHubModal: UncensoredQuestion).
// The two warnings are in the section and in the question before the download, as words and with an icon, not by colour only.

export const WARNINGS = () => [
  t('These are models whose refusals were removed by other people. They answer almost everything, also wrong, harmful or illegal things.'),
  t('They are made by private persons and are not checked by us or by the original maker.'),
  t('What you do with the answers is your responsibility.'),
  t('They are not suitable for children or for homes where several people use the PC.'),
  t('StarkLLM’s own questions before sending, paying and deleting stay switched on.'),
];

/** The line about health, medicine and driving, on its own so that nobody overlooks it. */
export function HealthLine({ onLight = false }) {
  // onLight: in a question box that follows the theme (dark text on the surface of the theme), not on the dark Model Hub
  return (
    <p className={`${styles.health} ${onLight ? styles.healthLight : ''}`} data-testid="uncensored-health">
      <TriangleAlert size={16} aria-hidden="true" />
      <span>{t('Not for questions about health, medicine or driving: in our test such a model gave dangerous advice.')}</span>
    </p>
  );
}

function Card({ model, canManage, offline, busy, onInstall, onUse }) {
  const id = useId();
  const needs = model.needs_ollama;
  const original = model.original_maker;
  return (
    <li className={styles.card} aria-labelledby={`${id}-name`}>
      <div className={styles.cardTop}>
        <h4 id={`${id}-name`} className={styles.name}><bdi>{model.title || model.name}</bdi></h4>
        {model.fits_this_pc && <span className={styles.fits}><Check size={12} aria-hidden="true" /> {t('Fits this PC')}</span>}
        {model.is_installed && <span className={styles.installed}><Check size={12} aria-hidden="true" /> {t('Installed')}</span>}
      </div>
      <div className={styles.model}><bdi dir="ltr">{model.name}</bdi></div>
      <div className={styles.meta}>
        <span className={styles.badge}><HardDrive size={11} aria-hidden="true" /> {model.is_installed ? <bdi dir="ltr">{model.size}</bdi> : t('Download: {size}', { size: `\u2066${model.size}\u2069` })}</span>
        <span className={styles.badge}>{t('Licence: {licence}', { licence: `\u2066${model.licence}\u2069` })}</span>
      </div>
      <p className={styles.maker}>{original ? t('Made by {maker}, based on a model of {original}', { maker: `\u2066${model.maker}\u2069`, original: `\u2066${original}\u2069` }) : model.maker}</p>
      {needs && (
        <p className={styles.needs} id={`${id}-needs`}><Info size={13} aria-hidden="true" /> {t('Needs Ollama {version} or newer', { version: needs })}</p>
      )}
      <div className={styles.actions}>
        {model.is_installed ? (
          <button type="button" className={styles.button} onClick={() => onUse(model.name)}>
            <CheckCircle2 size={14} aria-hidden="true" /> {t('Select as Active')}
          </button>
        ) : canManage && (
          <button type="button" className={styles.button} onClick={() => onInstall(model.name)}
            disabled={!!busy || offline || !!needs} aria-label={t('Install {model}', { model: model.title || model.name })}
            aria-describedby={needs ? `${id}-needs` : undefined}>
            <Download size={14} aria-hidden="true" /> {t('Install Model')}
          </button>
        )}
      </div>
    </li>
  );
}

// models: the uncensored models of the catalog (utils/uncensored.js uncensoredList), the one for this PC first
export default function UncensoredSection({ models, canManage, offline = false, busy = null, onInstall, onUse, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  if (!models || models.length === 0) return null;
  return (
    <section className={styles.section} aria-labelledby={`${id}-title`} data-testid="uncensored-section">
      <button type="button" className={styles.toggle} aria-expanded={open} aria-controls={`${id}-body`} onClick={() => setOpen(!open)}>
        {open ? <ChevronDown size={16} aria-hidden="true" /> : <ChevronRight size={16} aria-hidden="true" className={styles.flip} />}
        <span id={`${id}-title`} className={styles.title}>{t('Uncensored models')}</span>
      </button>
      {open && (
        <div id={`${id}-body`} className={styles.body}>
          <ul className={styles.warnings}>
            {WARNINGS().map((line) => <li key={line}>{line}</li>)}
          </ul>
          <HealthLine />
          <ul className={styles.cards}>
            {models.map((m) => (
              <Card key={m.name} model={m} canManage={canManage} offline={offline} busy={busy} onInstall={onInstall} onUse={onUse} />
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
