import React, { useEffect, useState } from 'react';
import BrandMark from './BrandMark';
import styles from './LoginSignup.module.css';
import { engineText, engineError } from '../utils/engineTexts';
import { t } from '../i18n';
import { accountError, LOCAL_FIRST } from '../utils/accountTexts';
import { continueOnThisPc, forgetRestored, restoredNotice } from '../utils/renewSession';

export default function LoginSignup({ onLoginSuccess: signedIn }) {
  const onLoginSuccess = (session) => { forgetRestored(); signedIn(session); };
  const [isLogin, setIsLogin] = useState(true);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  // an account "local" made by 2.7.0 or older: it gets a password before there is a second account
  const [localFirst, setLocalFirst] = useState(false);
  const [localPassword, setLocalPassword] = useState('');
  const [notice, setNotice] = useState(() => restoredNotice());
  const [newSession, setNewSession] = useState(null);
  const [exampleKey, setExampleKey] = useState(false);
  useEffect(() => {
    fetch('/api/v1/version').then((r) => (r.ok ? r.json() : null)).then((d) => setExampleKey(d?.own_key === false)).catch(() => {});
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setNotice('');
    setLoading(true);

    try {
      let response;
      if (isLogin) {
        const formData = new URLSearchParams();
        formData.append('username', username);
        formData.append('password', password);
        response = await fetch('/api/v1/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: formData.toString()
        });
      } else {
        // the desktop app asks the engine itself (backend/app/api/auth.py, may_register)
        const desktop = typeof window !== 'undefined' ? window.starkllmDesktop : null;
        if (desktop?.registerAccount) {
          const r = await desktop.registerAccount(username, password);
          response = new Response(JSON.stringify({ detail: r?.detail }), { status: r?.ok ? 200 : (r?.status || 502), headers: { 'content-type': 'application/json' } });
        } else {
          response = await fetch('/api/v1/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
          });
        }
      }

      const parseResponse = async (res) => {
        const contentType = res.headers.get('content-type') || '';
        if (contentType.includes('application/json')) {
          return await res.json();
        }
        const text = await res.text();
        if (res.status === 502 || res.status === 504) {
          throw new Error('Backend service unavailable (HTTP 502). Please ensure the backend container is running.');
        }
        throw new Error(`Server returned unexpected response (HTTP ${res.status}): ${text.slice(0, 120)}`);
      };

      if (!response.ok) {
        let errorMsg = t('Authentication failed');
        try {
          const errorData = await parseResponse(response);
          if (!isLogin && String(errorData.detail || '').startsWith(LOCAL_FIRST)) setLocalFirst(true);
          errorMsg = (errorData.code ? engineError(errorData) : engineText(accountError(errorData.detail))) || errorMsg;
        } catch (parseErr) {
          errorMsg = parseErr.message || errorMsg;
        }
        throw new Error(errorMsg);
      }

      const data = await parseResponse(response);

      if (isLogin) {
        onLoginSuccess(data.access_token);
      } else {
        const formData = new URLSearchParams();
        formData.append('username', username);
        formData.append('password', password);
        const loginResponse = await fetch('/api/v1/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: formData.toString()
        });
        if (loginResponse.ok) {
          const loginData = await parseResponse(loginResponse);
          onLoginSuccess(loginData.access_token);
        } else {
          setError(t('Account created successfully! Please log in above.'));
          setIsLogin(true);
        }
      }
    } catch (err) {
      setError(err.message || t('An unexpected error occurred'));
    } finally {
      setLoading(false);
    }
  };

  const localToken = newSession || (typeof window !== 'undefined' && window.starkllmDesktop?.localToken ? window.starkllmDesktop.localToken() : null);

  const continueHere = async () => {
    setError(null);
    setLoading(true);
    const session = await continueOnThisPc(localToken);
    setLoading(false);
    if (session) onLoginSuccess(session);
    else setError(t('StarkLLM could not sign you in. Please sign in with your name and password, or close StarkLLM completely and open it again.'));
  };

  const saveLocalPassword = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch('/api/v1/auth/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localToken}` },
        body: JSON.stringify({ new_password: localPassword, current_password: '' })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(engineError(data, t('Failed to change password.')));
      setNewSession(data.access_token);   // the session of before has ended
      try { window.starkllmDesktop?.phoneLink?.setUserSession?.(data.access_token); } catch { /* not the desktop app */ }
      setLocalFirst(false);
      setLocalPassword('');
      setNotice(t('The password is saved. Sign in to this account with the name “local” and this password. Now press Create Account again.'));
    } catch (err) {
      setError(err.message || t('An unexpected error occurred'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={styles.page}>
      {/* Background glow orbs */}
      <div className={styles.glowA} />
      <div className={styles.glowB} />

      <div className={styles.card}>
        {/* Logo + brand */}
        <div className={styles.brand}>
          <BrandMark label="StarkLLM" className={styles.logo} />
          <h1 className={styles.brandName}>StarkLLM</h1>
          <p className={styles.brandTagline}>{t('Your private AI assistant')}</p>
        </div>

        {/* Desktop app, single user on this PC: no account needed (see desktop/preload.js) */}
        {localToken && (
          <button type="button" className="btn-primary" style={{ width: '100%', justifyContent: 'center', marginBottom: 16 }} disabled={loading} onClick={continueHere}>
            {t('Continue on this PC')}
          </button>
        )}

        {exampleKey && (
          <div className={styles.errorBox} role="alert" style={{ marginBottom: 16 }}>
            {t('This StarkLLM runs with the published example key (SECRET_KEY). Set a key of your own before you keep personal documents in it.')}
          </div>
        )}

        {/* Tab switcher */}
        <div className={styles.tabs}>
          <button
            className={`${styles.tab} ${isLogin ? styles.tabActive : ''}`}
            onClick={() => { setIsLogin(true); setError(null); setLocalFirst(false); setNotice(''); }}
          >{t('Login')}</button>
          <button
            className={`${styles.tab} ${!isLogin ? styles.tabActive : ''}`}
            onClick={() => { setIsLogin(false); setError(null); setNotice(''); }}
          >{t('Sign Up')}</button>
        </div>

        {/* Form */}
        {localFirst && !isLogin && (
          <form onSubmit={saveLocalPassword} className={styles.form} style={{ marginBottom: 16 }}>
            {localToken ? (
              <>
                <div className={styles.field}>
                  <label className={styles.label} htmlFor="login-field-local">{t('Password for “local”')}</label>
                  <input id="login-field-local" type="password" className="input-field" value={localPassword} minLength={6} maxLength={72}
                    autoComplete="new-password" onChange={e => setLocalPassword(e.target.value)} required />
                </div>
                <button type="submit" className="btn-primary" disabled={loading} style={{ width: '100%', justifyContent: 'center' }}>{t('Save password')}</button>
              </>
            ) : <p>{t('Choose it in the StarkLLM window on this PC: Settings › Account.')}</p>}
          </form>
        )}
        <form onSubmit={handleSubmit} className={styles.form}>
          {error && (
            <div className={styles.errorBox} role="alert">
              {error}
            </div>
          )}
          {notice && <p role="status">{notice}</p>}
          <div className={styles.field}>
            <label className={styles.label} htmlFor="login-field-1">{t('Username')}</label>
            <input id="login-field-1"
              type="text"
              className="input-field"
              placeholder={t('Enter your username')}
              value={username}
              onChange={e => setUsername(e.target.value)}
              required
              autoFocus
            />
          </div>
          <div className={styles.field}>
            <label className={styles.label} htmlFor="login-field-2">{t('Password')}</label>
            <input id="login-field-2"
              type="password"
              className="input-field"
              placeholder={t('Enter your password')}
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
            />
          </div>
          <button
            type="submit"
            className="btn-primary"
            disabled={loading}
            style={{ width: '100%', justifyContent: 'center', marginTop: 4 }}
          >
            {loading ? t('Processing…') : isLogin ? t('Sign In') : t('Create Account')}
          </button>
        </form>

        <p className={styles.switchHint}>
          {isLogin ? t("Don't have an account?") + ' ' : t('Already have an account?') + ' '}
          <button
            className={styles.switchBtn}
            onClick={() => { setIsLogin(!isLogin); setError(null); setLocalFirst(false); setNotice(''); }}
          >
            {isLogin ? t('Sign Up') : t('Login')}
          </button>
        </p>
      </div>
    </div>
  );
}
