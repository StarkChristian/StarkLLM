// "Ask Lucy" in the help centre (2.8.1): a "how do I ...?" question answered from the help of this app only, on this
// PC. The sections of the help that answer it are found at once (utils/help.js, lucyFind) and shown; when the account's
// model runs on this PC, Lucy also puts them into a short answer (utils/support.js, askLocalModel). Nothing is sent
// anywhere. When the help has nothing, she says so and offers the support form.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Send, LifeBuoy, Lightbulb, BookOpen } from 'lucide-react';
import styles from './HelpSupport.module.css';
import { t, language } from '../i18n';
import { lucyFind } from '../utils/help';
import { answerState, askLocalModel } from '../utils/support';
import { helpMarkdown } from './helpMarkdown';
import { LucyFigure, useLucyVisible } from './Lucy';

export default function HelpAsk({ articles, token, onOpen, onSupport }) {
  const [question, setQuestion] = useState('');
  const [asked, setAsked] = useState(null);         // { question, find }
  const [modelText, setModelText] = useState('');
  const [writing, setWriting] = useState(false);
  const visible = useLucyVisible();
  const md = useMemo(helpMarkdown, []);
  const abortRef = useRef(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const ask = (e) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || !articles) return;
    abortRef.current?.abort();
    const hit = lucyFind(articles, q);
    const find = hit.found ? hit : { found: false, passages: [] };
    setAsked({ question: q, find });
    setModelText('');
    if (!token) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setWriting(true);
    askLocalModel(token, { question: q, passages: find.passages, language: language(), signal: controller.signal, onText: setModelText })
      .catch(() => '')
      .finally(() => { if (abortRef.current === controller) setWriting(false); });
  };

  const state = asked ? answerState(asked.find, modelText) : null;
  const onLink = (e) => {
    const link = e.target.closest?.('a[data-help]');
    if (!link) return;
    e.preventDefault();
    onOpen(link.getAttribute('data-help'));
  };

  return (
    <section className={styles.ask} aria-labelledby="help-ask-title">
      <h3 id="help-ask-title" className={styles.askTitle}>{t('Ask Lucy')}</h3>
      <p className={styles.askNote}>{t('Lucy answers only from this help and what the app knows about itself, here on this computer. Your question is not sent anywhere.')}</p>
      <form className={styles.askForm} onSubmit={ask}>
        <input type="text" className={styles.askInput} value={question} maxLength={500}
          onChange={(e) => setQuestion(e.target.value)} placeholder={t('How do I…?')} aria-label={t('Your question for Lucy')} />
        <button type="submit" className="btn-primary" disabled={!question.trim() || !articles}>
          <Send size={15} aria-hidden="true" /> {t('Ask')}
        </button>
      </form>

      {state && (
        <div className={styles.answer} aria-live="polite">
          {visible && <div className={styles.answerFigure}><LucyFigure state={state.kind === 'none' ? 'idle' : 'talk'} size={64} /></div>}
          <div className={styles.answerBody}>
            {state.kind === 'none' ? (
              <>
                <p className={styles.answerLead}>{t('I found nothing about this in the help.')}</p>
                <p>{t('You can ask our support team, or tell us what the help should explain.')}</p>
                <div className={styles.answerButtons}>
                  <button type="button" className="btn-primary" onClick={() => onSupport('question', asked.question)}>
                    <LifeBuoy size={15} aria-hidden="true" /> {t('Ask support')}
                  </button>
                  <button type="button" className="btn-secondary" onClick={() => onSupport('suggestion', asked.question)}>
                    <Lightbulb size={15} aria-hidden="true" /> {t('Suggest an improvement')}
                  </button>
                </div>
              </>
            ) : (
              <>
                {state.kind === 'answer' ? (
                  <div className={styles.answerText} dangerouslySetInnerHTML={{ __html: md.render(state.text) }} />
                ) : (
                  <>
                    <p className={styles.answerLead}>{t('This is what the help says:')}</p>
                    <div className={styles.answerText} onClick={onLink}
                      dangerouslySetInnerHTML={{ __html: md.render(state.passages[0].markdown) }} />
                  </>
                )}
                {writing && state.kind !== 'answer' && <p className={styles.writing} role="status">{t('Lucy is writing a short answer…')}</p>}
                {state.passages.length > 0 && <p className={styles.sourcesLabel}>{t('From the help:')}</p>}
                <ul className={styles.sources}>
                  {state.passages.map((p) => (
                    <li key={p.topic}>
                      <button type="button" className={styles.sourceLink} onClick={() => onOpen(p.topic)}>
                        <BookOpen size={14} aria-hidden="true" /> {p.title}
                      </button>
                    </li>
                  ))}
                </ul>
                <p className={styles.notWhat}>
                  {t('Not what you were looking for?')}{' '}
                  <button type="button" className={styles.inlineLink} onClick={() => onSupport('question', asked.question)}>{t('Ask support')}</button>
                </p>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
