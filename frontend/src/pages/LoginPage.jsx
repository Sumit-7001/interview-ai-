import API from '../services/api';
import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import AccountForm, { Field } from '../components/AccountForm';
import GoogleSignInButton from '../components/GoogleSignInButton';
import { useAuth } from '../context/AuthContext';
import { useAlert } from '../context/AlertContext';

const LoginPage = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const [mode, setMode] = useState('login');
  const [code, setCode] = useState('');
  const recovering = mode === 'request';
  const resetting = mode === 'reset';
  const switchMode = next => {
    setFormError('');
    setPassword('');
    setCode('');
    setMode(next);
  };
  const { login, googleLogin } = useAuth();
  const { toast } = useAlert();
  const [searchParams] = useSearchParams();

  const isExpired = searchParams.get('expired') === 'true';

  const handleGoogleCredential = async (credential) => {
    setFormError('');
    setIsSubmitting(true);
    try {
      await googleLogin(credential);
      toast.success('Signed in with Google successfully. Welcome back!', 'Welcome Back');
    } catch (err) {
      const msg = err.message || 'Google sign-in failed. Please try again.';
      setFormError(msg);
      toast.error(msg, 'Google Sign-In Failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    setIsSubmitting(true);

    try {
      if (recovering) {
        await API.post('/api/auth/forgot-password', { email });
        switchMode('reset');
        return;
      }
      if (resetting) {
        await API.post('/api/auth/reset-password', { email, reset_code: code, new_password: password });
        switchMode('login');
        toast.success('Use your new password to log in.', 'Password updated');
        return;
      }
      await login(email, password);
      toast.success('Signed in successfully. Welcome to your workspace!', 'Welcome Back');
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Login failed. Please verify email and password.';
      setFormError(msg);
      toast.error(msg, 'Authentication Failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AccountForm onSubmit={handleSubmit} pending={isSubmitting}
      heading={recovering ? 'Forgot password?' : resetting ? 'Reset password' : ''}
      description={recovering ? 'Enter your account email to request a reset code.' : resetting ? 'If this account exists, check your email for a code. It expires in 15 minutes.' : ''}
      submitText={recovering ? 'Send code' : resetting ? 'Update password' : ''}
      error={formError || (mode === 'login' && isExpired && 'Your session has expired. Please log in again.')}
      footer={mode === 'login' ? (
        <GoogleSignInButton
          disabled={isSubmitting}
          onCredential={handleGoogleCredential}
          onError={(msg) => setFormError(msg)}
        />
      ) : null}>
      <Field label="Email address" type="email" autoComplete="email" placeholder="name@example.com" value={email} onChange={setEmail} />
      {resetting && <Field label="Reset code" autoComplete="one-time-code" value={code} onChange={setCode} />}
      {!recovering && <Field key={mode} label={resetting ? 'New password' : 'Password'} type="password"
        autoComplete={resetting ? 'new-password' : 'current-password'} value={password} onChange={setPassword} />}
      <div className="flex justify-between text-sm font-semibold text-primary">
        <button type="button" disabled={isSubmitting} onClick={() => switchMode(mode === 'login' ? 'request' : 'login')}>
          {mode === 'login' ? 'Forgot password?' : 'Back to login'}
        </button>
        {recovering && <button type="button" disabled={isSubmitting} onClick={() => switchMode('reset')}>I have a code</button>}
      </div>
    </AccountForm>
  );
};

export default LoginPage;
