import { lazy, Suspense, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, ChartNoAxesColumn, Check, ChevronRight, FileText, History,
  Pencil, Target, TrendingUp, Trophy, Video,
} from 'lucide-react';
import Modal from './Modal';

const SkillRadar = lazy(() => import('./SkillRadar'));

// Older responses used UTC timestamps without a time zone. Group by local day.
function interviewDate(timestamp) {
  if (!timestamp) return null;
  const local = new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(timestamp) ? timestamp : timestamp + 'Z');
  return Number.isNaN(local.getTime()) ? null : local;
}

const shortDate = date => date?.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

export function WeeklyGoal({ userId, completed, today }) {
  const storageKey = 'interviewai:weekly-goal:' + userId;
  const [goal, setGoal] = useState(() => {
    const stored = Number(localStorage.getItem(storageKey));
    return Number.isInteger(stored) && stored > 0 && stored <= 30 ? stored : 3;
  });
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(true);
  const monday = new Date(today);
  monday.setDate(today.getDate() - (today.getDay() + 6) % 7);
  const sessions = completed.map(item => interviewDate(item.completed_at || item.created_at)?.toDateString());
  const week = Array.from({ length: 7 }, (_, i) => {
    const day = new Date(monday);
    day.setDate(monday.getDate() + i);
    return { day, count: sessions.filter(d => d === day.toDateString()).length };
  });
  const count = week.reduce((total, day) => total + day.count, 0);

  function save(event) {
    event.preventDefault();
    const target = Number(new FormData(event.currentTarget).get('target'));
    setGoal(target);
    try {
      localStorage.setItem(storageKey, String(target));
      setSaved(true);
    } catch { setSaved(false); }
    setEditing(false);
  }

  return (
    <section className="dash-panel weekly-goal">
      <div className="dash-section-title">
        <h2><Target size={20}/>Weekly goal</h2>
        <button aria-label="Edit weekly goal" title="Edit weekly goal" onClick={() => setEditing(true)}><Pencil size={16}/></button>
      </div>
      <div>
        <p><strong>{count}</strong> / {goal} {goal === 1 ? 'interview' : 'interviews'} {count >= goal && <span>Goal met</span>}</p>
        <div className="week-meter"><div style={{ width: Math.min(100, 100 * count / goal) + '%' }}/></div>
      </div>
      <ol>
        {week.map(({ day, count }) => (
          <li key={day.getDate()} data-done={count > 0} aria-current={day.toDateString() === today.toDateString() ? 'date' : undefined}
            title={shortDate(day) + ' · ' + count + ' completed'} aria-label={shortDate(day) + ', ' + count + ' completed'}>
            {day.toLocaleDateString('en-US', { weekday: 'narrow' })}
            <span>{count ? <Check size={15} strokeWidth={2.6}/> : day.getDate()}</span>
          </li>
        ))}
      </ol>
      {!saved && <small>Goal updated for this visit only.</small>}
      {editing && <Modal title="Edit weekly goal" onClose={() => setEditing(false)}>
        <form className="setup-form" onSubmit={save}>
          <fieldset>
            <label>Interviews per week
              <input type="number" name="target" defaultValue={goal} min="1" max="30" required/>
            </label>
            <p>Completed interviews count from Monday through Sunday. Your goal is saved in this browser.</p>
          </fieldset>
          <footer>
            <button type="button" onClick={() => setEditing(false)}>Cancel</button>
            <button type="submit" className="action action-blue">Save goal</button>
          </footer>
        </form>
      </Modal>}
    </section>
  );
}

export function Performance({ completed, resume, onAnalytics, analytics }) {
  const scored = completed.map(item => item.overall_score).filter(Number.isFinite);
  const average = scored.length ? Math.round(scored.reduce((sum, n) => sum + n, 0) / scored.length) : '—';
  const best = scored.length ? Math.round(Math.max(...scored)) : '—';
  return (
    <section className="dash-panel performance">
      <div className="dash-section-title">
        <h2>Performance</h2>
        <button className="dash-link" onClick={onAnalytics}>{analytics ? "Overview" : "Analytics"} <ArrowRight size={15}/></button>
      </div>
      <dl>
        <div><dt><Video size={18}/>Completed</dt><dd>{completed.length}</dd></div>
        <div><dt><TrendingUp size={18}/>Average score</dt><dd>{average}<small> / 100</small></dd></div>
        <div><dt><Trophy size={18}/>Best score</dt><dd>{best}<small> / 100</small></dd></div>
        <div><dt><FileText size={18}/>Resume score</dt>
          <dd><Link to="/resume" aria-label="Manage resume">{resume?.ats_score != null ? resume.ats_score + '%' : resume ? 'Manage' : 'Upload'} <ChevronRight size={15}/></Link></dd>
        </div>
      </dl>
    </section>
  );
}

