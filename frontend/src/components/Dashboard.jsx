import React, { useEffect, useState, useRef } from 'react';
import BrandMark from './BrandMark';
import { MessageSquare, ArrowRight, MessageCircle, FileText, History, Upload, CalendarClock, CalendarPlus, Image } from 'lucide-react';
import DocumentViewerModal from './DocumentViewerModal';
import { UPLOAD_ACCEPT } from '../utils/uploadTypes';
import { UI_LOCALE, gregorian, letterAmount } from '../utils/locale';
import styles from './Dashboard.module.css';
import DateTimeWidget from './DateTimeWidget';
import MarketPricesWidget from './MarketPricesWidget';
import SystemStatusWidget from './SystemStatusWidget';
import ModelIntro from './ModelIntro';
import EmptyState from './EmptyState';
import { DueReminders } from './Deadlines';
import DeadlineHints from './DeadlineHints';
import { LucyGuide, LucyHelper, LucyWelcome } from './Lucy';
import { t, language } from '../i18n';
import { savedFileName, shownChatTitle } from '../utils/givenNames';
import { isolate } from '../utils/bidi';
import { serverDate } from '../utils/time';
import IndexProblem from './IndexProblem';
import { indexUnreadable } from '../utils/indexState';
import { useTrashChanged } from '../utils/trash';

const IMAGE_TYPES = new Set(['png', 'jpg', 'jpeg', 'webp', 'tif', 'tiff']);
const KIND_STYLE = { deadline: 'kindDeadline', payment: 'kindPayment', appointment: 'kindAppointment', change: 'kindChange' };

