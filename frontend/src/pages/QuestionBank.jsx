import { useRef, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowRight, Bookmark, BriefcaseBusiness, Building2, CalendarDays, ChevronDown,
  ChevronLeft, ChevronRight, FileText, Play, RotateCcw, Search, Shuffle, X,
} from 'lucide-react';
import Sidebar from '../components/Sidebar';
import CompanyPdfViewer from '../components/CompanyPdfViewer';
import QuestionAnswer, { Difficulty, SaveButton } from '../components/QuestionAnswer';
import { useAuth } from '../context/AuthContext';
import { useAlert } from '../context/AlertContext';
import { companies as employers } from '../data/dashboardTracks';
import {
  bookmarkKey, byRole, companies, documents, findQuestions, loadBookmarks, questions, roles,
} from '../data/questionLibrary';
import './QuestionBank.css';

const employer = id => employers.find(c => c.id === (id === 'tech-mahindra' ? 'techm' : id));
const pageSize = 12;
const defaultFilters = { query: '', difficulty: '', category: '', sort: 'default' };
const roleTitles = { 'frontend-react': 'React Developer', 'backend-python': 'Python Developer', 'swe-general': 'Software Engineer' };
const daily = questions.filter(q => q.question.length <= 88 && q.category !== 'HR');

function Featured({ open, bookmarks, toggle }) {
  const [index, setIndex] = useState(() => {
    const date = new Date();
    return Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000) % daily.length;
  });
  const [shuffled, setShuffled] = useState(false);
  const item = daily[index];
  return (
    <section className="qb-feature">
      <div><CalendarDays size={17}/> {shuffled ? 'Practice question' : 'Question of the day'}</div>
      <h2 aria-live="polite">{item.question}</h2>
      <div>
        <button className="action action-ink" onClick={() => open(item)}>View answer <ArrowRight size={16}/></button>
        <button className="qb-icon" title="Shuffle questions" aria-label="Shuffle questions" onClick={() => {
          setIndex((index + 1 + Math.floor(Math.random() * (daily.length - 1))) % daily.length);
          setShuffled(true);
        }}><Shuffle size={17}/></button>
        <SaveButton saved={bookmarks.includes(item.id)} toggle={() => toggle(item.id)}/>
      </div>
    </section>
  );
}

function Browse({ tab, role, company, changeTab, select, pdf }) {
  const showRoles = tab === 'roles';
  const count = (items, companyId) => {
    const total = companyId ? items.filter(item => item.company === companyId).length : items.length;
    return total + (total === 1 ? ' question' : ' questions');
  };
  return (
    <section className="qb-browse">
      <div className="qb-tabs">
        <button aria-pressed={showRoles} onClick={() => changeTab('roles')}><BriefcaseBusiness size={17}/>By role</button>
        <button aria-pressed={!showRoles} onClick={() => changeTab('companies')}><Building2 size={17}/>By company</button>
        <button className="qb-docs" onClick={pdf}><FileText size={16}/>Company PDFs</button>
      </div>
      <div className="qb-options">
        {showRoles ? roles.map(item => (
          <button key={item.id} aria-pressed={role === item} onClick={() => select('domain', item.id)}>
            <i className="qb-art" aria-hidden="true" style={{ backgroundPosition: (item.index % 4) * 100 / 3 + '% ' + (item.index > 3 ? '100%' : '0%') }}/>
            <span>{item.label}<small>{count(byRole[item.id], company?.id)}</small></span>
            <ChevronRight size={15}/>
          </button>
        )) : companies.map(item => {
          const Logo = employer(item.id).Logo;
          return (
            <button key={item.id} aria-pressed={company === item} onClick={() => select('company', item.id)}>
              <Logo className="qb-logo"/>
              <span>{item.name}<small>{count(role ? byRole[role.id] : questions, item.id)}</small></span>
              <ChevronRight size={15}/>
            </button>
          );
        })}
      </div>
    </section>
  );
}

