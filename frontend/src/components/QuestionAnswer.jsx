import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Check, ChevronLeft, ChevronRight, CircleAlert, Copy, Lightbulb, Play, Sparkles, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { companies } from '../data/questionLibrary';
import API from '../services/api';

export function Difficulty({ level }) {
  return <span className="qb-level" data-level={level}>{level}</span>;
}

export function SaveButton({ saved, toggle }) {
  const label = saved ? 'Remove bookmark' : 'Save question';
  return (
    <button className="qb-save" onClick={toggle} aria-label={label} aria-pressed={saved} title={label}>
      <Bookmark size={18} fill={saved ? 'currentColor' : 'none'}/>
    </button>
  );
}

function Formatted({ text }) {
  return <div className="qb-text">{text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith('`')) return <code key={i}>{part.slice(1, -1)}</code>;
    return part.replace(/^#{1,5} /gm, '').replace(/^- /gm, '• ');
  })}</div>;
}

function Example({ example }) {
  const [label, setLabel] = useState('Copy code');
  async function copy() {
    try {
      await navigator.clipboard.writeText(example.code);
      setLabel('Copied');
    } catch {
      setLabel('Select code to copy manually');
    }
  }
  return (
    <section className="qb-code">
      <div>
        {example.language}
        <button onClick={copy}>{label === 'Copied' ? <Check size={14}/> : <Copy size={14}/>}{label}</button>
      </div>
      <pre><code>{example.code}</code></pre>
    </section>
  );
}

export default function QuestionAnswer({ question, saved, toggle, practice, close, prev, next }) {
  const ref = useRef(null);
  const { user } = useAuth();
  const [extra, setExtra] = useState(null);
  const company = companies.find(c => c.id === question.company)?.name;
  const details = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  useEffect(() => {
    if (extra) details.current?.scrollIntoView({ block: 'nearest' });
  }, [extra]);

  async function explain() {
    setExtra({ loading: true });
    try {
      const { data } = await API.post('/api/question-bank/explain', {
        question_id: question.id, question_text: question.question, company, language_preference: 'Standard',
      });
      setExtra({ title: data.source === 'fallback' ? 'Study guide' : 'AI explanation', text: data.explanation });
    } catch {
      setExtra({ title: 'Couldn’t load the explanation', text: 'Try again in a moment.' });
    }
  }

  return (
    <dialog ref={ref} className="qb-dialog" aria-labelledby="answer-title" onCancel={close}
      onClick={e => { if (e.target === ref.current) close(); }}>
      <div>
        <header>
          <span>{question.category}</span>
          <Difficulty level={question.difficulty}/>
          <SaveButton saved={saved} toggle={toggle}/>
          <button className="qb-icon" aria-label="Close answer" onClick={close}><X size={20}/></button>
        </header>
        <article>
          <h2 id="answer-title">{question.question}</h2>
          {company && <small>{company}</small>}
          {question.summary && <section className="qb-summary"><h3>Key takeaway</h3><Formatted text={question.summary}/></section>}
          <section><h3>Detailed answer</h3><Formatted text={question.answer}/></section>
          {question.code_example && <Example example={question.code_example}/>}
          {question.interviewer_tip && <section><h3><Lightbulb size={18}/>Interview tip</h3><Formatted text={question.interviewer_tip}/></section>}
          {question.common_mistakes && <section><h3><CircleAlert size={17}/>Common mistakes</h3><Formatted text={question.common_mistakes}/></section>}
          {question.follow_ups?.length > 0 && <section>
            <h3>Follow-up questions</h3>
            <ul>{question.follow_ups.map(item => <li key={item}>{item}</li>)}</ul>
          </section>}
          <div ref={details} aria-live="polite">
            {extra?.text && <section className="qb-summary"><h3>{extra.title}</h3><Formatted text={extra.text}/></section>}
          </div>
        </article>
        <footer>
          {(prev || next) && <div>
            <button className="qb-icon" aria-label="Previous question" disabled={!prev} onClick={prev}><ChevronLeft size={18}/></button>
            <button className="qb-icon" aria-label="Next question" disabled={!next} onClick={next}><ChevronRight size={18}/></button>
          </div>}
          {user
            ? <button className="qb-secondary" onClick={explain} disabled={extra?.loading}>
                <Sparkles size={16}/>{extra?.loading ? 'Thinking…' : 'Explain with AI'}
              </button>
            : <Link className="qb-secondary" to="/login" state={{ questionId: question.id }}><Sparkles size={16}/>Log in for AI</Link>}
          <button className="action action-blue" onClick={() => practice(question)}><Play size={14} fill="currentColor"/>Practice</button>
        </footer>
      </div>
    </dialog>
  );
}
