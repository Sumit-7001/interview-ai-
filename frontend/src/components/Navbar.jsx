import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, Menu, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Brand from './Brand';

export default function Navbar() {
  const [open, setOpen] = useState(false);
  const toggle = useRef(null);
  const { user, logout } = useAuth();

  return (
    <header className="site-header" onKeyDown={event => {
      if (event.key === 'Escape' && open) {
        setOpen(false);
        toggle.current.focus();
      }
    }} onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}>
      <Brand />
      <div className="site-actions">
        {user ? <button onClick={logout}>Sign out</button> : <Link to="/login">Log in</Link>}
        <Link className="action action-ink" to={user ? '/dashboard' : '/register'}>
          {user ? 'Dashboard' : 'Get started'} <ArrowUpRight size={17} />
        </Link>
        <button className="menu-toggle" ref={toggle} aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open} aria-controls="main-menu" onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
      <nav aria-label="Main" id="main-menu" data-open={open} onClick={() => setOpen(false)}>
        <a href="#features">Features</a>
        <a href="#how-it-works">How it works</a>
        <Link to="/question-bank">Question bank</Link>
        <a href="#pricing">Pricing</a>
        <a href="#faq">FAQ</a>
      </nav>
    </header>
  );
}
