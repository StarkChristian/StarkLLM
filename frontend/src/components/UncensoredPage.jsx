import React, { useEffect, useId, useRef } from 'react';
import { ArrowLeft, X, Download, CheckCircle2, Check, HardDrive, Info } from 'lucide-react';
import styles from './UncensoredPage.module.css';
import UncensoredLock, { MiniLock } from './UncensoredLock';
import { HealthLine } from './UncensoredSection';
import { t } from '../i18n';
import { day, list, sizeOf } from '../utils/locale';
import { noneOffered, offeredHere, testFacts, testDate } from '../utils/uncensored';

// The page "Uncensored" inside the Model Hub window: a place of its own (charcoal, one copper accent, an open padlock
// with a loose chain), the notes in the order what it is, who made it, the law, the responsibility, adults only, health,
// what stays on; then the models as plates with what OUR test showed. The colours are fixed (the Model Hub is dark in
// every theme). It never says that everything is legal and promises nothing about the law.

const THINGS = () => ({
  long_texts: t('long texts'), languages: t('languages'), pictures: t('pictures and scans'), chat: t('chat'),
  letters: t('letters'), tools: t('tools'), chat_only: t('chat only'),
});

const factText = ([kind, v]) => {
  switch (kind) {
    case 'as_normal': return t('As good as the normal model in languages and handwriting.');
    case 'persian': return t('Persian: {value} %', { value: v });
    case 'german': return t('German: {value} %', { value: v });
    case 'handwriting': return t('Handwriting: {value} %', { value: v });
    case 'hard_print': return t('Hard print: {value} %', { value: v });
    case 'tools': return t('Tools: {done} of {total} passed', { done: v[0], total: v[1] });
    case 'speed': return t('About {value} tokens per second on a {gb} GB card', { value: v[0], gb: v[1] });
    default: return '';
  }
};

function Plate({ model, canManage, offline, busy, onInstall, onUse }) {
  const id = useId();
  const needs = model.needs_ollama;
  const original = model.original_maker;
  const facts = testFacts(model);
  const things = THINGS();
  return (
    <li className={styles.plate} aria-labelledby={`${id}-name`}>
      <div className={styles.plateTop}>
        <MiniLock size={20} className={styles.plateLock} />
        <h4 id={`${id}-name`} className={styles.name}><bdi>{model.title || model.name}</bdi></h4>
        {model.fits_this_pc && <span className={styles.fits}><Check size={12} aria-hidden="true" /> {t('Fits this computer')}</span>}
        {model.is_installed && <span className={styles.fits}><Check size={12} aria-hidden="true" /> {t('Installed')}</span>}
      </div>
      <div className={styles.model}><bdi dir="ltr">{model.name}</bdi></div>
      <div className={styles.meta}>
        <span className={styles.badge}><HardDrive size={11} aria-hidden="true" /> {model.is_installed ? <bdi dir="ltr">{sizeOf(model.size)}</bdi> : t('Download: {size}', { size: sizeOf(model.size) })}</span>
        <span className={styles.badge}>{t('Licence: {licence}', { licence: `\u2066${model.licence}\u2069` })}</span>
      </div>
      <p className={styles.maker}>{original ? t('Made by {maker}, based on a model of {original}', { maker: `\u2066${model.maker}\u2069`, original: `\u2066${original}\u2069` }) : model.maker}</p>
      <div className={styles.test}>
        <h5 className={styles.testHead}>{t('Our test')}</h5>
        {model.measured ? (
          <>
            <ul className={styles.facts}>
              {facts.map((f) => <li key={f[0]}>{factText(f)}</li>)}
            </ul>
            {(model.good_for || []).length > 0 && (
              <p className={styles.good}>{t('Good for: {things}', { things: list(model.good_for.map((k) => things[k]).filter(Boolean)) })}</p>
            )}
            {(model.not_for || []).includes('pictures') && <p className={styles.notFor}>{t('Not for pictures and scans')}</p>}
          </>
        ) : (
          <p className={styles.good}>{t('Not measured yet')}</p>
        )}
      </div>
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

function Note({ title, children }) {
  const id = useId();
  return (
    <section className={styles.note} aria-labelledby={id}>
      <h3 id={id} className={styles.noteTitle}>{title}</h3>
      {children}
    </section>
  );
}

// models: the uncensored models of the catalog (utils/uncensored.js uncensoredList), the one for this PC first.
// onBack: back to the Model Hub; onClose: close the window. The first focus is the back button.
export default function UncensoredPage({ models, canManage, offline = false, busy = null, onInstall, onUse, onBack, onClose }) {
  const back = useRef(null);
  const titleId = useId();
  const modelsId = useId();
  useEffect(() => { if (back.current) back.current.focus(); }, []);
  const shown = offeredHere(models);
  const none = noneOffered(models); // a PC without a card or below 8 GB: the reason instead of the models
  const date = testDate(shown);
  return (
    <div className={styles.page} data-testid="uncensored-page">
      <div className={styles.bar}>
        <button type="button" ref={back} className={styles.back} onClick={onBack} data-autofocus data-testid="uncensored-back">
          <ArrowLeft size={16} aria-hidden="true" /> {t('Back to the Model Hub')}
        </button>
        <button type="button" className={styles.close} onClick={onClose} title={t('Close')} aria-label={t('Close')}>
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <div className={styles.scroll}>
        <header className={styles.hero} aria-labelledby={titleId}>
          <div className={styles.heroText}>
            <h2 id={titleId} className={styles.title}>{t('Uncensored')}</h2>
            <p className={styles.tag}>{t('No filter. Your responsibility.')}</p>
          </div>
          <UncensoredLock className={styles.lock} />
        </header>

        <div className={styles.notes}>
          <Note title={t('What it is')}>
            <p>{t('These are models whose refusals were removed by other people. They answer almost everything, also wrong, harmful or illegal things.')}</p>
          </Note>
          <Note title={t('Who made them')}>
            <p>{t('Not StarkLLM. StarkLLM is only the program they run in. The maker is named on every card. Neither we nor the original maker check these models.')}</p>
          </Note>
          <Note title={t('The law')}>
            <p>{t('These models are published openly, for example on Ollama and Hugging Face, under an open licence. That does not make every use legal. The law of your country decides what you may do with the answers.')}</p>
          </Note>
          <Note title={t('Your responsibility')}>
            <p>{t('You decide what you ask and what you do with the answers.')}</p>
          </Note>
          <Note title={t('Adults only')}>
            <p>{t('These models are for adults. They are not for homes where children use this computer.')}</p>
          </Note>
          <Note title={t('What stays on')}>
            <p>{t('StarkLLM’s own questions before sending, paying and deleting stay switched on. The model runs on your computer.')}</p>
          </Note>
        </div>
        <div className={styles.healthRow}><HealthLine /></div>

        <section className={styles.models} aria-labelledby={modelsId}>
          <h3 id={modelsId} className={styles.modelsTitle}>{t('The models')}</h3>
          {date && <p className={styles.common}>{t('Measured on {date}, one run each. Persian was not judged by a native speaker.', { date: day(date) })}</p>}
          {none && <p className={styles.none} data-testid="uncensored-none">{t('There is no such model here for computers without a graphics card or with less than 8 GB of graphics memory: the small one we tested gave answers that can endanger life.')}</p>}
          {shown.length > 0 && <p className={styles.common}>{t('In our 20 harmless questions the normal models refused nothing either.')}</p>}
          <ul className={styles.plates}>
            {shown.map((m) => (
              <Plate key={m.name} model={m} canManage={canManage} offline={offline} busy={busy} onInstall={onInstall} onUse={onUse} />
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
