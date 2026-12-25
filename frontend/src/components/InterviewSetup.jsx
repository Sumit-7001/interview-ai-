import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowRight, AudioLines, BriefcaseBusiness, Building2, ChartNoAxesColumnIncreasing,
  Check, ChevronDown, Keyboard, Layers, LoaderCircle, Mic, RotateCcw, SlidersHorizontal,
  Upload, X, Zap,
} from 'lucide-react';
import { companies, topics, presets } from '../data/dashboardTracks';
import API from '../services/api';
import Sidebar from './Sidebar';
import { Voice } from './InterviewPreview';
import './InterviewSetup.css';

import { roles } from '../data/jobRoles';
const domains = [...new Set([...topics.map(item => item.domain), 'Banking & FinTech'])];
const formats = [
  ['Technical', 'Technical', 'Coding & system design'],
  ['Behavioral', 'Behavioral', 'Teamwork & problem solving'],
  ['HR', 'HR & culture', 'Goals & motivation'],
  ['Mixed', 'Mixed', 'A blend of all three'],
  ['Resume-Based', 'Resume-based', 'Your skills & projects'],
];
const levels = ['Entry', 'Mid', 'Senior'];
const defaults = { role: roles[0], domain: '', level: 'Entry', type: 'Technical', customRole: '', question: '' };

function Choice({ children, ...props }) {
  return <span className="setup-select"><select {...props}>{children}</select><ChevronDown size={16}/></span>;
}