export default function Dashboard({ token, username, onViewChange, chats = [], onSelectChat, onUpload }) {
  const getHeaders = () => ({ Authorization: `Bearer ${token}` });

  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    let animationFrameId;

    const resizeCanvas = () => {
      canvas.width = canvas.parentElement.clientWidth;
      canvas.height = canvas.parentElement.clientHeight;
    };
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    class Particle {
      constructor() {
        this.reset();
        this.y = Math.random() * canvas.height; // start anywhere vertically
      }
      reset() {
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.vx = (Math.random() - 0.5) * 0.5;
        this.vy = (Math.random() - 0.5) * 0.5;
        this.radius = Math.random() * 2.5 + 1.5;
      }
      update() {
        this.x += this.vx;
        this.y += this.vy;

        if (this.x < 0 || this.x > canvas.width) this.vx = -this.vx;
        if (this.y < 0 || this.y > canvas.height) this.vy = -this.vy;
      }
      draw() {
        // Use CSS accent color if available
        const accentColor = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#8c14fc';
        ctx.beginPath();
        ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
        ctx.fillStyle = accentColor;
        ctx.globalAlpha = 0.65;
        ctx.fill();
        ctx.globalAlpha = 1;
      }
    }

    const particleCount = 45;
    const particles = Array.from({ length: particleCount }, () => new Particle());

    const drawLines = () => {
      const accentColor = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim() || '#8c14fc';
      for (let i = 0; i < particles.length; i++) {
        for (let j = i + 1; j < particles.length; j++) {
          const dx = particles[i].x - particles[j].x;
          const dy = particles[i].y - particles[j].y;
          const dist = Math.hypot(dx, dy);

          if (dist < 120) {
            ctx.beginPath();
            ctx.moveTo(particles[i].x, particles[i].y);
            ctx.lineTo(particles[j].x, particles[j].y);
            // parse hex accent color
            const r = parseInt(accentColor.slice(1, 3), 16) || 79;
            const g = parseInt(accentColor.slice(3, 5), 16) || 70;
            const b = parseInt(accentColor.slice(5, 7), 16) || 229;
            ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${0.35 * (1 - dist / 120)})`;
            ctx.lineWidth = 1.1;
            ctx.stroke();
          }
        }
      }
    };

    const animate = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      particles.forEach(p => {
        p.update();
        p.draw();
      });
      drawLines();
      // "reduce motion" in Windows: the network is drawn once and stands still (WCAG 2.3.3)
      if (!still.matches) animationFrameId = requestAnimationFrame(animate);
    };
    const still = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    const onMotionChange = () => { cancelAnimationFrame(animationFrameId); animate(); };
    still.addEventListener?.('change', onMotionChange);
    animate();

    return () => {
      window.removeEventListener('resize', resizeCanvas);
      still.removeEventListener?.('change', onMotionChange);
      cancelAnimationFrame(animationFrameId);
    };
  }, []);



  const hour = new Date().getHours();
  // before 5 in the morning it is still the evening for the person at the PC ("Good morning" at 00:57 was odd)
  const greeting = hour < 5 ? t('Good evening') : hour < 12 ? t('Good morning') : hour < 17 ? t('Good afternoon') : t('Good evening');

  const fileRef = useRef(null);
  const [home, setHome] = useState(null);
  const [viewing, setViewing] = useState(null);
  const [hints, setHints] = useState([]);

  const loadHome = async () => {
    try {
      const res = await fetch('/api/v1/dashboard/home', { headers: getHeaders() });
      if (res.ok) setHome(await res.json());
    } catch { /* the cards show their empty state */ }
  };
  useEffect(() => {
    if (!token) return undefined;
    loadHome();
    const timer = setInterval(loadHome, 15000);  // new uploads and folder files show up without a reload
    return () => clearInterval(timer);
  }, [token]);
  useTrashChanged(loadHome); // a letter went into the trash or came back

  const fmtDate = (iso, opts) => new Date(iso + 'T12:00:00').toLocaleDateString(UI_LOCALE, opts);
  const daysFrom = (iso) => Math.round((new Date(iso + 'T12:00:00') - new Date(`${home.today}T12:00:00`)) / 86400000);
  const whenText = (iso) => {
    const d = daysFrom(iso);
    if (d < 0) return t('passed');
    if (d === 0) return t('today');
    if (d === 1) return t('tomorrow');
    return t('in {days} days', { days: d });
  };
  // All upcoming dates as a calendar file (Outlook, Google, Apple, phone); made on this PC
  const downloadCalendar = async () => {
    const res = await fetch(`/api/v1/dashboard/dates.ics?lang=${language()}`, { headers: getHeaders() });
    if (!res.ok) return;
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement('a');
    a.href = url;
    a.download = savedFileName(t('Dates'), 'ics');
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const openDoc = (item) => {
    if (item.scope === 'ws' && item.workspace_id) {
      setViewing({ workspaceId: item.workspace_id, documentId: item.document_id ?? item.id, page: item.page || 1, highlight: item.text });
    } else {
      onViewChange('knowledge-base');
    }
  };

  const dates = home?.dates || [];
  const recent = home?.recent || [];
  const recentChats = chats.slice(0, 5);

  return (
    <div className={styles.page}>
      <canvas ref={canvasRef} className={styles.neuralNetCanvas} aria-hidden="true" />

      {/* the first start: why this AI model was chosen for this PC (shown once) */}
      <ModelIntro token={token} />

      {/* ── Hero: what this is for, and the two things people come here to do ── */}
      <div className={styles.hero}>
        <div className={styles.heroContent}>
          <p className={styles.heroGreeting}>{greeting}{username && username !== 'local' ? `, ${isolate(username)}` : ''}</p>
          <h1 className={styles.heroTitle}>{t('Your documents')}</h1>
          <p className={styles.heroSubtitle}>{t('Your private assistant for letters and documents, on this computer.')}</p>
          <div className={styles.heroActions}>
            <button className="btn-primary" data-tour="add-documents" onClick={() => fileRef.current && fileRef.current.click()} disabled={!onUpload}>
              <Upload size={16} /> {t('Add a letter or document')}
            </button>
            <button className="btn-secondary" onClick={() => onViewChange('chat')}>
              <MessageSquare size={16} /> {t('Ask a question')}
            </button>
            <input
              ref={fileRef}
              type="file"
              multiple
              accept={UPLOAD_ACCEPT}
              hidden
              onChange={async (e) => {
                const files = [...(e.target.files || [])];
                e.target.value = '';
                for (const f of files) {
                  try { await onUpload(f); } catch { /* the chat shows the error */ }
                }
                onViewChange('chat');
              }}
            />
          </div>
        </div>
        <BrandMark className={styles.heroLogo} />
      </div>

      {/* ── Hints before deadlines: at most three, each an offer (nothing is shown when there are none) ── */}
      <DeadlineHints token={token} onOpen={openDoc} onShown={setHints} />
      {/* ── Reminders that have begun, and overdue deadlines (nothing is shown when there are none) ── */}
      <DueReminders
        token={token}
        hints={hints}
        onOpen={openDoc}
        onShowAll={() => {
          try { sessionStorage.setItem('starkllm_inbox_tab', 'deadlines'); } catch { /* private mode */ }
          onViewChange('inbox');
        }}
      />
      {/* Lucy explains the first steps once (not over the buttons: she is part of the page) */}
      <LucyGuide />
      {/* after the guided tour of the first start: her one welcome instead of the guide (2.8.1) */}
      <LucyWelcome />

      <div className={styles.twoCol}>
        {/* ── Dates found in the documents ── */}
        <section className={styles.card} aria-labelledby="home-dates">
          <div className={styles.cardHeader} id="home-dates">
            <CalendarClock size={16} />
            <span className={styles.cardTitle}>{t('Upcoming dates')}</span>
            {dates.length > 0 && (
              <button className={styles.cardAction} onClick={downloadCalendar} title={t('Save the dates as a calendar file for Outlook, Google or your phone')}>
                <CalendarPlus size={14} /> {t('Add to calendar')}
              </button>
            )}
          </div>
          <IndexProblem index={home?.index} />
          {!home ? (
            <p className={styles.homeNote}>{t('Looking through your documents…')}</p>
          ) : dates.length === 0 ? (
            !indexUnreadable(home.index) && <p className={styles.homeNote}>{t('No deadlines or payment dates found in your documents. When a letter names one, it shows up here.')}</p>
          ) : (
            <ul className={styles.homeList}>
              {dates.map((d, i) => (
                <li key={i}>
                  <button className={`${styles.dateRow} ${d.passed ? styles.datePassed : ''}`} onClick={() => openDoc(d)}>
                    <span className={styles.dateBox} title={d.ambiguous ? undefined : gregorian(d.date)}>
                      <span className={styles.dateDay}>{d.ambiguous ? '?' : fmtDate(d.date, { day: 'numeric' })}</span>
                      <span className={styles.dateMonth}>{d.ambiguous ? d.literal : fmtDate(d.date, { month: 'short', year: 'numeric' })}</span>
                    </span>
                    <span className={styles.dateBody}>
                      <span className={styles.dateMeta}>
                        <span className={KIND_STYLE[d.kind] ? styles[KIND_STYLE[d.kind]] : styles.kindPayment}>
                          {d.notice || d.cancel ? t('Last day to give notice') : d.incoming ? t('You receive') : d.kind === 'deadline' ? t('Deadline') : d.kind === 'appointment' ? t('Appointment') : d.kind === 'change' ? t('Change') : d.kind === 'objection' ? t('Objection deadline') : t('Payment')}
                        </span>
                        <span>{d.ambiguous ? t('Unclear date: {literal}', { literal: d.literal }) : whenText(d.date)}{d.time ? ` · ${t('at {time}', { time: d.time })}` : ''}</span>
                        {d.amount && <strong><bdi>{letterAmount(d.amount)}</bdi></strong>}
                      </span>
                      <span className={styles.dateText} dir="auto">{d.text}</span>
                      <span className={styles.dateSource}><bdi>{d.filename}</bdi> · {t('Page {page}', { page: d.page })}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {dates.length > 0 && <p className={styles.homeHint}>{t('Found word for word in your documents. Check the letter before you act on it.')}</p>}
        </section>

        {/* ── Newest documents ── */}
        <section className={styles.card} aria-labelledby="home-recent">
          <div className={styles.cardHeader} id="home-recent">
            <FileText size={16} />
            {t('Newest documents')}
          </div>
          {!home ? (
            <p className={styles.homeNote}>{t('Looking through your documents…')}</p>
          ) : recent.length === 0 ? (
            <>
              <EmptyState
                icon={FileText}
                title={t('No documents yet')}
                hint={t('Add a letter, a scan or a photo, or put files into your knowledge base folder.')}
              />
              <LucyHelper text={t('No documents yet. Add a letter or a photo, and I will read it here on your computer.')} />
            </>
          ) : (
            <ul className={styles.homeList}>
              {recent.map((doc) => (
                <li key={`${doc.scope}-${doc.id}`}>
                  <button className={styles.docRow} onClick={() => openDoc({ ...doc, document_id: doc.id })}>
                    <span className={styles.docIcon}>{IMAGE_TYPES.has((doc.file_type || '').toLowerCase()) ? <Image size={16} /> : <FileText size={16} />}</span>
                    <span className={styles.docName} dir="auto">{doc.filename}</span>
                    {doc.replaced && <span className={styles.docReplaced}>{t('Replaced by a newer letter')}</span>}
                    {doc.suspicious && <span className={styles.docSuspicious}>{t('Possible scam')}</span>}
                    {doc.ai_note && !doc.suspicious && <span className={styles.docCaution}>{t('Check before paying')}</span>}
                    {doc.read_by_model && <span className={styles.docCaution}>{t('Read by the AI model, please check')}</span>}
                    {doc.hard_scan && doc.is_letter && !doc.read_by_model && <span className={styles.docCaution}>{t('Hard-to-read scan, please check')}</span>}
                    <span className={styles.docWhere}>
                      {doc.scope === 'kb' ? t('Knowledge base') : <bdi>{doc.workspace}</bdi>}
                      {doc.added ? ` · ${serverDate(doc.added).toLocaleDateString(UI_LOCALE)}` : ''}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* ── This PC ── */}
      <div className={styles.widgetsRow}>
        <DateTimeWidget />
        <SystemStatusWidget token={token} />
        <MarketPricesWidget token={token} />
      </div>

      {/* ── Recent chats ── */}
      <section className={styles.card}>
        <div className={styles.cardHeader}>
          <History size={16} />
          {t('Recent Chats')}
          <button className={styles.cardAction} onClick={() => onViewChange('chat')}>
            {t('View All')}
          </button>
        </div>
        {recentChats.length === 0 ? (
          <p className={styles.homeNote}>{t('No chats yet.')}</p>
        ) : (
          <div className={styles.wsList}>
            {recentChats.map(chat => (
              <button
                key={chat.id}
                className={styles.wsRow}
                onClick={() => {
                  if (onSelectChat) onSelectChat(chat);
                  onViewChange('chat');
                }}
              >
                <div className={styles.wsRowIcon} style={{ background: 'var(--bg-active)', color: 'var(--accent-bright)' }}>
                  <MessageCircle size={14} />
                </div>
                <span className={styles.wsRowName}>{shownChatTitle(chat.title, t)}</span>
                <ArrowRight size={13} className={styles.wsRowArrow} />
              </button>
            ))}
          </div>
        )}
      </section>

      {viewing && (
        <DocumentViewerModal
          isOpen
          onClose={() => setViewing(null)}
          workspaceId={viewing.workspaceId}
          documentId={viewing.documentId}
          initialPage={viewing.page}
          highlight={viewing.highlight}
          token={token}
        />
      )}
    </div>
  );
}
