import { Link } from 'react-router-dom';

export default function Brand({ onClick }) {
  return (
    <Link onClick={onClick} to="/" className="brand" aria-label="InterviewAI home">
      <img src="/voice.svg" alt="" width="36" height="36" />
      <span>Interview<span>AI</span></span>
    </Link>
  );
}
