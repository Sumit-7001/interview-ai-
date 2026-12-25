import { useEffect, useState } from 'react';
import { AuthContext } from './AuthContext';
import { claimBookmarks } from '../data/bookmarks';
import API from '../services/api';

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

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
    let mounted = true;
    const initAuth = async () => {
      const token = localStorage.getItem('token');
      if (!token) {
        if (mounted) setLoading(false);
        return;
      }
      try {
        const res = await API.get('/api/auth/me', { timeout: 6000 });
        if (mounted && token === localStorage.getItem('token')) setUser(res.data);
      } catch (err) {
        if (mounted && err.response?.status !== 401) setOffline(true);
      } finally {
        if (mounted) setLoading(false);
      }
    };
    initAuth();
    return () => {
      mounted = false;
      window.removeEventListener('session-expired', expire);
      window.removeEventListener('storage', sync);
    };
  }, []);

  const login = async (email, password) => {
    setError(null);
    try {
      const res = await API.post('/api/auth/login', { email, password });
      const { access_token } = res.data;
      localStorage.setItem('token', access_token);
      
      const userRes = await API.get('/api/auth/me');
      claimBookmarks(userRes.data.id);
      setExpired(false);
      setUser(userRes.data);
      return userRes.data;
    } catch (err) {
      const msg = err.response?.data?.detail || "Login failed. Please check your credentials.";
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
    logout,
    isAuthenticated: !!user,
  };

  if (offline) return (
    <main className="min-h-screen flex items-center justify-center bg-cream">
      <section role="alert" className="glass-card p-8 text-center">
        <h1 className="text-xl font-bold">Unable to check your session</h1>
        <p className="my-4">Check your connection and try again.</p>
        <button className="action action-blue" onClick={() => window.location.reload()}>Retry</button>
        <button className="ml-5 underline" onClick={logout}>Sign out</button>
      </section>
    </main>
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