export function RecentInterviews({ interviews, onStart }) {
  return (
    <section className="dash-panel recent-list">
      <div className="dash-section-title">
        <h2>Recent interviews</h2>
        <Link to="/history" className="dash-link">View all <ArrowRight size={15}/></Link>
      </div>
      {interviews.length ? interviews.slice(0, 5).map(interview => {
        const done = interview.status === 'completed';
        return (
          <Link className="recent-row" key={interview.id} to={(done ? '/reports/' : '/interview/') + interview.id}>
            <span>{interview.role}
              <small>{interview.interview_type} · {shortDate(interviewDate(interview.created_at)) || 'Recent'}</small>
            </span>
            <strong>{done ? (interview.overall_score == null ? 'Report' : Math.round(interview.overall_score) + '/100') : 'Resume'}</strong>
            <ChevronRight size={15}/>
          </Link>
        );
      }) : (
        <div className="dash-empty">
          <History size={25}/>
          <strong>No interviews yet</strong>
          <p>Your practice sessions and reports will appear here.</p>
          <button className="dash-link" onClick={onStart}>Start practicing <ArrowRight size={15}/></button>
        </div>
      )}
    </section>
  );
}

export function ResumeSummary({ resume }) {
  return (
    <section className="dash-panel resume-summary">
      <div className="dash-section-title">
        <h2>Your resume</h2>
        <Link className="dash-link" to="/resume">{resume ? 'Manage' : 'Upload'} <ArrowRight size={15}/></Link>
      </div>
      {resume ? <>
        <p>{resume.filename}</p>
        <div>{resume.ats_matched_keywords?.slice(0, 10).map(skill => <span key={skill}>{skill}</span>)}</div>
      </> : <p>Upload a resume to practice questions about your projects and experience.</p>}
    </section>
  );
}

export function Analytics({ completed, onStart }) {
  const [radar, setRadar] = useState(false);
  const metrics = [
    ['Technical', 'technical_knowledge', 'technical'], ['Communication', 'communication'], ['Confidence', 'confidence'],
    ['Eye contact', 'eye_contact'], ['Speech quality', 'speech_quality', 'speech_clarity'], ['Answer quality', 'answer_quality'], ['Relevance', 'semantic_relevance'],
  ];
  const scores = metrics.map(([label, key, legacy]) => {
    const values = completed.map(item => item.scores_breakdown?.[key] ?? item.scores_breakdown?.[legacy]).filter(Number.isFinite);
    const score = values.length ? Math.round(values.reduce((sum, value) => sum + value, 0) / values.length) : null;
    const short = { Communication: 'Clarity', 'Speech quality': 'Speech', 'Answer quality': 'Answers' }[label] || label;
    return { label, short, score };
  });
  const measured = scores.filter(item => item.score != null);
  if (!completed.length) return (
    <div className="dash-panel dash-empty">
      <ChartNoAxesColumn size={32}/>
      <strong>No scores yet</strong>
      <p>Finish your first interview to see your score and skill breakdown.</p>
      <button className="action action-blue" onClick={onStart}>Start practicing <ArrowRight size={16}/></button>
    </div>
  );
  return (
    <div className="dashboard-analytics">
      <section className="dash-panel">
        <h2>Recent scores</h2>
        <div className="score-bars">
          {completed.slice(0, 5).reverse().map(item => (
            <Link key={item.id} to={'/reports/' + item.id} title={'View report for ' + item.role}>
              <strong>{item.overall_score != null ? Math.round(item.overall_score) : '—'}</strong>
              <div style={{height: (item.overall_score || 0) * .8 + '%'}}/>
              <small>{shortDate(interviewDate(item.completed_at || item.created_at))}</small>
            </Link>
          ))}
        </div>
      </section>
      <section className="dash-panel">
        <div className="dash-section-title">
          <h2>Average by skill</h2>
          {measured.length >= 3 && <button className="dash-link" onClick={() => setRadar(!radar)}>
            {radar ? 'Show bars' : 'Show radar'}
          </button>}
        </div>
        {radar && measured.length >= 3 ? (
          <Suspense fallback={<p role="status">Loading chart…</p>}>
            <SkillRadar scores={measured}/>
          </Suspense>
        ) : scores.map(({ label, score }) => (
          <div className="skill-row" key={label}>
            <p>{label} <strong>{score ?? '—'}</strong></p>
            <div className="week-meter"><div style={{ width: (score || 0) + '%' }}/></div>
          </div>
        ))}
      </section>
    </div>
  );
}
