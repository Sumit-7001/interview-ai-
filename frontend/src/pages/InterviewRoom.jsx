import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, ArrowRight, Clock3, Maximize2, Minimize2, Camera, CameraOff, ChevronDown, Keyboard,
  MessageCircleQuestion, LoaderCircle, Mic, Moon, RotateCcw, Square, Sun, Wifi, WifiOff,
} from 'lucide-react';
import { useAlert } from '../context/AlertContext';
import useInterviewSession, { readDraft, saveDraft } from '../lib/useInterviewSession';
import useAnswerRecorder, { SILENCE_MS } from '../lib/useAnswerRecorder';
import Brand from '../components/Brand';
import CameraPanel from '../components/CameraPanel';
import InterviewerVoice from '../components/InterviewerVoice';
import FluidOrb from '../components/FluidOrb';
import '../components/InterviewSetup.css';
import './InterviewRoom.css';

const states = {
  loading: 'Loading your interview…', connecting: 'Connecting to your interviewer…',
  syncing: 'Checking your progress…', submitting: 'Reviewing your answer…', finishing: 'Preparing your report…',
};

function Feedback({ history }) {
  if (!history.length) return null;
  return <section className="live-log">
    <h2>Answer feedback <span>{history.length}</span></h2>
    {[...history].reverse().map(q => {
      const evaluation = q.evaluation || {};
      return <details key={q.id}>
        <summary>Question {q.id}
          {evaluation.score != null && <strong>{evaluation.estimated ? 'Estimate · ' : ''}{Math.round(evaluation.score)} / 100</strong>}
          <ChevronDown size={16}/>
        </summary>
        <h3>{q.question_text}</h3>
        <p>{q.answer_text}</p>
        {typeof evaluation.feedback === 'string' && evaluation.feedback && <p className="live-note">{evaluation.feedback}</p>}
        {[['Strengths', evaluation.strengths], ['To improve', evaluation.improvements]].map(([label, items]) =>
          Array.isArray(items) && items.length > 0 && <div key={label}>
            <h3>{label}</h3><ul>{items.filter(text => typeof text === 'string').map((text, i) => <li key={i}>{text}</li>)}</ul>
          </div>)}
      </details>;
    })}
  </section>;
}

function Duration({ start, end }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    if (!start || end) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [start, end]);
  const seconds = Math.max(0, Math.floor(((end ? Date.parse(end) : now) - Date.parse(start)) / 1000));
  if (!Number.isFinite(seconds)) return null;
  const units = [Math.floor(seconds / 60) % 60, seconds % 60];
  if (seconds >= 3600) units.unshift(Math.floor(seconds / 3600));
  return <span role="timer" className="live-duration" aria-label="Interview duration">
    <Clock3 size={16}/>{units.map(n => String(n).padStart(2, '0')).join(':')}
  </span>;
}

