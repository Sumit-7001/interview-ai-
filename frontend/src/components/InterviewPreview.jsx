import { memo, useEffect, useRef, useState } from 'react';
import { ArrowRight, AudioLines, ChevronLeft, ChevronRight, Lightbulb, Maximize2, Mic, Play, Video, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import candidate from '../assets/candidate.webp';
import orb from '../assets/voice-orb.svg';
import { useAuth } from '../context/AuthContext';

const questions = [
  {
    prompt: 'Tell me about a challenging project you worked on.',
    tip: 'Choose one specific problem. Explain what you owned, the trade-off you made and how you measured success.',
    example: 'Our checkout page took seven seconds to load. I traced the delay to three requests that ran one after another. I changed them to run in parallel and added a timeout for recommendations. Checkout now loads in two seconds, even when that service is slow.',
  },
  {
    prompt: 'How did you test your solution before releasing it?',
    tip: 'Describe a failure you anticipated and the evidence you looked for before releasing the change.',
    example: 'I simulated a slow recommendations service and checked that shoppers could still pay. Then we rolled the change out to a small group and compared load times and payment errors with the original version.',
  },
  {
    prompt: 'What would you do differently next time?',
    tip: 'Name one lesson and a concrete change you would make on the next project.',
    example: 'We only noticed the slowdown after customers reported it. Next time I would track checkout latency from the first release and alert the team when it exceeds our target.',
  },
];

function Timer() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const id = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => clearInterval(id);
  }, []);
  const pad = n => String(n).padStart(2, '0');
  return <span className="room-clock" role="timer">{pad(Math.floor(seconds / 60))}:{pad(seconds % 60)}</span>;
}

export const Voice = memo(function Voice() {
  return (
    <div className="voice" aria-hidden="true">
      <svg viewBox="0 0 440 110" preserveAspectRatio="none" fill="none" stroke="#5081ff" strokeWidth=".8">
        {Array.from({ length: 22 }, (_, i) => (
          <path key={i} opacity=".23" d={`M-5 ${52+i/2} C45 ${88-i*3} 73 ${-23+i*6} 130 55 S214 ${118-i*5} 265 55 S340 ${-26+i*7} 390 55 Q420 ${81-2*i} 445 51`} />
        ))}
      </svg>
      <img src={orb} alt="" />
    </div>
  );
});

function InterviewRoom({ onExpand, onClose }) {
  return (
    <>
      <div className="room-bar">
        <Video size={21} strokeWidth={2.1} />
        <strong>Mock interview</strong>
        <span className="room-role">Software Engineer</span>
        <Timer />
        <button onClick={onClose || onExpand} aria-label={onClose ? 'Close demo' : 'Expand demo'}>
          {onClose ? <X size={22}/> : <Maximize2 size={17} />}
        </button>
      </div>
      <div className="room-feeds">
        <div className="room-ai">
          <Voice />
          <span><AudioLines size={16} /> AI Interviewer</span>
        </div>
        <div className="room-person">
          <img src={candidate} alt="Sample candidate in a video interview" fetchPriority="high" />
          <span><Mic size={14} /> You</span>
        </div>
      </div>
    </>
  );
}

export default function InterviewPreview() {
  const { user } = useAuth();
  const modal = useRef(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const current = questions[index];
  const start = user ? '/interview/new' : '/register';
  const expand = () => {
    setExpanded(true);
    modal.current.showModal();
  };
  const change = (next) => {
    setIndex(next);
    setAnswer(false);
  };
  const prompt = (
    <div className="room-prompt" aria-live="polite">
      <div>
        <small>Question {index + 1} of {questions.length}</small>
        <p>{current.prompt}</p>
      </div>
      <div className="room-arrows">
        <button aria-label="Previous question" disabled={!index} onClick={() => change(index - 1)}><ChevronLeft size={18}/></button>
        <button aria-label="Next question" disabled={index === questions.length - 1} onClick={() => change(index + 1)}><ChevronRight size={18}/></button>
      </div>
    </div>
  );

  return (
    <>
      <div className="hero-actions">
        <Link to={start} className="action action-blue">{user ? 'Start interview' : 'Start practicing free'} <ArrowRight size={18} /></Link>
        <button className="action action-light" onClick={expand}><Play size={15} fill="currentColor"/> Try demo</button>
      </div>
      <section className="room-frame" aria-label="Mock interview preview">
        <div className="room">
          <InterviewRoom onExpand={expand}/>
          {prompt}
        </div>
      </section>
      <dialog className="room" ref={modal} aria-label="Interactive mock interview demo"
        onClose={() => { setAnswer(false); setExpanded(false); }}
        onClick={event => { if (event.target === modal.current) modal.current.close(); }}>
        {expanded && <div className="demo-content">
          <InterviewRoom onClose={() => modal.current.close()}/>
          {prompt}
          <div className="demo-guide">
            <p><Lightbulb size={19}/> {current.tip}</p>
            {answer && <blockquote>{current.example}</blockquote>}
            <div>
              <button className="action action-light" aria-expanded={answer} onClick={() => setAnswer(!answer)}>
                {answer ? 'Hide example' : 'Show example'}
              </button>
              {index < questions.length - 1
                ? <button className="action action-blue" onClick={() => change(index + 1)}>Next question <ArrowRight size={16}/></button>
                : <Link className="action action-blue" to={start}>Start practicing <ArrowRight size={16}/></Link>}
            </div>
            <small>Demo only. Your camera and microphone are off.</small>
          </div>
        </div>}
      </dialog>
    </>
  );
}
