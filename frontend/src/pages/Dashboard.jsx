import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CalendarDays, Plus, Search } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import PracticeActivity from '../components/PracticeActivity';
import Sidebar from '../components/Sidebar';
import { Analytics, Performance, RecentInterviews, WeeklyGoal } from '../components/DashboardCard';
import { PracticeLibrary, QuickPractice, PracticeOptions } from '../components/PracticeLibrary';
import API from '../services/api';
import './Dashboard.css';

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const analytics = params.get('view') === 'analytics';
  const [data, setData] = useState(null);
  const [library, setLibrary] = useState(null);
  const [today, setToday] = useState(() => new Date());

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal, timeout: 10000 };
    Promise.allSettled([API.get('/api/interviews', options), API.get('/api/resume', options), API.get('/api/activity/logins', options)])
      .then(([history, cv, logins]) => {
        if (controller.signal.aborted) return;
        const validHistory = Array.isArray(history.value?.data);
        setData({
          logins: logins.value?.data,
          historyAvailable: validHistory,
          interviews: validHistory ? history.value.data : [],
          resume: cv.value?.data || null,
          failed: !validHistory || (cv.status === 'rejected' && cv.reason.response?.status !== 404),
        });
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      const now = new Date();
      if (now.toDateString() !== today.toDateString()) setToday(now);
    }, 60000);
    return () => clearInterval(timer);
  }, [today]);

  useEffect(() => {
    const search = event => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
        event.preventDefault();
        setLibrary('All');
      }
    };
    window.addEventListener('keydown', search);
    return () => window.removeEventListener('keydown', search);
  }, []);

  function choose(item) {
    setLibrary(null);
    if (item.requiresResume && !data.resume) {
      navigate('/resume');
      return;
    }
    navigate('/interview/new', {
      state: {
        role: item.defaultRole,
        type: item.type || item.interviewType,
        domain: item.domain || item.company_domain,
      },
    });
  }

  const showAnalytics = show => {
    setParams(show ? { view: 'analytics' } : {});
    window.scrollTo(0, 0);
  };

  if (!data) return <div role="status" className="min-h-screen grid place-items-center bg-cream">
    <span className="w-9 h-9 border-4 border-primary border-t-transparent rounded-full animate-spin"/>
    <span className="sr-only">Loading dashboard</span>
  </div>;

  const { interviews, resume, failed } = data;
  const completed = interviews.filter(item => item.status === 'completed')
    .sort((a, b) => Date.parse(b.completed_at || b.created_at) - Date.parse(a.completed_at || a.created_at));
  const pending = interviews.find(item => item.status === 'active');
  const start = () => navigate('/interview/new');

  return (
    <div className="dashboard-shell">
      <Sidebar/>
      <main className="dashboard">
        <header className="dash-header">
          {analytics ? (
            <button className="back-overview" onClick={() => showAnalytics(false)}>
              <ArrowLeft size={19}/> Dashboard
            </button>
          ) : <h1>Dashboard</h1>}
          <div>
            <button className="library-trigger" aria-label="Search practice" onClick={() => setLibrary('All')}>
              <Search size={17}/> <span>Search practice</span> <kbd>{navigator.platform.includes('Mac') ? '⌘ K' : 'Ctrl K'}</kbd>
            </button>
            <time><CalendarDays size={17}/>{today.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })}</time>
          </div>
        </header>

        {failed && <p className="dash-error" role="alert">Some data couldn’t load. <button onClick={() => navigate(0)}>Retry</button></p>}

        <div className="dash-layout">
          {analytics ? (
            <div className="analytics-column">
              <h1>Interview analytics</h1>
              <Analytics completed={completed} onStart={start}/>
            </div>
          ) : (
            <>
              <section className="dash-welcome">
                <h2>Welcome back, {user.first_name || 'there'}!</h2>
                <p>What would you like to practice today?</p>
                <div>
                  <button className="action action-blue" onClick={start}><Plus size={18}/> New interview</button>
                  {pending && <Link to={'/interview/' + pending.id}>Continue <ArrowRight size={15}/></Link>}
                </div>
              </section>
              <QuickPractice open={setLibrary} select={choose} resume={resume}/>
              <PracticeOptions open={setLibrary} select={choose}/>
            </>
          )}
          <WeeklyGoal today={today} userId={user.id} completed={completed}/>
          <div className="dash-secondary">
            <PracticeActivity today={today} interviews={data.historyAvailable ? interviews : null} logins={data.logins}/>
            <Performance completed={completed} resume={resume} onAnalytics={() => showAnalytics(!analytics)} analytics={analytics}/>
            <RecentInterviews interviews={interviews} onStart={start}/>
          </div>
        </div>
      </main>
      {library && <PracticeLibrary tab={library} select={choose} onClose={() => setLibrary(null)}/>}
    </div>
  );
}
