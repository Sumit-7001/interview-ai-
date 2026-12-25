import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, AudioLines, Check, Code2, FileText, MessagesSquare, Plus,
  ScanFace, ChartNoAxesCombined, BriefcaseBusiness, Target, Sparkles,
} from 'lucide-react';
import Navbar from '../components/Navbar';
import Footer from '../components/Footer';
import InterviewPreview from '../components/InterviewPreview';
import { useAuth } from '../context/AuthContext';
import './LandingPage.css';

const features = [
  [MessagesSquare, 'Adaptive questions', 'InterviewAI uses your answers to ask follow-up questions about the decisions you made.'],
  [AudioLines, 'Speaking feedback', 'Review your pace, pauses and filler words to find places where you could slow down or be more concise.'],
  [ScanFace, 'Camera feedback', 'See how often you looked toward the camera during your interview.'],
  [ChartNoAxesCombined, 'Personal reports', 'Review each answer, see where you can improve and download your report as a PDF.'],
];

const steps = [
  ['Choose a role', 'Set your experience level and interview format. Add a resume for questions about your own projects.'],
  ['Talk it through', 'Answer out loud, just as you would in a real interview. Expect follow-up questions as you go.'],
  ['Review your answers', 'Use your report to pick one area to work on. Try a new session and compare your progress.'],
];

const formats = [
  [Code2, 'Technical', 'How would you prevent a customer from being charged twice if a payment request times out?', 'Explain how you would detect duplicate requests, store their status and handle retries.'],
  [BriefcaseBusiness, 'HR & teamwork', 'Tell me about a time you had to push back on a deadline. How did you get the team on board?', 'Describe the constraint, the options you proposed and how you agreed on a new plan.'],
  [Target, 'Behavioral', 'Walk me through a time you made a mistake at work. What changed afterward?', 'Use the STAR method. Cover the situation, your task, the action you took and the result.'],
  [FileText, 'Resume-based', 'You mention improving response times on your resume. How did you measure that improvement?', 'Explain what was slow, your specific contribution and the before-and-after numbers.'],
];

const pricing = [
  {
    name: "Starter",
    price: "$0",
    period: "forever",
    features: [
      "3 full interviews per month",
      "Standard speech transcription",
      "Basic visual indicators",
      "Web browser panel access"
    ],
    cta: "Start Practice",
    isPopular: false
  },
  {
    name: "Professional",
    price: "$19",
    period: "month",
    features: [
      "Unlimited practice sessions",
      "Resume custom questions",
      "DeepFace emotion parsing",
      "Speaking rate & filler diagnostics",
      "PDF evaluation downloads"
    ],
    cta: "Upgrade to Pro",
    isPopular: true
  },
  {
    name: "Premium",
    price: "$39",
    period: "month",
    features: [
      "Everything in Professional",
      "Priority AI queue processing",
      "Deep CV landmark tracking",
      "Studying path planning engine",
      "1-on-1 performance sharing links"
    ],
    cta: "Go Premium",
    isPopular: false
  }
];

const faqs = [
  ['Practice', 'Can I try an interview without an account?', 'Yes. Choose Try demo to explore three sample questions, tips and example answers. You can also browse the question bank without signing in.'],
  ['Practice', 'What roles can I practice for?', 'Choose software engineering, frontend, backend or product management, or enter a custom role. You can set your experience level to entry, mid or senior.'],
  ['Practice', 'Do I need a resume?', 'Only for resume-based interviews. To practice discussing your projects, upload a PDF in the Resume section and choose the resume-based format.'],
  ['Voice & video', 'How can I improve my delivery?', 'Look for pauses, repeated filler words and changes in pace in your feedback. Try answering the same question again with a shorter opening and one specific example.'],
  ['Voice & video', 'Does the demo use my camera or microphone?', 'No. The demo uses a sample portrait. A full practice session will ask your browser for device permissions.'],
  ['Reports', 'Where can I find my feedback?', 'Open Interview history from the workspace and select a completed interview. The report shows your scores and feedback on individual answers.'],
  ['Reports', 'Can I save a copy of my report?', 'Yes. Open a completed interview report and use the download button to save a PDF.'],
];

function Formats() {
  const [selected, setSelected] = useState(0);
  const [, title, question, hint] = formats[selected];
  return (
    <section className="content-block formats" id="formats">
      <div>
        <h2>What do you want to practice?</h2>
        <div className="format-options">
          {formats.map(([Icon, label], i) => (
            <button key={label} aria-pressed={i === selected} onClick={() => setSelected(i)}>
              <Icon size={19}/>{label}<ArrowRight size={17}/>
            </button>
          ))}
        </div>
      </div>
      <div className="question-sample" aria-live="polite">
        <span>{title} question</span>
        <blockquote>{question}</blockquote>
        <p>{hint}</p>
        <Link to="/question-bank">Explore the question bank <ArrowRight size={17}/></Link>
      </div>
    </section>
  );
}

function FAQ() {
  const [category, setCategory] = useState('All');
  return (
    <section className="content-block faq" id="faq">
      <h2>Frequently asked questions</h2>
      <div className="faq-filters">
        {['All', ...new Set(faqs.map(([group]) => group))].map(group => (
          <button key={group} aria-pressed={category === group} onClick={() => setCategory(group)}>{group}</button>
        ))}
      </div>
      {faqs.filter(([group]) => category === 'All' || group === category).map(([, question, answer]) => (
        <details key={question}>
          <summary>{question} <Plus size={19}/></summary>
          <p>{answer}</p>
        </details>
      ))}
    </section>
  );
}

export default function LandingPage() {
  const { user } = useAuth();
  return (
    <div className="landing">
      <div className="sky">
        <Navbar/>
        <main className="hero">
          <div className="hero-tag"><Sparkles size={15} /> AI-powered mock interviews</div>
          <h1>Interview with <em>confidence.</em></h1>
          <p>Practice realistic interviews tailored to your role and resume. Get instant feedback on your answers, delivery and eye contact.</p>
          <InterviewPreview />
        </main>
      </div>

      <section className="content-block" id="features">
        <h2>Feedback you can use</h2>
        <div className="feature-list">
          {features.map(([Icon, title, copy]) => (
            <div key={title}>
              <Icon size={26}/>
              <h3>{title}</h3>
              <p>{copy}</p>
            </div>
          ))}
        </div>
      </section>
      <section className="steps" id="how-it-works">
        <div className="content-block">
          <h2>How it works</h2>
          <div>
            {steps.map(([title, copy], i) => (
              <div key={title}>
                <span>0{i + 1}</span>
                <h3>{title}</h3>
                <p>{copy}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
      <Formats />
      <section className="content-block" id="pricing">
        <h2>Choose your plan</h2>
        <div className="price-grid">
          {pricing.map(plan => (
            <article key={plan.name} data-popular={plan.isPopular}>
              <h3>{plan.name} {plan.isPopular && <span>Most popular</span>}</h3>
              <p><strong>{plan.price}</strong> {plan.period === 'month' ? '/ month' : 'forever'}</p>
              <ul>
                {plan.features.map(feature => <li key={feature}><Check size={17}/>{feature}</li>)}
              </ul>
              <Link to={user ? '/dashboard' : '/register'} className={plan.isPopular ? 'action action-blue' : 'action action-ink'}>
                {user ? 'Open dashboard' : plan.cta} <ArrowRight size={17}/>
              </Link>
            </article>
          ))}
        </div>
      </section>
      <FAQ />
      <Footer />
    </div>
  );
}
