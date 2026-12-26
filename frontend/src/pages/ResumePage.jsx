import { Link, useLocation } from 'react-router-dom';
import { roles } from '../data/jobRoles';
import { useState, useEffect } from 'react';
import { FileText, UploadCloud, Trash2, CheckCircle, X, Target, Lightbulb, ArrowRight, Briefcase, ScanLine, Sparkles, Search, ChevronDown } from 'lucide-react';
import './ResumePage.css';
import Sidebar from '../components/Sidebar';
import { useAlert } from '../context/AlertContext';
import API from '../services/api';

const ResumePage = () => {
  const { toast, confirm } = useAlert();
  const [resume, setResume] = useState(null);
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState('');

  const { state } = useLocation();
  const [role, setRole] = useState(roles[0]);
  const [working, setWorking] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const busy = working || uploading;
  const setup = state?.setup;

  useEffect(() => {
    const controller = new AbortController();
    API.get('/api/resume', { signal: controller.signal }).then(({ data }) => {
      if (controller.signal.aborted) return;
      setResume(data);
      const target = setup?.role === 'Other' ? setup.customRole?.trim() : setup?.role;
      setRole(target || data?.ats_role || roles[0]);
    }).catch(() => {
      if (!controller.signal.aborted) setLoadError(true);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [setup]);

  async function scoreResume() {
    if (busy) return;
    setError('');
    setWorking(true);
    try {
      const { data } = await API.post('/api/resume/analyze-ats', null, { params: { role } });
      setResume(previous => ({
        ...previous, ats_role: role, ats_score: data.score, ats_summary: data.summary,
        ats_matched_keywords: data.matched_keywords, ats_missing_keywords: data.missing_keywords,
        ats_suggestions: data.suggestions, ats_section_scores: data.section_scores,
      }));
      toast.success('Score updated for ' + role + '.');
    } catch (error) {
      setError(error.response?.data?.detail || 'Could not update score. Try again.');
    } finally {
      setWorking(false);
    }
  }

  function choose(files) {
    if (busy || !files.length) return;
    const selected = files[0];
    setFile(null);
    if (files.length !== 1) return setError('Choose one resume at a time.');
    if (!/\.(pdf|docx|txt)$/i.test(selected.name)) return setError('Choose a PDF, DOCX or TXT file.');
    if (!selected.size || selected.size > 5 * 1024 * 1024) return setError('Choose a non-empty file up to 5 MB.');
    setError('');
    setFile(selected);
  }

  async function upload() {
    if (busy || !file) return;
    const form = new FormData();
    form.append('file', file);
    setError('');
    setUploading(true);
    try {
      const { data } = await API.post('/api/resume/upload', form, { params: { role } });
      setResume(data);
      setProfile(false);
      setFile(null);
      toast.success('Your resume is ready for practice.', 'Resume saved');
    } catch (err) {
      setError(err.response?.data?.detail || 'Upload failed. Please try again.');
    } finally {
      setUploading(false);
    }
  }

  const handleDelete = async () => {
    const confirmed = await confirm({
      title: 'Delete Resume Profile?',
      message: 'This will remove your indexed skills, ATS score, and project context. You can re-upload anytime.',
      confirmText: 'Delete Resume',
      cancelText: 'Keep Resume',
      type: 'danger'
    });
    if (!confirmed || busy) return;
    setError('');
    setWorking(true);

    try {
      await API.delete('/api/resume');
      setResume(null);
      setProfile(false);
      toast.success('Resume removed from your profile.');
    } catch {
      setError('Could not delete your resume. Try again.');
    } finally {
      setWorking(false);
    }
  };

  if (loadError) return (
    <main className="min-h-screen grid place-content-center gap-4 bg-cream">
      <p role="alert">Couldn’t load your resume.</p>
      <button className="action action-blue" onClick={() => window.location.reload()}>Retry</button>
      <Link to="/dashboard">Back to dashboard</Link>
    </main>
  );

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
          <span className="text-sm font-semibold text-gray-500">Loading Resume Profile...</span>
        </div>
      </div>
    );
  }

  const scored = resume?.ats_score != null;
  const changed = scored && role !== resume.ats_role;
  const projects = resume?.resume_context?.projects || [];
  const savedRole = setup?.role === 'Other' ? setup.customRole?.trim() : setup?.role;
  const options = [...new Set([...roles, savedRole, resume?.ats_role, role].filter(Boolean))];

  return <div className="cv-shell">
    <Sidebar/>
    <main className="cv">
      <header className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div>
          <h1>My resume</h1>
          <p>Tailor your resume and practice for your next interview.</p>
        </div>
        {resume && !busy && !file && <Link className="action action-blue" to="/interview/new"
          state={{ ...setup, role, type: 'Resume-Based' }}>
          {setup ? 'Continue setup' : 'Practice with resume'} <ArrowRight size={17}/>
        </Link>}
      </header>
      <div className="cv-grid" data-saved={!!resume}>
        <aside className="cv-card self-start grid gap-5" aria-busy={busy}>
          <h2><FileText/> Resume file</h2>
          {resume && <div className="flex items-center gap-3">
            <CheckCircle className="text-emerald-600 shrink-0" size={20}/>
            <div className="flex-1 min-w-0"><strong>{resume.filename}</strong>
              <p>Saved {new Date(resume.uploaded_at).toLocaleDateString(undefined, { dateStyle: 'medium' })}</p>
            </div>
            <button className="cv-delete" disabled={busy || !!file} onClick={handleDelete} aria-label="Delete resume"><Trash2 size={18}/></button>
          </div>}
          {file ? <div className="cv-drop">
            <FileText size={30}/><strong>{file.name}</strong>
            <p>{Math.ceil(file.size / 1024)} KB</p>
            <button disabled={busy} onClick={() => { setFile(null); setError(''); }}><X size={15}/> Remove file</button>
            {resume && <p>Uploading replaces your saved resume and its score.</p>}
          </div> : <label className="cv-drop" data-compact={!!resume} data-drag={dragging}
            onDragOver={e => { e.preventDefault(); setDragging(!busy); }}
            onDragLeave={() => setDragging(false)}
            onDrop={e => { e.preventDefault(); setDragging(false); choose(e.dataTransfer.files); }}>
            <input className="sr-only" disabled={busy} type="file" accept=".pdf,.docx,.txt"
              onChange={e => { choose(e.target.files); e.target.value = ''; }}/>
            <UploadCloud size={30}/>
            <strong>{resume ? 'Replace resume' : 'Drop your resume here'}</strong>
            <span>Browse files</span><p>PDF, DOCX or TXT · Max 5 MB</p>
          </label>}
          <label className="grid gap-2 font-semibold">Target role
            <span className="cv-select"><select value={role} disabled={busy} onChange={e => { setRole(e.target.value); setError(''); }}>
              {options.map(title => <option key={title}>{title}</option>)}
            </select><ChevronDown size={16}/></span>
          </label>
          {error && <p className="setup-error" role="alert">{error}</p>}
          {file || !resume ? <button className="action action-blue" disabled={busy || !file} onClick={upload}>
            <ScanLine size={18}/>{uploading ? 'Analyzing resume…' : 'Upload & analyze'}
          </button> : <button className="action action-ink" disabled={busy} onClick={scoreResume}>
            <Target size={17}/>{working ? 'Please wait…' : scored ? 'Update score' : 'Calculate score'}
          </button>}
        </aside>
        {!resume ? <section className="cv-card cv-empty">
          <div className="cv-art" aria-hidden="true">
            <div className="cv-paper"><i/><i/><i/><i/><i/><i/><i/></div>
            <span><CheckCircle size={18}/> Skills</span>
            <span><Sparkles size={17}/> Experience</span>
            <Search className="cv-lens" size={90} strokeWidth={2.7}/>
          </div>
          <h2>How well does your resume fit?</h2>
          <p>Upload your resume to see which skills match your target role and where you can improve.</p>
          <div className="cv-benefits">
            <span><Target/>ATS score</span><span><ScanLine/>Keyword match</span><span><Sparkles/>Practice questions</span>
          </div>
        </section> : <div className="grid gap-5 min-w-0">
          <section className="cv-card cv-result">
            <h2><Target/> ATS match {scored && <span className="cv-grade" data-high={resume.ats_score >= 80}>{resume.ats_score >= 80 ? 'Excellent' : resume.ats_score >= 60 ? 'Good' : 'Needs improvement'}</span>}</h2>
            {scored ? <>
              <div className="cv-score">
                <div className="cv-ring" style={{ '--score': resume.ats_score + '%' }}>
                  <strong>{resume.ats_score}<small> / 100</small></strong>
                </div>
                <div className="grid gap-3 flex-1">
                  <h3>{resume.ats_role || 'Saved score'}</h3>
                  {Object.entries(resume.ats_section_scores || {}).map(([key, value]) =>
                    <label className="capitalize" key={key}>{key.replaceAll('_', ' ')} <b className="float-right">{value}%</b>
                      <progress value={value} max="100"/>
                    </label>)}
                </div>
              </div>
              {changed && <strong role="status">Update the score to see results for {role}.</strong>}
              <p>{resume.ats_summary}</p>
            </> : <p>No score yet. You can still practice with this resume.</p>}
          </section>
          <div className="cv-switch" role="group" aria-label="Resume details">
            <button aria-pressed={!profile} onClick={() => setProfile(false)}><ScanLine size={17}/> Analysis</button>
            <button aria-pressed={profile} onClick={() => setProfile(true)}><Briefcase size={17}/> Interview profile</button>
          </div>
          {!profile ? <>
          {!scored && <p>Calculate your score to unlock keyword analysis and suggestions.</p>}
          {!!resume.ats_suggestions?.length && <section className="cv-card">
            <h2><Lightbulb/> Ways to improve</h2>
            <ol>{resume.ats_suggestions.map((tip,i) => <li key={i}>{tip}</li>)}</ol>
          </section>}
          {scored && <section className="cv-card">
            <h2><ScanLine/> Keyword match</h2>
            <Tags label="Found" items={resume.ats_matched_keywords} tone="green"/>
            <Tags label="Missing" items={resume.ats_missing_keywords} tone="amber"/>
          </section>}
          </> : <section className="cv-card">
            <h2><Briefcase/> Interview profile</h2>
            <Tags label="Skills" items={resume.skills}/>
            {projects.length > 0 && <h3>Projects</h3>}
            {projects.map((project,i) => <p key={i}><strong>{project.name}</strong> {project.description}</p>)}
            {['experience','education'].map(key => <div key={key}>
              <h3 className="capitalize">{key}</h3>
              {resume[key]?.length ? resume[key].map((item,i) => <p key={i}>{item.description}</p>) : <p>No entries detected.</p>}
            </div>)}
          </section>}
        </div>}
      </div>
    </main>
  </div>;
};

function Tags({ label, items, tone }) {
  return <div className="cv-tags" data-tone={tone}>
    <h3>{label} ({items?.length || 0})</h3>
    {items?.map(item => <span key={item}>{item}</span>)}
  </div>;
}

export default ResumePage;
