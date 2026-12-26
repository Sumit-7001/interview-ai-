import { useState, useEffect } from 'react';
import { useParams, Link, Navigate } from 'react-router-dom';
import { 
  ArrowLeft, 
  Download, 
  CheckCircle2, 
  AlertTriangle, 
  Sparkles,
  ChevronDown, Clock3, CalendarDays, ListChecks, Target, ArrowRight,
  Mic,
  Eye,
  Activity,
  Smile
} from 'lucide-react';
import './ReportPage.css';
import Sidebar from '../components/Sidebar';
import { useAlert } from '../context/AlertContext';
import API from '../services/api';
import { 
  ResponsiveContainer,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar
} from 'recharts';

const ReportPage = () => {
  const { id } = useParams();
  return <SessionReport key={id} id={id} />;
};

function SessionReport({ id }) {
  const { toast } = useAlert();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    API.get('/api/interviews/' + id, { signal: controller.signal }).then(({ data }) => {
      if (!controller.signal.aborted) setReport(data);
    }).catch(error => {
      if (!controller.signal.aborted) setFailed(error.response?.status !== 404);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [id]);

  const handleDownloadPDF = async () => {
    setDownloading(true);
    toast.info("Preparing your PDF interview report export...", "Exporting PDF");
    try {
      const response = await API.get(`/api/reports/${id}/pdf`, {
        responseType: 'blob'
      });
      // Create local URL and trigger link download
      const blob = new Blob([response.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `InterviewAI_Report_${id.slice(0, 8)}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast.success("Interview report PDF downloaded successfully!", "Download Complete");
    } catch (err) {
      console.error("Failed to download PDF report:", err);
      toast.error("Error exporting PDF report. Please try again.", "Export Failed");
    } finally {
      setDownloading(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
          <span className="text-sm font-semibold text-gray-500">Compiling performance report...</span>
        </div>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-cream p-6">
        <div className="text-center max-w-sm glass-card p-8 border">
          <AlertTriangle size={32} className="text-red-500 mx-auto" />
          <h3 className="font-display font-bold text-lg text-midnight mt-3">{failed ? 'Couldn’t load report' : 'Report not found'}</h3>
          <p className="text-xs text-gray-500 mt-1">{failed ? <button className="underline" onClick={() => window.location.reload()}>Retry</button> : 'This interview does not exist or is unavailable.'}</p>
          <Link to="/dashboard" className="btn-primary mt-6 text-xs w-full">Return to Dashboard</Link>
        </div>
      </div>
    );
  }

  if (report.status === 'active') return <Navigate to={'/interview/' + id} replace />;

  // Prep Chart Data
  const breakdown = report.scores_breakdown || {};
  
  const radarData = [
    { subject: 'Technical', score: breakdown.technical_knowledge ?? breakdown.technical },
    { subject: 'Communication', score: breakdown.communication },
    { subject: 'Answer Quality', score: breakdown.answer_quality },
    { subject: 'Relevance', score: breakdown.semantic_relevance },
    { subject: 'Confidence', score: breakdown.confidence },
    { subject: 'Eye Contact', score: breakdown.eye_contact },
    { subject: 'Speech Clarity', score: breakdown.speech_quality ?? breakdown.speech_clarity },
  ].filter(item => item.score != null);

  const feedback = report.feedback || {};

  const answers = (report.questions || []).filter(q => q.answer_text != null);
  const estimated = feedback.estimated || answers.some(q => q.evaluation?.estimated);
  const date = report.completed_at || report.created_at;
  const duration = report.duration_seconds;
  const score = report.overall_score;
  const next = { role: report.role, level: report.experience_level, domain: report.company_domain, type: report.interview_type };

  return <div className="evaluation-shell">
    <Sidebar/>
    <main className="evaluation">
      <header>
        <div>
          <Link to="/history"><ArrowLeft size={15}/> Interview history</Link>
          <h1>Interview Evaluation</h1>
        </div>
        <div className="ev-actions">
          <button disabled={downloading} className="action" onClick={handleDownloadPDF}>
            <Download size={16}/>{downloading ? 'Exporting…' : 'Download PDF Report'}
          </button>
          <Link className="action action-blue" to="/interview/new" state={next}>Practice again <ArrowRight size={16}/></Link>
        </div>
      </header>

      <section className="ev-hero">
        <div className="ev-ring" style={{ '--score': (score ?? 0) + '%' }}>
          <div><strong>{score ?? '—'}</strong>{score != null ? 'out of 100' : 'Not scored'}</div>
        </div>
        <div>
          <span className="ev-label">Overall score</span>
          <h2>{report.role}</h2>
          <p>{[report.interview_type, report.experience_level && report.experience_level + ' level', report.company_domain].filter(Boolean).join(' · ')}</p>
          <div className="ev-meta">
            {date && <span><CalendarDays/>{new Date(date).toLocaleDateString(undefined,{dateStyle:'medium'})}</span>}
            {duration != null && <span><Clock3/>{Math.floor(duration/60)}m {duration%60}s</span>}
            <a href="#answers"><ListChecks/>{answers.length} {answers.length === 1 ? 'answer' : 'answers'}</a>
          </div>
        </div>
      </section>
      {estimated && <p className="ev-info"><AlertTriangle size={17}/><span><b>Includes practice estimates</b> · These reflect answer detail and structure. Technical accuracy wasn’t verified for estimated answers.</span></p>}

      <div className="ev-grid">
        <section className="ev-card ev-skills">
          <h2><Activity/> Skill breakdown</h2>
          {radarData.length >= 3 && <div className="ev-chart">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart outerRadius="65%" data={radarData}>
                <PolarGrid stroke="#dbe4fa"/>
                <PolarAngleAxis dataKey="subject" tick={{ fontSize:11, fill:'#465976' }}/>
                <PolarRadiusAxis domain={[0,100]} tick={false} axisLine={false}/>
                <Radar dataKey="score" stroke="#2555ee" strokeWidth={2} fill="#386bff" fillOpacity={.16} dot={{r:3, fill:'#2555ee'}} isAnimationActive={false}/>
              </RadarChart>
            </ResponsiveContainer>
          </div>}
          {!radarData.length && <p>No individual skill scores available.</p>}
          {radarData.map(({subject,score}) => <label key={subject}>{subject}<b>{score}/100</b>
            <progress max="100" value={score}/>
          </label>)}
        </section>
        <div className="ev-guidance">
          <Notes title="What you did well" icon={<CheckCircle2/>} items={feedback.what_went_well}/>
          <Notes title="Areas to focus on" icon={<Target/>} items={feedback.areas_to_improve}/>
          {typeof feedback.recommendations === 'string' && feedback.recommendations.trim() &&
            <section className="ev-card ev-plan"><h2><Sparkles/> Next steps</h2><p>{feedback.recommendations}</p></section>}
        </div>
      </div>

      <section className="ev-card ev-review" id="answers">
        <h2>Question review <span>{answers.length}</span></h2>
        {!answers.length && <p>No answers recorded.</p>}
        {answers.map((q,i) => <Answer key={q.id ?? i} q={q} index={i}/>)}
      </section>
    </main>
  </div>;
}

function Notes({ title, icon, items }) {
  const notes = Array.isArray(items) ? items.filter(item => typeof item === 'string' && item.trim()) : [];
  return <section className="ev-card">
    <h2>{icon}{title}</h2>
    {notes.length ? <ul>{notes.map((note,i) => <li key={i}>{note}</li>)}</ul> : <p>No feedback recorded for this section.</p>}
  </section>;
}

function Answer({ q, index }) {
  const ev = q.evaluation || {};
  const voice = q.voice_metrics || {};
  const expression = Object.entries(q.emotion_summary || {}).sort((a,b) => b[1]-a[1])[0]?.[0];
  const metrics = [
    [Eye,'Estimated eye contact',q.eye_contact_score != null ? Math.round(q.eye_contact_score)+'%' : null],
    [Smile,'Expression estimate',expression],
    [Mic,'Estimated speed',voice.speaking_speed != null ? voice.speaking_speed+' wpm' : null],
    [Activity,'Filler words',voice.filler_words_count],
    [CheckCircle2,'Accuracy',ev.correctness],
    [Target,ev.completeness != null ? 'Completeness' : 'Technical depth',ev.completeness ?? ev.technical_depth],
  ];
  return <details open={index === 0}>
    <summary>
      <span>Q{index+1}</span>{q.question_text}
      <b>{ev.score != null ? ev.score+' / 100' : 'Not scored'}</b><ChevronDown size={17}/>
    </summary>
    <div className="ev-detail">
      <h3>Your answer</h3>
      <p>{q.answer_text || 'No transcript available.'}</p>
      <div className="ev-meta">
        {metrics.map(([Icon,label,value]) => value != null && <span key={label}><Icon/>{label} <b>{value}</b></span>)}
      </div>
      <h3>{ev.estimated ? 'Practice estimate' : 'AI feedback'}</h3>
      <p>{ev.feedback || 'Feedback unavailable.'}</p>
    </div>
  </details>;
}

export default ReportPage;