function CompanyDocuments({ initial, developer, back }) {
  const [id, setId] = useState(initial?.id || 'tcs');
  const [dev, setDev] = useState(developer);
  const collection = dev ? documents : companies;
  const company = collection.find(c => c.id === id);
  return (
    <div className="qb-documents">
      <div className="qb-toolbar">
        <button className="qb-secondary" onClick={back}><ChevronLeft size={16}/>Questions</button>
        <select aria-label="PDF collection" value={dev ? 'dev' : 'general'} onChange={e => setDev(e.target.value === 'dev')}>
          <option value="general">General collection</option><option value="dev">Developer collection</option>
        </select>
        <select aria-label="PDF company" value={id} onChange={e => setId(e.target.value)}>
          {collection.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </div>
      <CompanyPdfViewer key={company.pdfUrl} company={{ ...company, hasPdf: true, fileName: company.fileName || company.pdfUrl.split('/').pop() }}/>
    </div>
  );
}

export default function QuestionBank() {
  const { user, loading } = useAuth();
  if (loading) return <main role="status" className="p-8">Loading questions…</main>;
  const storageKey = user ? bookmarkKey + ':' + user.id : bookmarkKey;
  return <Library key={storageKey} storageKey={storageKey} />;
}

function Library({ storageKey }) {
  const { toast } = useAlert();
  const navigate = useNavigate();
  const location = useLocation();
  const [params, setParams] = useSearchParams();
  const role = roles.find(r => r.id === params.get('domain'));
  const company = companies.find(c => c.id === params.get('company'));
  const saved = params.get('view') === 'saved';
  const pdf = params.get('view') === 'pdf';
  const [tab, setTab] = useState(company ? 'companies' : 'roles');
  const [bookmarks, setBookmarks] = useState(() => loadBookmarks(storageKey));
  const [filters, setFilters] = useState(defaultFilters);
  const [page, setPage] = useState(1);
  const [answer, setAnswer] = useState(() => questions.find(q => q.id === location.state?.questionId));
  function closeAnswer() {
    setAnswer(null);
    if (location.state?.questionId) navigate(location.pathname + location.search, { replace: true });
  }
  const [featured, setFeatured] = useState(false);
  const list = useRef(null);

  const savedList = questions.filter(q => bookmarks.includes(q.id));
  const pool = role ? byRole[role.id] : questions;
  const source = saved ? savedList : company ? pool.filter(q => q.company === company.id) : pool;
  const categories = [...new Set(source.map(q => q.category))].sort();
  const category = categories.includes(filters.category) ? filters.category : '';
  const results = findQuestions({ source, ...filters, category });
  const numberOfPages = Math.max(1, Math.ceil(results.length / pageSize));
  const currentPage = Math.min(page, numberOfPages);
  const offset = (currentPage - 1) * pageSize;
  const answerIndex = featured ? -1 : results.indexOf(answer);

  function update(changes) {
    setFilters({ ...filters, ...changes });
    setPage(1);
  }

  function change(params) {
    setParams(params);
    update(defaultFilters);
  }

  function select(name, value) {
    const next = new URLSearchParams(params);
    if (params.get(name) === value) next.delete(name);
    else next.set(name, value);
    change(next);
  }

  function toggle(id) {
    const next = bookmarks.includes(id) ? bookmarks.filter(key => key !== id) : [...bookmarks, id];
    setBookmarks(next);
    try { localStorage.setItem(storageKey, JSON.stringify(next)); }
    catch { toast.warning('Changes will only last until you refresh.', 'Storage unavailable'); }
  }

  function practice(item) {
    const isDaily = item && featured;
    const selected = (!isDaily && role) || roles.find(r => r.id === item?.domain);
    navigate('/interview/new', { state: {
      role: roleTitles[selected?.id] || selected?.name,
      domain: employer(item?.company || company?.id)?.domain,
      question: item?.question,
      from: location.pathname + location.search,
    } });
  }

  function changePage(number) {
    setPage(number);
    list.current.scrollIntoView({ block: 'start' });
  }

  return (
    <div className="qb-shell">
      <Sidebar/>
      <main className="question-bank">
        <header className="qb-header">
          <h1>Question bank</h1>
          <button className="qb-secondary" aria-pressed={saved} onClick={() => change(saved ? {} : { view: 'saved' })}>
            <Bookmark size={16} fill={saved ? 'currentColor' : 'none'}/> Saved <span>{savedList.length}</span>
          </button>
          <button className="action action-blue" onClick={() => practice()}><Play size={14} fill="currentColor"/>Start mock interview</button>
        </header>
        {pdf ? <CompanyDocuments initial={company} developer={['frontend-react','backend-python','full-stack'].includes(role?.id)}
          back={() => { const next = new URLSearchParams(params); next.delete('view'); change(next); }}/> : <>
          {!saved && <>
            <Featured bookmarks={bookmarks} toggle={toggle} open={item => { setFeatured(true); setAnswer(item); }}/>
            <Browse tab={tab} changeTab={setTab} role={role} company={company} select={select}
              pdf={() => change({ ...Object.fromEntries(params), view: 'pdf' })}/>
          </>}
          <section className="qb-list" ref={list}>
            <div className="qb-list-head">
              <h2>{saved ? 'Saved questions' : [role?.label, company?.name].filter(Boolean).join(' · ') || 'All questions'}</h2>
              <span aria-live="polite">{results.length}</span>
              {(role || company || saved) && <button className="qb-clear" onClick={() => change({})}>Show all</button>}
              <label className="qb-sort">Sort by
                <select aria-label="Sort questions" value={filters.sort} onChange={e => update({ sort: e.target.value })}>
                  <option value="default">Recommended</option>
                  <option value="easy">Easy first</option>
                  <option value="hard">Hard first</option>
                  <option value="alpha">A to Z</option>
                </select>
                <ChevronDown size={15}/>
              </label>
            </div>
            <div className="qb-table">
              <div className="qb-toolbar">
                <div className="qb-search">
                  <Search size={18}/>
                  <input aria-label="Search questions" placeholder="Search questions or keywords…" value={filters.query}
                    onChange={e => update({ query: e.target.value })}/>
                  {filters.query && <button aria-label="Clear search" onClick={() => update({query: ''})}><X size={17}/></button>}
                </div>
                <select aria-label="Topic" value={category} onChange={e => update({category: e.target.value})}>
                  <option value="">All topics</option>
                  {categories.map(name => <option key={name}>{name}</option>)}
                </select>
                <select aria-label="Difficulty" value={filters.difficulty} onChange={e => update({difficulty: e.target.value})}>
                  <option value="">Difficulty</option>
                  <option>Easy</option><option>Medium</option><option>Hard</option>
                </select>
                <button className="qb-icon" title="Reset filters" aria-label="Reset filters" onClick={() => update(defaultFilters)}><RotateCcw size={17}/></button>
              </div>
              {results.slice(offset, offset + pageSize).map((q, index) => (
                <div className="qb-row" key={q.id}>
                  <button className="qb-open" onClick={() => { setAnswer(q); setFeatured(false); }}>
                    <small>{String(index + 1 + offset).padStart(2,'0')}</small>
                    <strong>{q.question}</strong>
                    <span className="qb-topic">{q.category}</span>
                    <Difficulty level={q.difficulty}/>
                    <ChevronRight size={18}/>
                  </button>
                  <SaveButton saved={bookmarks.includes(q.id)} toggle={() => toggle(q.id)}/>
                </div>
              ))}
              {!results.length && <div className="qb-empty">
                {saved && !savedList.length ? <>
                  <Bookmark/><h3>No saved questions yet</h3>
                  <p>Use the bookmark icon next to any question to save it here.</p>
                  <button className="qb-clear" onClick={() => change({})}>Browse questions</button>
                </> : <>
                  <Search/><h3>No questions match these filters</h3>
                  <button className="qb-clear" onClick={() => source.length ? update(defaultFilters) : change({})}>{source.length ? 'Reset filters' : 'Show all questions'}</button>
                </>}
              </div>}
              {numberOfPages > 1 && <footer className="qb-pages">
                <span>{offset + 1}–{Math.min(offset + pageSize, results.length)} of {results.length}</span>
                <button className="qb-icon" aria-label="Previous page" disabled={currentPage === 1} onClick={() => changePage(currentPage - 1)}><ChevronLeft size={18}/></button>
                Page {currentPage} of {numberOfPages}
                <button className="qb-icon" aria-label="Next page" disabled={currentPage === numberOfPages} onClick={() => changePage(currentPage + 1)}><ChevronRight size={18}/></button>
              </footer>}
            </div>
          </section>
        </>}
      </main>
      {answer && <QuestionAnswer key={answer.id} question={answer} close={closeAnswer} practice={practice}
        toggle={() => toggle(answer.id)} saved={bookmarks.includes(answer.id)}
        prev={answerIndex > 0 ? () => setAnswer(results[answerIndex - 1]) : undefined}
        next={answerIndex >= 0 && answerIndex + 1 < results.length ? () => setAnswer(results[answerIndex + 1]) : undefined}/>}
    </div>
  );
}
