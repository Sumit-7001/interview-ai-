import API from '../services/api';
import { useImperativeHandle, useEffect, useEffectEvent, useRef, useState } from 'react';
import { RotateCcw, Settings2, Square, Volume2, VolumeX, X } from 'lucide-react';
import { getSoftGeminiVoice, speakText, stopSpeech } from '../lib/interviewAudio';

export default function InterviewerVoice({ ref, playback, voiceUrl, question, disabled, quiet, conversation, speaking, onSpeaking, onFinished, onInterrupt }) {
  const cached = useRef(new Map());
  const [speaker, setSpeaker] = useState(() => localStorage.getItem('elevenlabs-speaker') || 'default');
  function selectSpeaker(name) {
    stop();
    setNotice('');
    setSpeaker(name);
    localStorage.setItem('elevenlabs-speaker', name);
  }
  useEffect(() => { cached.current.clear(); }, [voiceUrl]);
  const [provider, setProvider] = useState(() => localStorage.getItem('interviewer-provider') || 'elevenlabs');
  const cloud = voiceUrl && provider === 'elevenlabs';
  const active = useRef(null);
  const lastRead = useRef(null);
  const completed = useRef(null);
  const [notice, setNotice] = useState('');
  const dialog = useRef(null);
  const [preference, setPreference] = useState(null);
  const enabled = conversation || (preference ?? !quiet);
  const [voice, setVoice] = useState(() => localStorage.getItem('ai_selected_voice') || '');
  const [rate, setRate] = useState(() => Number(localStorage.getItem('ai_voice_rate')) || .92);
  const [pitch, setPitch] = useState(() => Number(localStorage.getItem('ai_voice_pitch')) || 1);
  const [language, setLanguage] = useState(() => localStorage.getItem('interview-language') || '');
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
    active.current?.dispose?.();
    active.current = null;
    onSpeaking(false);
    stopSpeech();
  }
  function play(preview = false) {
    stop();
    if (!preview) lastRead.current = question;
    setNotice('');
    if (cloud) {
      playCloud(preview);
      return;
    }
    playBrowser(preview);
  }

  async function playCloud(preview) {
    const controller = new AbortController();
    const player = new Audio();
    let url, meter;
    // Tap playback without rerouting the audio or requesting a microphone.
    player.onplaying = () => {
      if (meter || !player.captureStream || !window.AudioContext) return;
      try {
        const stream = player.captureStream();
        if (!stream.getAudioTracks().length) return;
        meter = new AudioContext();
        const analyser = meter.createAnalyser();
        analyser.fftSize = 1024;
        meter.createMediaStreamSource(stream).connect(analyser);
        const samples = new Float32Array(analyser.fftSize);
        playback.current = () => {
          if (meter.state !== 'running') return null;
          analyser.getFloatTimeDomainData(samples);
          let power = 0;
          for (const sample of samples) power += sample * sample;
          return Math.min(1, Math.sqrt(power / samples.length) * 6);
        };
      } catch { /* Keep normal playback on browsers without audio capture. */ }
    };
    const job = { dispose() {
      controller.abort();
      player.onplaying = player.onended = player.onerror = null;
      playback.current = null;
      meter?.close().catch(() => {});
      player.pause();
      if (url) URL.revokeObjectURL(url);
    } };
    active.current = job;
    onSpeaking(true);
    function fallback() {
      if (active.current !== job) return;
      stop();
      setNotice('Using browser voice');
      playBrowser(preview);
    }
    try {
      if (!cached.current.has(speaker)) {
        const { data } = await API.post(voiceUrl, null, {
          params: { voice: speaker }, responseType: 'blob', signal: controller.signal, timeout: 11000,
        });
        if (active.current !== job) return;
        cached.current.set(speaker, data);
      }
      url = URL.createObjectURL(cached.current.get(speaker));
      player.src = url;
      player.playbackRate = rate;
      player.onerror = fallback;
      player.onended = () => {
        if (active.current !== job) return;
        stop();
        if (!preview) {
          completed.current = question;
          onFinished();
        }
      };
      await player.play();
    } catch { fallback(); }
  }

  function playBrowser(preview) {
    const utterance = speakText(question, { voiceName: voice, rate, pitch });
    if (!utterance) {
      onInterrupt();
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
      if (!preview && event.type === 'end') {
        completed.current = question;
        onFinished();
      }
      if (event.type === 'error') onInterrupt();
      if (event.error && !['interrupted', 'canceled'].includes(event.error)) {
        setNotice('Audio paused. Select replay to try again.');
      }
    };
    utterance.addEventListener('error', finish);
    utterance.addEventListener('end', finish);
  }

  useImperativeHandle(ref, () => ({
    readIfNeeded() {
      if ((!synth && !cloud) || !enabled || !question || completed.current === question) return false;
      play();
      return Boolean(active.current);
    },
  }));
  const read = useEffectEvent(play);
  useEffect(() => {
    if (!question || !enabled) lastRead.current = null;
    if ((!synth && !cloud) || !question || !enabled || disabled || lastRead.current === question) return;
    const timer = setTimeout(() => {
      if (!active.current && lastRead.current !== question) read();
    }, 80);
    return () => clearTimeout(timer);
  }, [question, enabled, synth, disabled, cloud]);

  useEffect(() => () => {
    active.current?.dispose?.();
    active.current = null;
    onSpeaking(false);
    stopSpeech();
  }, [question, disabled, enabled, onSpeaking, voiceUrl]);

  if (!synth && !voiceUrl) return null;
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
      <button disabled={disabled || !question} onClick={() => { onInterrupt(); if (speaking) stop(); else play(); }}
        title={speaking ? 'Stop reading' : 'Replay question'} aria-label={speaking ? 'Stop reading' : 'Replay question'}>
        {speaking ? <Square size={13} fill="currentColor"/> : <RotateCcw size={17}/>}</button>
      <button disabled={disabled} onClick={() => { stop(); onInterrupt(); setNotice(''); setPreference(!enabled); }} title="Read questions aloud" aria-label="Read questions aloud" aria-pressed={enabled}>
        {enabled ? <Volume2 size={18}/> : <VolumeX size={18}/>}
      </button>
      <button disabled={disabled} title="Voice settings" aria-label="Voice settings" onClick={() => { stop(); onInterrupt(); dialog.current.showModal(); }}><Settings2 size={18}/></button>
      {notice && <span role="status">{notice}</span>}
      <dialog className="voice-settings" ref={dialog} aria-label="Voice settings" onClose={stop}>
        <header><h2>Voice settings</h2><button aria-label="Close settings" onClick={() => dialog.current.close()}><X size={19}/></button></header>
        <div className="voice-fields">
        <label>Voice provider
          <select value={cloud ? 'elevenlabs' : 'browser'} onChange={event => {
            stop();
            setProvider(event.target.value);
            localStorage.setItem('interviewer-provider', event.target.value);
          }}>
            <option value="elevenlabs" disabled={!voiceUrl}>ElevenLabs{!voiceUrl && ' (not configured)'}</option>
            <option value="browser">Browser voice</option>
          </select>
        </label>
        {cloud && <label>ElevenLabs voice
          <select value={speaker} onChange={event => selectSpeaker(event.target.value)}>
            <option value="default">Default · George</option>
            <optgroup label="Female">
              <option>Alice</option><option>Sarah</option><option>Jessica</option>
            </optgroup>
            <optgroup label="Male">
              <option>Brian</option><option>Roger</option>
            </optgroup>
          </select>
        </label>}
        {!cloud && <label>Interviewer voice
          <select value={voice} onChange={e => save(e.target.value, rate, pitch)}>
            <option value="">Default voice</option>
            {voices.map((v, i) => <option key={i} value={v.name}>{v.name} ({v.lang})</option>)}
          </select>
        </label>}
        <label>Live caption language
          <select value={language} onChange={event => {
            setLanguage(event.target.value);
            localStorage.setItem('interview-language', event.target.value);
          }}>
            <option value="">Browser default</option>
            <option value="en-IN">English (India)</option>
            <option value="en-US">English (US)</option>
            <option value="bn-IN">বাংলা (ভারত)</option>
            <option value="bn-BD">বাংলা (বাংলাদেশ)</option>
            <option value="hi-IN">हिन्दी</option>
          </select>
        </label>
        <label>Speed · {rate.toFixed(2)}×
          <input type="range" min=".6" max="1.5" step=".01" value={rate} onChange={e => save(voice, Number(e.target.value), pitch)}/>
        </label>
        {!cloud && <label>Pitch · {pitch.toFixed(2)}
          <input type="range" min=".6" max="1.5" step=".01" value={pitch} onChange={e => save(voice, rate, Number(e.target.value))}/>
        </label>}
        </div>
        <footer>
          <button onClick={() => { selectSpeaker('default'); save(getSoftGeminiVoice(null, true)?.name || '', .92, 1); }}>Reset</button>
          <button disabled={!question} className="action action-blue" onClick={() => play(true)}>Preview question</button>
        </footer>
      </dialog>
    </div>
  );
}
