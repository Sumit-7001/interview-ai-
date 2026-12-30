import { useEffect, useRef, useState } from 'react';
import API from '../services/api';

const GSI_SRC = 'https://accounts.google.com/gsi/client';
let gsiLoadPromise = null;
let cachedConfig = null;

function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (gsiLoadPromise) return gsiLoadPromise;
  gsiLoadPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${GSI_SRC}"]`);
    if (existing) {
      existing.addEventListener('load', resolve, { once: true });
      existing.addEventListener('error', () => reject(new Error('Failed to load Google Sign-In script.')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.src = GSI_SRC;
    script.async = true;
    script.defer = true;
    script.onload = resolve;
    script.onerror = () => {
      gsiLoadPromise = null;
      reject(new Error('Failed to load Google Sign-In script.'));
    };
    document.head.appendChild(script);
  });
  return gsiLoadPromise;
}

async function resolveGoogleClientId() {
  const envClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim();
  if (envClientId) return envClientId;
  if (cachedConfig) return cachedConfig;
  try {
    const { data } = await API.get('/api/auth/config', { timeout: 8000 });
    const id = data?.google_enabled && typeof data.google_client_id === 'string'
      ? data.google_client_id.trim()
      : '';
    if (id) cachedConfig = id;
    return id;
  } catch {
    return '';
  }
}

function GoogleMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#FFC107" d="M43.611 20.083H42V20H24v8h11.303C33.654 32.657 29.223 36 24 36c-6.627 0-12-5.373-12-12s5.373-12 12-12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 12.955 4 4 12.955 4 24s8.955 20 20 20 20-8.955 20-20c0-1.341-.138-2.65-.389-3.917z"/>
      <path fill="#FF3D00" d="M6.306 14.691l6.571 4.819C14.655 15.108 18.961 12 24 12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 16.318 4 9.656 8.337 6.306 14.691z"/>
      <path fill="#4CAF50" d="M24 44c5.166 0 9.86-1.977 13.409-5.192l-6.19-5.238A11.91 11.91 0 0 1 24 36c-5.202 0-9.619-3.317-11.283-7.946l-6.522 5.025C9.505 39.556 16.227 44 24 44z"/>
      <path fill="#1976D2" d="M43.611 20.083H42V20H24v8h11.303a12.04 12.04 0 0 1-4.087 5.571l.003-.002 6.19 5.238C36.971 39.205 44 34 44 24c0-1.341-.138-2.65-.389-3.917z"/>
    </svg>
  );
}

export default function GoogleSignInButton({ signup = false, disabled = false, onCredential, onError }) {
  const containerRef = useRef(null);
  const btnRef = useRef(null);
  const callbackRef = useRef(onCredential);
  const errorRef = useRef(onError);
  const [status, setStatus] = useState('loading'); // loading | ready | unconfigured | unavailable

  useEffect(() => {
    callbackRef.current = onCredential;
    errorRef.current = onError;
  }, [onCredential, onError]);

  useEffect(() => {
    let active = true;
    async function init() {
      const clientId = await resolveGoogleClientId();
      if (!active) return;
      if (!clientId) {
        setStatus('unconfigured');
        return;
      }
      try {
        await loadGoogleScript();
        if (!active || !btnRef.current || !window.google?.accounts?.id) return;
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => {
            if (response?.credential) {
              callbackRef.current?.(response.credential);
            } else {
              errorRef.current?.('Google did not return a sign-in token. Please try again.');
            }
          },
          auto_select: false,
          cancel_on_tap_outside: true,
        });
        const width = Math.min(379, Math.max(220, Math.floor(containerRef.current?.offsetWidth || 340)));
        btnRef.current.innerHTML = '';
        window.google.accounts.id.renderButton(btnRef.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: signup ? 'signup_with' : 'continue_with',
          logo_alignment: 'center',
          width,
        });
        setStatus('ready');
      } catch {
        if (active) setStatus('unavailable');
      }
    }
    init();
    return () => { active = false; };
  }, [signup]);

  const handleFallbackClick = () => {
    if (status === 'unconfigured') {
      errorRef.current?.('Google sign-in is not configured yet. Add GOOGLE_CLIENT_ID in backend/.env and restart the backend.');
    } else if (status === 'unavailable') {
      errorRef.current?.('Could not load Google Sign-In. Check your internet connection or ad blocker.');
    }
  };

  return (
    <div className="account-google-wrap" ref={containerRef} data-disabled={disabled ? 'true' : undefined}>
      <div className="account-divider"><span>or</span></div>
      <div ref={btnRef} className={status === 'ready' ? 'account-google-gsi' : 'account-google-hidden'} />
      {status !== 'ready' && (
        <button
          type="button"
          className="account-google-btn"
          disabled={disabled || status === 'loading'}
          onClick={handleFallbackClick}
        >
          <GoogleMark />
          <span>{signup ? 'Sign up with Google' : 'Continue with Google'}</span>
        </button>
      )}
    </div>
  );
}
