import { Link } from 'react-router-dom';
import Brand from './Brand';

export default function Footer() {
  return (
    <footer className="site-footer">
      <Brand />
      <nav aria-label="Footer">
        <a href="#formats">Interview formats</a>
        <Link to="/question-bank">Question bank</Link>
        <Link to="/dashboard">Dashboard</Link>
        <a href="#faq">FAQ</a>
      </nav>
      <small>© {new Date().getFullYear()} InterviewAI</small>
    </footer>
  );
}