export default function InterviewSetup() {
  const navigate = useNavigate();
  const { state } = useLocation();
  const [setup, setSetup] = useState(() => ({
    ...defaults, role: state?.role || defaults.role, type: state?.type || defaults.type,
    level: levels.includes(state?.level) ? state.level : defaults.level,
    customRole: state?.customRole || '',
    domain: state?.domain || '', question: state?.question || '',
  }));
  const [typing, setTyping] = useState(Boolean(state?.typing));
  const [resume, setResume] = useState();
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const activeRequest = useRef(null);
  const { role, type, domain, level, question, customRole } = setup;
  const title = role === 'Other' ? customRole.trim() : role;
  const needsResume = type === 'Resume-Based' && !resume;
  const availableRoles = [...new Set([...roles, state?.role].filter(Boolean))];
  const preset = presets.findIndex(p => p.role === role && p.type === type && p.level === level && p.domain === domain);
  const update = fields => {
    setError('');
    setSetup(prev => ({ ...prev, ...fields }));
  };

  useEffect(() => {
    const controller = new AbortController();
    API.get('/api/resume', { signal: controller.signal, timeout: 10000 }).then(res => {
      if (!controller.signal.aborted) setResume(res.data || null);
    }).catch(err => {
      if (!controller.signal.aborted) setResume(err.response?.status === 404 ? null : false);
    });
    return () => controller.abort();
  }, [retry]);

  useEffect(() => () => activeRequest.current?.abort(), []);

  async function launch(event) {
    event.preventDefault();
    if (activeRequest.current || needsResume) return;
    if (!title) {
      setError('Enter a job title to start your interview.');
      return;
    }
    setBusy(true);
    setError('');
    const request = new AbortController();
    activeRequest.current = request;
    try {
      const { data } = await API.post('/api/interviews', {
        role: title,
        experience_level: level,
        interview_type: type,
        company_domain: domain || undefined,
        focus_question: question || undefined,
      }, { signal: request.signal });
      if (!data?.id) throw new Error('Missing session ID');
      if (!request.signal.aborted) {
        try { sessionStorage.setItem('interview-mode-' + data.id, typing ? 'text' : 'voice'); }
        catch { /* Navigation state still carries the selected input method. */ }
        navigate('/interview/' + data.id, { replace: true, state: { typing } });
      }
    } catch (err) {
      if (request.signal.aborted) return;
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : 'Couldn’t start your interview. Check your connection and try again.');
      activeRequest.current = null;
      setBusy(false);
    }
  }

  return (
    <div className="setup-shell">
      <Sidebar/>
      <main className="interview-setup">
        <header>
          <h1>Start interview</h1>
          <button type="button" disabled={busy} onClick={() => { update(defaults); setTyping(false); }}>
            <RotateCcw size={15}/> Reset
          </button>
        </header>
        <form onSubmit={launch} className="setup-grid" aria-busy={busy}>
          <fieldset className="setup-fields" disabled={busy}>
            {question && <div className="starting-question">
              <div><strong>Opening question</strong><p>{question}</p></div>
              <button type="button" aria-label="Remove question" onClick={() => update({ question: '' })}><X size={17}/></button>
            </div>}
            <section>
              <div className="setup-heading">
                <h2><SlidersHorizontal size={19}/> Interview details</h2>
                <label className="setup-presets">
                  <Zap size={15}/> Quick preset <ChevronDown size={14}/>
                  <select aria-label="Quick preset" value={preset} onChange={e => update(presets[e.target.value] || { ...defaults, question })}>
                    <option value="-1">Custom interview</option>
                    {presets.map((item, i) => <option key={item.label} value={i}>{item.label}</option>)}
                  </select>
                </label>
              </div>
              <div className="setup-pair">
                <label>Target role
                  <Choice value={role} onChange={e => update({ role: e.target.value })}>
                    {availableRoles.map(r => <option key={r}>{r}</option>)}
                    <option value="Other">Custom role…</option>
                  </Choice>
                </label>
                <label>Company or topic
                  <Choice value={domain} onChange={e => update({ domain: e.target.value })}>
                    <option value="">General interview</option>
                    {domain && !domains.includes(domain) && !companies.some(c => c.domain === domain) && <option>{domain}</option>}
                    <optgroup label="Companies">{companies.map(c => <option key={c.id}>{c.domain}</option>)}</optgroup>
                    <optgroup label="Topics">{domains.map(d => <option key={d}>{d}</option>)}</optgroup>
                  </Choice>
                </label>
              </div>
              {role === 'Other' && <label>Custom role
                <input required maxLength={100} pattern=".*\S.*" title="Enter a job title" placeholder="e.g. UX designer"
                  value={customRole} onChange={e => update({ customRole: e.target.value })}/>
              </label>}
              <div className="setup-levels" role="group" aria-label="Experience level">Experience level
                <div>
                  {levels.map((value, i) => (
                    <button type="button" key={value} aria-pressed={level === value} onClick={() => update({ level: value })}>
                      <span aria-hidden="true">{levels.map((l, j) => <i key={l} style={{ opacity: j <= i ? 1 : .23 }}/>)}</span>
                      {value}
                    </button>
                  ))}
                </div>
              </div>
            </section>
            <section>
              <h2><Layers size={20}/> Interview format</h2>
              <div className="setup-formats" role="group" aria-label="Interview format">
                {formats.map(([value, name, description]) => {
                  const cv = value === 'Resume-Based';
                  const unavailable = cv && !resume;
                  const content = <>
                    <i data-art={value} aria-hidden="true"/>
                    <span>{name}<small>{cv && resume?.filename ? resume.filename : description}</small></span>
                  </>;
                  if (unavailable) return <div className="setup-cv" key={value}>{content}
                    {resume === undefined ? <span role="status">Checking…</span> : resume === false
                      ? <button type="button" onClick={() => { setResume(undefined); setRetry(v => v + 1); }}>Retry check</button>
                      : <Link to="/resume" state={{ setup: { ...setup, typing } }}><Upload size={14}/> Upload resume</Link>}
                  </div>;
                  return <button type="button" key={value} aria-pressed={type === value} onClick={() => update({ type: value })}>
                    {content}<span className="format-check">{type === value && <Check strokeWidth={3} size={12}/>}</span>
                  </button>;
                })}
              </div>
            </section>
          </fieldset>
          <aside className="setup-preview">
            <div className="interviewer-art"><Voice/><span><AudioLines size={16}/> AI interviewer</span></div>
            <div className="setup-summary">
              <h2>Session preview</h2>
              <dl>
                {[[BriefcaseBusiness, 'Role', title || 'Custom role'], [Building2, 'Focus', domain || 'General interview'],
                  [ChartNoAxesColumnIncreasing, 'Level', level], [Layers, 'Format', formats.find(f => f[0] === type)?.[1]]]
                  .map(([Icon, label, value]) => <div key={label}><dt><Icon size={16}/>{label}</dt><dd>{value}</dd></div>)}
              </dl>
              <fieldset disabled={busy}>
                <legend>Answer mode</legend>
                <div>
                  <button type="button" aria-pressed={!typing} onClick={() => setTyping(false)}><Mic size={16}/> Voice</button>
                  <button type="button" aria-pressed={typing} onClick={() => setTyping(true)}><Keyboard size={17}/> Text</button>
                </div>
                <p>{typing ? 'Type your answers without a mic or camera.' : 'Use your mic to answer. Camera is optional.'} You can switch modes during the interview.</p>
              </fieldset>
              {error && <p className="setup-error" role="alert">{error}</p>}
              <button type="submit" className="action action-blue" disabled={busy || needsResume}>
                {busy ? <><LoaderCircle size={17} className="animate-spin"/> Preparing interview…</> : <>Start interview <ArrowRight size={17}/></>}
              </button>
              <button type="button" disabled={busy} onClick={() => navigate(state?.from || '/dashboard', { replace: true })}>Cancel</button>
            </div>
          </aside>
        </form>
      </main>
    </div>
  );
}
