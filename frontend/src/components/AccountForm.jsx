import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { AlertCircle, ArrowRight, Eye, EyeOff } from 'lucide-react';
import Brand from './Brand';
import './AccountForm.css';

export function Field({ label, type = 'text', autoComplete, value, onChange, placeholder }) {
  const [visible, setVisible] = useState(false);
  const password = type === 'password';
  const id = label.toLowerCase().replaceAll(' ', '-');
  return (
    <div className="account-field">
      <label htmlFor={id}>{label}</label>
      <div>
        <input id={id} type={visible ? 'text' : type} value={value} required
          placeholder={placeholder} autoComplete={autoComplete} onChange={e => onChange(e.target.value)} />
        {password && (
          <button type="button" onClick={() => setVisible(!visible)}
            aria-label={(visible ? 'Hide ' : 'Show ') + label.toLowerCase()}>
            {visible ? <EyeOff size={18}/> : <Eye size={18}/>}
          </button>
        )}
      </div>
    </div>
  );
}

export default function AccountForm({ signup = false, heading, description, submitText, onSubmit, pending, error, footer, children }) {
  const { state } = useLocation();
  return (
    <main className="account-sky">
      <section className="account-card">
        <Brand />
        <h1>{heading || (signup ? 'Create your account' : 'Welcome back')}</h1>
        <p>{description || (signup ? 'Start practicing for your next interview.' : 'Log in to continue your interview practice.')}</p>
        {error && <div role="alert"><AlertCircle size={17} /> {error}</div>}
        <form onSubmit={onSubmit}>
          {children}
          <button type="submit" disabled={pending} className="action action-blue">
            {pending ? 'Please wait…' : submitText || (signup ? 'Create account' : 'Log in')}
            {!pending && <ArrowRight size={17}/>}
          </button>
        </form>
        {footer}
        <p>
          {signup ? 'Already have an account? ' : 'New to InterviewAI? '}
          <Link state={state} to={signup ? '/login' : '/register'}>{signup ? 'Log in' : 'Create an account'}</Link>
        </p>
      </section>
    </main>
  );
}
