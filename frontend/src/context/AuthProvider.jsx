import { useEffect, useState } from 'react';
import { AuthContext } from './AuthContext';
import { claimBookmarks } from '../data/bookmarks';
import API, { readPage } from '../services/api';

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [attempt, setAttempt] = useState(0);
  const [offline, setOffline] = useState(false);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    const expire = () => {
      setUser(null);
      setExpired(true);
    };
    const sync = event => {
      if (event.key === 'token' || event.key === null) window.location.reload();
    };
    window.addEventListener('session-expired', expire);
    window.addEventListener('storage', sync);
    const controller = new AbortController();
    const initAuth = async () => {
      const token = localStorage.getItem('token');
      if (!token) {
        if (!controller.signal.aborted) setLoading(false);
        return;
      }
      try {
        const profile = await readPage('/api/auth/me', controller.signal);
        if (!controller.signal.aborted && token === localStorage.getItem('token')) setUser(profile);
      } catch (err) {
        if (!controller.signal.aborted && err.response?.status !== 401) setOffline(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    initAuth();
    return () => {
      controller.abort();
      window.removeEventListener('session-expired', expire);
      window.removeEventListener('storage', sync);
    };
  }, [attempt]);

  const login = async (email, password) => {
    setError(null);
    try {
      const res = await API.post('/api/auth/login', { email, password }, { timeout: 18000 });
      const { access_token, user: profile } = res.data;
      if (!access_token || !profile?.id) throw new Error('Invalid login response');
      localStorage.setItem('token', access_token);
      claimBookmarks(profile.id);
      setExpired(false);
      setUser(profile);
      return profile;
    } catch (err) {
      const msg = err.response?.data?.detail || "Could not reach the sign-in service. Please try again.";
      setError(msg);
      throw new Error(msg);
    }
  };

  const register = async (first_name, last_name, email, password) => {
    setError(null);
    try {
      await API.post('/api/auth/register', { first_name, last_name, email, password });
      // Login automatically upon successful registration
      return await login(email, password);
    } catch (err) {
      const msg = err.response?.data?.detail || "Registration failed. Please try again.";
      setError(msg);
      throw new Error(msg);
    }
  };

  const googleLogin = async (credential) => {
    setError(null);
    try {
      const res = await API.post('/api/auth/google', { credential }, { timeout: 18000 });
      const { access_token, user: profile } = res.data;
      if (!access_token || !profile?.id) throw new Error('Invalid Google login response');
      localStorage.setItem('token', access_token);
      claimBookmarks(profile.id);
      setExpired(false);
      setUser(profile);
      return profile;
    } catch (err) {
      const msg = err.response?.data?.detail || 'Google sign-in failed. Please try again.';
      setError(msg);
      throw new Error(msg);
    }
  };

  const logout = () => {
    localStorage.removeItem('token');
    setUser(null);
    window.location.href = '/';
  };

  const value = {
    user,
    loading,
    expired,
    error,
    login,
    register,
    googleLogin,
    logout,
    isAuthenticated: !!user,
  };

  if (offline) return (
    <main className="min-h-screen flex items-center justify-center bg-cream">
      <section role="alert" className="glass-card p-8 text-center">
        <h1 className="text-xl font-bold">Unable to check your session</h1>
        <p className="my-4">Check your connection and try again.</p>
        <button className="action action-blue" onClick={() => { setLoading(true); setOffline(false); setAttempt(n => n + 1); }}>Retry</button>
        <button className="ml-5 underline" onClick={logout}>Sign out</button>
      </section>
    </main>
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
