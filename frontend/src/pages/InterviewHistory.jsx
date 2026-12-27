import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Search, ArrowUpDown, ArrowRight, Trash2, Plus, CheckCircle2, TrendingUp, Trophy, CodeXml, MessagesSquare, BriefcaseBusiness, FileText, Layers } from 'lucide-react';
import './InterviewHistory.css';
import Sidebar from '../components/Sidebar';
import { useAlert } from '../context/AlertContext';
import API, { readPage } from '../services/api';

const InterviewHistory = () => {
  const { toast, confirm } = useAlert();
  const [interviews, setInterviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [loadError, setLoadError] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all'); // all | completed | active
  const [sortBy, setSortBy] = useState('date_desc'); // date_desc | date_asc | score_desc | score_asc

  useEffect(() => {
    const controller = new AbortController();
    const fetchHistory = async () => {
      try {
        const sessions = await readPage('/api/history', controller.signal);
        if (!Array.isArray(sessions)) throw new Error('Invalid history response');
        if (!controller.signal.aborted) setInterviews(sessions);
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    fetchHistory();
    return () => controller.abort();
  }, [attempt]);

  const handleDelete = async (id, e) => {
    e.preventDefault();
    const confirmed = await confirm({
      title: 'Delete Interview Session?',
      message: 'This action will permanently delete this interview session, performance scores, and speech analysis. It cannot be recovered.',
      confirmText: 'Delete Permanently',
      cancelText: 'Keep Session',
      type: 'danger'
    });
    if (!confirmed) return;

    try {
      await API.delete(`/api/interviews/${id}`);
      setInterviews(prev => prev.filter(i => i.id !== id));
      toast.success("Interview session removed from history.", "Session Deleted");
    } catch (err) {
      console.error("Failed to delete interview session:", err);
      toast.error("Failed to delete session from database. Please try again.", "Delete Failed");
    }
  };

  // Filter & Sort logic
  const filteredInterviews = interviews
    .filter(item => {
      if (!item) return false;
      const roleStr = [item.role, item.company_domain, item.interview_type].join(' ');
      const matchRole = roleStr.toLowerCase().includes(searchQuery.trim().toLowerCase());
      const matchStatus = statusFilter === 'all' || item.status === statusFilter;
      return matchRole && matchStatus;
    })
    .sort((a, b) => {
      const dateA = new Date(a?.created_at || 0).getTime();
      const dateB = new Date(b?.created_at || 0).getTime();
      if (sortBy === 'date_desc') {
        return dateB - dateA;
      } else if (sortBy === 'date_asc') {
        return dateA - dateB;
      } else if (sortBy === 'score_desc') {
        const scoreA = a?.overall_score !== null && a?.overall_score !== undefined ? a.overall_score : -1;
        const scoreB = b?.overall_score !== null && b?.overall_score !== undefined ? b.overall_score : -1;
        return scoreB - scoreA;
      } else if (sortBy === 'score_asc') {
        const scoreA = a?.overall_score !== null && a?.overall_score !== undefined ? a.overall_score : 101;
        const scoreB = b?.overall_score !== null && b?.overall_score !== undefined ? b.overall_score : 101;
        return scoreA - scoreB;
      }
      return 0;
    });


  if (loadError) return (
    <main className="min-h-screen grid place-content-center gap-4 bg-cream">
      <p role="alert">Couldn’t load interview history.</p>
      <button className="action action-blue" onClick={() => { setLoading(true); setLoadError(false); setAttempt(n => n + 1); }}>Retry</button>
      <Link to="/dashboard">Back to dashboard</Link>
    </main>
  );

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
          <span className="text-sm font-semibold text-gray-500">Loading History Logs...</span>
        </div>
      </div>
    );
  }

  const completed = interviews.filter(item => item.status === 'completed');
  const scores = completed.map(item => item.overall_score).filter(Number.isFinite);
  const average = scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : '—';
  const best = scores.length ? Math.round(Math.max(...scores)) : '—';
  const filters = [
    ['all', 'All', interviews.length],
    ['active', 'In progress', interviews.filter(item => item.status === 'active').length],
    ['completed', 'Completed', completed.length],
  ];

  return (
    <div className="history-shell">
      <Sidebar/>
      <main className="ih">
        <header>
          <h1>Interview history</h1>
          <Link className="action action-blue" to="/interview/new"><Plus size={17}/> New interview</Link>
        </header>
        <dl className="ih-overview" aria-label="All-time interview statistics">
          <div><dt><CheckCircle2/>Completed</dt><dd>{completed.length}</dd></div>
          <div><dt><TrendingUp/>Average score</dt><dd>{average}<small> / 100</small></dd></div>
          <div><dt><Trophy/>Best score</dt><dd>{best}<small> / 100</small></dd></div>
        </dl>
        <section className="ih-panel" aria-label="Interview sessions">
          <div className="ih-tools">
            <div className="ih-tabs" role="group" aria-label="Session status">
              {filters.map(([value, label, count]) =>
                <button key={value} aria-pressed={statusFilter === value} onClick={() => setStatusFilter(value)}>
                  {label} <span>{count}</span>
                </button>)}
            </div>
            <label className="ih-search">
              <Search size={16}/>
              <input type="search" aria-label="Search role, company or format" placeholder="Role, company or format"
                value={searchQuery} onChange={e => setSearchQuery(e.target.value)}/>
            </label>
            <label className="ih-sort">
              <ArrowUpDown size={15}/>
              <select aria-label="Sort interviews" value={sortBy} onChange={e => setSortBy(e.target.value)}>
                <option value="date_desc">Newest first</option>
                <option value="date_asc">Oldest first</option>
                <option value="score_desc">Highest score</option>
                <option value="score_asc">Lowest score</option>
              </select>
            </label>
          </div>
          <span className="sr-only" role="status">{filteredInterviews.length} matching sessions</span>
          {filteredInterviews.length ? <>
            <div className="ih-row ih-labels" aria-hidden="true">
              <span>Interview</span><span>Started</span><span>Status</span><span>Result</span>
            </div>
            <ul>
              {filteredInterviews.map(item =>
                <Session key={item.id} item={item} onDelete={handleDelete}/>)}
            </ul>
          </> : <div className="ih-empty">
            {interviews.length ? <>
              <h2>No matching interviews</h2>
              <button onClick={() => { setStatusFilter('all'); setSearchQuery(''); }}>Clear filters</button>
            </> : <>
              <h2>No interviews yet</h2>
              <Link to="/interview/new">Start your first interview <ArrowRight size={16}/></Link>
            </>}
          </div>}
        </section>
      </main>
    </div>
  );
};

const formats = { Technical: CodeXml, Behavioral: MessagesSquare, HR: BriefcaseBusiness, 'Resume-Based': FileText };

function Session({ item, onDelete }) {
  const done = item.status === 'completed';
  const Icon = formats[item.interview_type] || Layers;
  const start = item.created_at && new Date(item.created_at);
  const answered = item.answer_times.length;
  const score = Number.isFinite(item.overall_score) ? Math.round(item.overall_score) : null;
  return <li className="ih-row">
    <div className="ih-role">
      <i data-type={item.interview_type}><Icon size={20}/></i>
      <div><h2>{item.role}</h2><p>{[item.interview_type, item.company_domain, item.experience_level].filter(Boolean).join(' · ')}</p></div>
    </div>
    <time dateTime={item.created_at || undefined}>
      {start ? start.toLocaleDateString('en-US', {month:'short', day:'numeric', year:'numeric'}) : '—'}
      {start && <small>{start.toLocaleTimeString([], {hour:'numeric', minute:'2-digit'})}</small>}
    </time>
    <span className="ih-status" data-done={done}>{done ? 'Completed' : 'In progress'}</span>
    <div className="ih-result">
      {done ? score === null ? 'Unscored' : <>
        <b>{score}</b> / 100
        <progress aria-label="Overall score" value={score} max="100"/>
      </> : answered ? answered + ' answered' : 'No answers yet'}
    </div>
    <div className="ih-actions">
      <Link to={done ? '/reports/' + item.id : '/interview/' + item.id}>
        {done ? 'View report' : 'Resume'} <ArrowRight size={15}/>
      </Link>
      <button title="Delete session" aria-label={'Delete ' + item.role + ' interview ' + (start?.toLocaleString() || '')}
        onClick={e => onDelete(item.id, e)}><Trash2 size={16}/></button>
    </div>
  </li>;
}

export default InterviewHistory;