function Prompt({ text }) {
  const parts = text.split(/(`[^`\n]+`|!==?|===?|\b\w+\(\))/g);
  return <div className="live-prompt">
    <h2 id="interview-question" aria-live="polite" data-long={text.length > 220}>
      {parts.map((part,i) => i % 2 ? <code key={i}>{part.replaceAll('`','')}</code> : part)}
    </h2>
  </div>;
}

function Stage({ recorder, speaking, playback, sending, video, setVideo, complete }) {
  const [expanded, setExpanded] = useState(false);
  const mode = recorder.recording ? 'listening' : sending || recorder.phase === 'processing' ? 'thinking' : speaking ? 'speaking' : 'ready';
  const label = { listening:'Listening…', speaking:'AI is speaking…', thinking:'Thinking…', ready: complete ? 'Interview complete' : 'Ready when you are' };
  function toggle() {
    setExpanded(false);
    setVideo(!video);
  }
  const zoom = expanded ? 'Minimize camera' : 'Expand camera';
  return <aside className="live-stage" data-mode={mode} data-camera={video}>
    <div className="orb-space">
      <FluidOrb level={recorder.level} playback={playback} speaking={speaking} thinking={mode === 'thinking'}/>
    </div>
    <h2>AI Interviewer</h2>
    <p role="status">{label[mode]}</p>
    <button className="camera-toggle" role="switch" aria-label="Camera" aria-checked={video}
      title="Camera feedback runs only during voice recording" disabled={sending && !video} onClick={toggle}>
      {video ? <CameraOff size={16}/> : <Camera size={16}/>}{video ? 'Turn off camera' : 'Turn on camera'}
    </button>
    {video && <div className="self-view" data-expanded={expanded} onKeyDown={e => { if (e.key === 'Escape') setExpanded(false); }}>
      <CameraPanel recording={recorder.recording} samples={recorder.samples}/>
      <div className="preview-tools">
        <button title={zoom} aria-label={zoom} onClick={() => setExpanded(!expanded)}>{expanded ? <Minimize2 size={16}/> : <Maximize2 size={16}/>}</button>
        <button title="Close camera" aria-label="Close camera" onClick={toggle}><CameraOff size={16}/></button>
      </div>
    </div>}
  </aside>;
}

function ReviewClip({ recorder, disabled, submit }) {
  const audio = useRef(null);
  const { clip, cancel, transcript, setTranscript } = recorder;
  useEffect(() => {
    const player = audio.current;
    const src = URL.createObjectURL(clip.audio);
    player.src = src;
    return () => { player.pause(); URL.revokeObjectURL(src); };
  }, [clip]);
  return <form className="live-review" onSubmit={e => {
    e.preventDefault();
    audio.current.pause();
    submit({ ...clip, text: transcript.trim() });
  }}>
    <audio ref={audio} controls aria-label="Review your answer"/>
    <label>Transcript <small>Optional</small>
      <textarea maxLength={20000} rows={2} value={transcript} onChange={e => setTranscript(e.target.value)} disabled={disabled}
        placeholder="You can add a transcript or submit the recording as it is."/>
    </label>
    <footer>
      <button type="button" disabled={disabled} onClick={cancel}><RotateCcw size={15}/> Discard</button>
      <button type="submit" disabled={disabled} className="action action-blue">Submit answer <ArrowRight size={16}/></button>
    </footer>
  </form>;
}

function Answer({ conversation, begin, pause, typing, changeMode, recorder, submit, disabled, draft, setDraft }) {
  const { seconds, transcript, clip, recording, phase, error, stop } = recorder;
  const time = n => String(n).padStart(2, '0');
  const waiting = phase !== 'idle';
  const pauseSeconds = SILENCE_MS / 1000;
  return <section className="live-answer">
    <header>
      <h2>Your answer</h2>
      <div className="live-modes" role="group" aria-label="Answer mode">
        <button disabled={disabled || waiting} aria-pressed={!typing} onClick={() => changeMode(false)}><Mic size={16}/>Voice</button>
        <button disabled={disabled || waiting} aria-pressed={typing} onClick={() => changeMode(true)}><Keyboard size={17}/>Text</button>
      </div>
    </header>
    {error && <p role="alert" className="setup-error">{error}</p>}
    {typing && clip && <p className="live-hint">Submitting text will replace your recording. Select Voice to review it.</p>}
    {!typing && draft.trim() && <p className="live-hint">Submitting a recording will replace your text draft.</p>}
    {typing ? <form onSubmit={e => { e.preventDefault(); if (draft.trim()) submit({ text: draft.trim() }); }}>
      <textarea maxLength={20000} aria-label="Your answer" placeholder="Type your answer here..." rows={4} value={draft}
        disabled={disabled} onChange={e => setDraft(e.target.value)}/>
      <footer><span>{draft.length.toLocaleString()} / 20,000</span>
        <button type="submit" className="action action-blue" disabled={disabled || !draft.trim()}>Submit answer <ArrowRight size={16}/></button>
      </footer>
    </form> : clip ? <ReviewClip recorder={recorder} submit={submit} disabled={disabled}/> : <div className="live-record" data-listening={recording}>
      {phase === 'requesting' ? <><p>Allow microphone access to record.</p><button onClick={pause}>Cancel</button></>
        : phase === 'processing' ? <p role="status">Preparing recording…</p>
        : recording ? <>
          <strong role="timer"><i/>{time(Math.floor(seconds / 60))}:{time(seconds % 60)}</strong>
          <p className="live-transcript" aria-live="polite" ref={node => { if (node) node.scrollTop = node.scrollHeight; }}>
            {transcript || (recorder.captions ? 'Listening…' : 'Live captions unavailable. Your recording will be transcribed after you speak.')}
          </p>
          <p className="turn-status" role="status">{recorder.pausing ? 'Sending soon… Keep talking to continue.' : `Listening · Pause for ${pauseSeconds} seconds to send`}</p>
          <div className="turn-controls">
            <button className="action stop-recording" onClick={pause}><Square size={14} fill="currentColor"/>Stop recording</button>
            <button className="action action-blue" onClick={() => stop(true)}>Send now</button>
          </div>
        </> : <>
          {conversation ? <>
            <button className="action action-blue" onClick={pause}>Pause conversation</button>
            <p>The mic opens when the interviewer finishes.</p>
          </> : <>
            <button className="action action-blue" disabled={disabled} onClick={begin}><Mic size={18}/>Start conversation</button>
            <p>Pause for {pauseSeconds} seconds to send your answer automatically.</p>
          </>}
        </>}
    </div>}
  </section>;
}

function Room({ id }) {
  const { state } = useLocation();
  const { confirm } = useAlert();
  const navigate = useNavigate();
  const { session, phase, error, live, question, history, submit, finish, retry } = useInterviewSession(id);
  const [typing, setTyping] = useState(() => {
    let mode;
    try { mode = sessionStorage.getItem('interview-mode-' + id); } catch { /* Use navigation state. */ }
    return mode ? mode === 'text' : !!state?.typing;
  });
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('interview-theme');
    return saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
  });
  const playback = useRef(null);
  const [speaking, setSpeaking] = useState(false);
  const [draft, updateDraft] = useState('');
  const [video, setVideo] = useState(false);
  const [conversation, setConversation] = useState(false);
  const voice = useRef(null);
  const armed = useRef(false);
  const listenTimer = useRef(null);
  function disarm() {
    clearTimeout(listenTimer.current);
    armed.current = false;
    setConversation(false);
  }
  const recorder = useAnswerRecorder(() => { disarm(); setTyping(true); });
  function pause() {
    disarm();
    if (recorder.recording) recorder.stop();
    else if (recorder.phase === 'requesting') recorder.cancel();
  }
  function listen() {
    if (!armed.current || document.hidden || document.querySelector('dialog[open]')) return disarm();
    recorder.start(payload => {
      if (!armed.current || document.hidden || document.querySelector('dialog[open]')) return disarm();
      submit(payload);
    }, question?.id);
  }
  function afterQuestion() {
    if (!armed.current) return;
    clearTimeout(listenTimer.current);
    listenTimer.current = setTimeout(listen, 350);
  }
  function begin() {
    armed.current = true;
    setConversation(true);
    if (!speaking && !voice.current?.readIfNeeded()) listen();
  }
  useEffect(() => {
    const hide = () => {
      if (document.hidden && armed.current) pause();
    };
    document.addEventListener('visibilitychange', hide);
    return () => document.removeEventListener('visibilitychange', hide);
  });
  useEffect(() => () => { clearTimeout(listenTimer.current); armed.current = false; }, []);
  useEffect(() => {
    if (!armed.current) return;
    if (error || recorder.error || (recorder.clip && phase === 'ready' && recorder.clip.questionId === question?.id)) {
      disarm();
    }
  }, [error, recorder.error, recorder.clip, phase, question?.id]);
  const resetRecorder = recorder.cancel;
  const previous = useRef(null);
  const busy = phase !== 'ready';
  const capturing = recorder.phase !== 'idle';
  const number = question?.id;
  const complete = !question && !busy && history.length > 0;
  const unsent = !!(recorder.clip || draft.trim() || capturing);
  const sending = ['submitting', 'finishing', 'syncing'].includes(phase);
  function setDraft(value) {
    updateDraft(value);
    saveDraft(id, number, value);
  }
  function changeMode(text) {
    if (text) disarm();
    if (text && !draft.trim() && recorder.clip && recorder.transcript) setDraft(recorder.transcript);
    setTyping(text);
  }
  const total = session?.max_questions;
  const topic = typeof session?.current_topic === 'string' ? session.current_topic : '';
  const round = session?.interview_type === 'Mixed' && number ? ['Technical', 'Behavioral', 'HR'][(number - 1) % 3] : null;
  const showTopic = topic && topic !== round && !question?.question_text?.toLowerCase().includes(topic.toLowerCase());
  const finalQuestion = question?.is_last || (total > 0 && number === total);

  useEffect(() => {
    try { sessionStorage.setItem('interview-mode-' + id, typing ? 'text' : 'voice'); }
    catch { /* Keep the mode in memory. */ }
  }, [id, typing]);

  useEffect(() => {
    if (!unsent && !sending) return;
    function warn(event) { event.preventDefault(); event.returnValue = true; }
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [unsent, sending]);

  useLayoutEffect(() => {
    if ((!number && !complete) || number === previous.current) return;
    previous.current = number;
    updateDraft(number ? readDraft(id, number) : '');
    resetRecorder();
    window.scrollTo(0, 0);
  }, [id, number, complete, resetRecorder]);

  async function leave(final, destination = '/dashboard') {
    if (sending) return;
    pause();
    if ((unsent || final) && !await confirm({
      icon: final ? 'finish' : 'exit',
      title: final ? 'Finish interview?' : 'Leave interview?',
      message: (final ? 'Create your report from ' + history.length + ' submitted answer' + (history.length === 1 ? '?' : 's?')
        : 'Your submitted answers are saved. You can continue from your dashboard.') + (unsent ? ' Your unsent answer will be lost.' : ''),
      confirmText: final ? 'View report' : 'Leave interview', cancelText: 'Keep practicing', type: 'info',
    })) return;
    if (final) finish();
    else {
      saveDraft(id);
      navigate(destination);
    }
  }

  if (!session) return <div className="live-shell live-loading" role="status">
    {phase === 'failed' ? <>
      <h1>Couldn’t load this interview</h1><p>{error}</p>
      <button className="action action-blue" onClick={retry}>Try again</button>
      <Link to="/dashboard">Back to dashboard</Link>
    </> : <><LoaderCircle className="animate-spin"/>{states.loading}</>}
  </div>;

  return <div className="live-shell" data-theme={dark ? 'dark' : 'light'}>
    <header className="live-top">
      <Brand onClick={event => { event.preventDefault(); leave(false, '/'); }}/>
      <span className="live-connection" data-online={live}>
        {live ? <Wifi size={15}/> : <WifiOff size={15}/>}
        {live ? 'Live AI' : phase === 'connecting' ? 'Connecting' : 'Standard mode'}
      </span>
      <Duration start={session.created_at} end={session.completed_at}/>
      <button title={dark ? 'Switch to light mode' : 'Switch to dark mode'} className="live-theme" onClick={() => {
        localStorage.setItem('interview-theme', dark ? 'light' : 'dark');
        setDark(!dark);
      }} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}>{dark ? <Sun size={17}/> : <Moon size={17}/>}</button>
      <button className="live-exit" disabled={sending} onClick={() => leave(false)}><ArrowLeft size={16}/> Exit room</button>
      <button className="action action-blue" onClick={() => leave(true)} disabled={busy || capturing || !history.length}
        title={history.length ? 'Get your interview report' : 'Submit at least one answer to finish'}>Finish interview</button>
    </header>
    <main className="live-main">
      <header>
        <div><h1>{session.role}</h1><p>{[session.interview_type, session.experience_level + ' level', session.company_domain].filter(Boolean).join(' · ')}</p></div>
        <div className="live-progress">
          <span>{history.length}{total > 0 ? ' of ' + total : ''} answered</span>
          {total > 0 && <div className="live-steps" role="progressbar" aria-label="Answers submitted" aria-valuenow={history.length} aria-valuemin={0} aria-valuemax={total}>
            {Array.from({ length:total }, (_,i) => <i key={i} data-done={i < history.length} data-current={i + 1 === number}/>)}
          </div>}
        </div>
      </header>
      <div className="live-layout">
        <Stage recorder={recorder} speaking={speaking} playback={playback} sending={sending} video={video} setVideo={setVideo} complete={complete}/>
        <article className="live-interview">
          <section className="live-question">
            <header>
              <strong><MessageCircleQuestion size={18}/>{question ? (total ? `Question ${number} of ${total}` : finalQuestion ? 'Final question' : 'Question ' + number) : 'Interview'}</strong>
              {question && session.difficulty && <span className="live-level" data-level={session.difficulty}>{session.difficulty}</span>}
              <InterviewerVoice playback={playback} ref={voice} voiceUrl={session.elevenlabs_enabled && number ? "/api/interviews/" + id + "/voice/" + number : null} question={question?.question_text} disabled={busy || capturing || !!recorder.clip} quiet={typing}
                conversation={conversation} speaking={speaking} onSpeaking={setSpeaking} onFinished={afterQuestion} onInterrupt={disarm}/>
            </header>
            {question && <p className="live-topic">{[round, showTopic && topic].filter(Boolean).join(' · ') || session.interview_type}</p>}
            <Prompt key={number ?? phase} text={question?.question_text || (complete ? 'You’ve answered every question.' : states[phase] || 'Check your saved progress.')}/>
            {complete && <button className="action action-blue" onClick={() => leave(true)}>Finish &amp; view report <ArrowRight size={16}/></button>}
          </section>
          {error && <p className="setup-error" role="alert">{error}</p>}
          {phase === 'failed' && <button className="action action-blue" onClick={retry}>Try again</button>}
          {busy && phase !== 'failed' && question && <p className="live-status" role="status"><LoaderCircle size={17} className="animate-spin"/>{states[phase]}</p>}
          {question && !(sending && recorder.clip) && <Answer conversation={conversation} begin={begin} pause={pause} typing={typing} changeMode={changeMode} recorder={recorder} submit={submit}
            draft={draft} setDraft={setDraft} disabled={busy}/>}
        </article>
        <Feedback history={history}/>
      </div>
    </main>
  </div>;
}

export default function InterviewRoom() {
  const { id } = useParams();
  return <Room key={id} id={id}/>;
}
