import { useEffect, useEffectEvent, useRef, useState } from 'react';
import { RotateCcw, Settings2, Square, Volume2, VolumeX, X } from 'lucide-react';
import { getSoftGeminiVoice, speakText, stopSpeech } from '../lib/interviewAudio';

export default function InterviewerVoice({ question, disabled, quiet, speaking, onSpeaking }) {
  const active = useRef(null);
  const lastRead = useRef(null);
  const [notice, setNotice] = useState('');
  const dialog = useRef(null);
  const [preference, setPreference] = useState(null);
  const enabled = preference ?? !quiet;
  const [voice, setVoice] = useState(() => localStorage.getItem('ai_selected_voice') || '');
  const [rate, setRate] = useState(() => Number(localStorage.getItem('ai_voice_rate')) || .92);
  const [pitch, setPitch] = useState(() => Number(localStorage.getItem('ai_voice_pitch')) || 1);
  const [voices, setVoices] = useState([]);
  const synth = window.speechSynthesis;

  useEffect(() => {
    if (!synth) return;
    function refresh() {
      const list = synth.getVoices();
      setVoices([...list].sort((a,b) => Number(b.lang.startsWith('en')) - Number(a.lang.startsWith('en'))));
      setVoice(old => old || getSoftGeminiVoice()?.name || '');
    }
    refresh();
    synth.addEventListener?.('voiceschanged', refresh);
    return () => synth.removeEventListener?.('voiceschanged', refresh);
  }, [synth]);

  function stop() {
    active.current = null;
    onSpeaking(false);
    stopSpeech();
  }
  function play() {
    stop();
    lastRead.current = question;
    setNotice('');
    const utterance = speakText(question, { voiceName: voice, rate, pitch });
    if (!utterance) {
      setNotice('Voice unavailable. You can still read the question.');
      return;
    }
    active.current = utterance;
    utterance.addEventListener('start', () => {
      if (active.current === utterance) onSpeaking(true);
    });
    const finish = event => {
      if (active.current !== utterance) return;
      active.current = null;
      onSpeaking(false);
      if (event.error && !['interrupted', 'canceled'].includes(event.error)) {
        setNotice('Audio paused. Select replay to try again.');
      }
    };
    utterance.addEventListener('error', finish);
    utterance.addEventListener('end', finish);
  }

  const read = useEffectEvent(play);
  useEffect(() => {
    if (!question || !enabled) lastRead.current = null;
    if (!synth || !question || !enabled || disabled || lastRead.current === question) return;
    const timer = setTimeout(() => {
      if (!active.current && lastRead.current !== question) read();
    }, 80);
    return () => clearTimeout(timer);
  }, [question, enabled, synth, disabled]);

  useEffect(() => () => {
    active.current = null;
    onSpeaking(false);
    stopSpeech();
  }, [question, disabled, enabled, onSpeaking]);

  if (!synth) return null;
  function save(name, speed, tone) {
    setVoice(name);
    setRate(speed);
    setPitch(tone);
    localStorage.setItem('ai_selected_voice', name);
    localStorage.setItem('ai_voice_rate', String(speed));
    localStorage.setItem('ai_voice_pitch', String(tone));
  }
  return (
    <div className="live-voice">
      <button disabled={disabled || !question} onClick={speaking ? stop : play}
        title={speaking ? 'Stop reading' : 'Replay question'} aria-label={speaking ? 'Stop reading' : 'Replay question'}>
        {speaking ? <Square size={13} fill="currentColor"/> : <RotateCcw size={17}/>}</button>
      <button disabled={disabled} onClick={() => { stop(); setNotice(''); setPreference(!enabled); }} title="Read questions aloud" aria-label="Read questions aloud" aria-pressed={enabled}>
        {enabled ? <Volume2 size={18}/> : <VolumeX size={18}/>}
      </button>
      <button disabled={disabled} title="Voice settings" aria-label="Voice settings" onClick={() => dialog.current.showModal()}><Settings2 size={18}/></button>
      {notice && <span role="status">{notice}</span>}
      <dialog className="voice-settings" ref={dialog} aria-label="Voice settings" onClose={stop}>
        <header><h2>Voice settings</h2><button aria-label="Close settings" onClick={() => dialog.current.close()}><X size={19}/></button></header>
        <label>Interviewer voice
          <select value={voice} onChange={e => save(e.target.value, rate, pitch)}>
            <option value="">Default voice</option>
            {voices.map((v, i) => <option key={i} value={v.name}>{v.name} ({v.lang})</option>)}
          </select>
        </label>
        <label>Speed · {rate.toFixed(2)}×
          <input type="range" min=".6" max="1.5" step=".01" value={rate} onChange={e => save(voice, Number(e.target.value), pitch)}/>
        </label>
        <label>Pitch · {pitch.toFixed(2)}
          <input type="range" min=".6" max="1.5" step=".01" value={pitch} onChange={e => save(voice, rate, Number(e.target.value))}/>
        </label>
        <footer>
          <button onClick={() => save(getSoftGeminiVoice(null, true)?.name || '', .92, 1)}>Reset</button>
          <button disabled={!question} className="action action-blue" onClick={play}>Preview question</button>
        </footer>
      </dialog>
    </div>
  );
}
