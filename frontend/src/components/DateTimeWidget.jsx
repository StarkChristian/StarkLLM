import React, { useState, useEffect } from 'react';
import { Clock } from 'lucide-react';
import styles from './DateTimeWidget.module.css';
import { UI_LOCALE } from '../utils/locale';
import { t } from '../i18n';
import { handAngles } from '../utils/clockFace';

const RING = 2 * Math.PI * 54;

// The digits and the calendar are those of the interface (UI_LOCALE). The face beside them is a picture only.
export default function DateTimeWidget() {
  const [time, setTime] = useState(() => new Date());

  useEffect(() => {
    let timer = null;
    // at the turn of each second, and not while nobody sees it
    const tick = () => {
      setTime(new Date());
      timer = document.hidden ? null : setTimeout(tick, 1000 - (Date.now() % 1000));
    };
    const onVisible = () => { clearTimeout(timer); tick(); };
    tick();
    document.addEventListener('visibilitychange', onVisible);
    return () => { clearTimeout(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, []);

  const parts = new Intl.DateTimeFormat(UI_LOCALE, { hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' }).formatToParts(time);
  const part = (type) => (parts.find((p) => p.type === type) || { value: '' }).value;
  const angle = handAngles(time);

  return (
    <div className={styles.widget}>
      <div className={styles.header}>
        <Clock className={styles.icon} size={16} aria-hidden="true" />
        <span className={styles.title}>{t('System Time')}</span>
      </div>
      <div className={styles.body}>
        <svg className={styles.face} viewBox="0 0 120 120" aria-hidden="true">
          <circle className={styles.dial} cx="60" cy="60" r="54" />
          <circle className={styles.seconds} cx="60" cy="60" r="54" transform="rotate(-90 60 60)" strokeDasharray={RING} strokeDashoffset={RING * (1 - time.getSeconds() / 60)} />
          {Array.from({ length: 12 }, (_, i) => (
            <line key={i} className={i % 3 ? styles.tick : styles.tickMain} x1="60" y1={i % 3 ? 13 : 12} x2="60" y2={i % 3 ? 17 : 20} transform={`rotate(${i * 30} 60 60)`} />
          ))}
          <line className={styles.hour} x1="60" y1="60" x2="60" y2="34" transform={`rotate(${angle.hour} 60 60)`} />
          <line className={styles.minute} x1="60" y1="60" x2="60" y2="22" transform={`rotate(${angle.minute} 60 60)`} />
          <circle className={styles.hub} cx="60" cy="60" r="3.4" />
        </svg>
        <div className={styles.text}>
          <div className={styles.timeDisplay} dir="ltr">
            <span>{part('hour')}</span><span className={styles.colon}>:</span><span>{part('minute')}</span>
            <span className={styles.sec}>{part('second')}</span>
          </div>
          <div className={styles.weekday}>{time.toLocaleDateString(UI_LOCALE, { weekday: 'long' })}</div>
          <div className={styles.dateDisplay}>{time.toLocaleDateString(UI_LOCALE, { day: 'numeric', month: 'long', year: 'numeric' })}</div>
        </div>
      </div>
    </div>
  );
}
