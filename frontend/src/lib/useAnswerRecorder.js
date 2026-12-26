import { useCallback, useEffect, useRef, useState } from 'react';
import { audioBufferToWav, stopSpeech } from './interviewAudio';

// A six-minute mono 16 kHz WAV fits under the API's 12 MB ceiling.
const maxSeconds = 360;

async function asWav(blob) {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!Context || !blob.size) return blob;
  const context = new Context();
  try {
    return audioBufferToWav(await context.decodeAudioData(await blob.arrayBuffer()));
  } finally {
    context.close();
  }
}

function averageFrames(frames) {
  const scores = frames.map(f => f.eye_contact_score).filter(Number.isFinite);
  const probabilities = frames.map(f => f.emotion_probabilities).filter(p => p && Object.keys(p).length);
  const emotion = {};
  for (const frame of probabilities) {
    for (const [key, value] of Object.entries(frame)) {
      const name = key.toLowerCase();
      emotion[name] = (emotion[name] || 0) + value / probabilities.length;
    }
  }
  return {
    eye: scores.length ? scores.reduce((sum, score) => sum + score, 0) / scores.length : undefined,
    emotion: probabilities.length ? emotion : undefined,
  };
}

// Speech recognition can stop updating between words. Monitor the microphone
// locally as well, so a slow caption never cuts off someone who is talking.
export const SILENCE_MS = 2300;

function watchSpeech(current, finish, onPause) {
  const Context = window.AudioContext || window.webkitAudioContext;
  let analyser, buffer, consecutive = 0;
  try {
    if (Context) {
      current.context = new Context();
      const input = current.context.createMediaStreamSource(current.stream);
      analyser = current.context.createAnalyser();
      analyser.fftSize = 2048;
      input.connect(analyser);
      buffer = new Float32Array(analyser.fftSize);
      current.context.resume?.().catch(() => {});
    }
  } catch { analyser = null; }
  current.monitor = setInterval(() => {
    if (current.recorder.state !== 'recording') return;
    const now = performance.now();
    if (analyser && current.context.state === 'running') {
      analyser.getFloatTimeDomainData(buffer);
      let power = 0;
      for (const value of buffer) power += value * value;
      const rms = Math.sqrt(power / buffer.length);
      current.level.current = Math.min(1, Math.max(0, rms - .012) * 9);
      const loud = rms > .018;
      consecutive = loud ? consecutive + 1 : 0;
      if (consecutive >= 4 || (loud && current.heard)) current.heard = now;
    }
    if (!current.heard) return;
    const silence = now - current.heard;
    onPause(silence >= 1150);
    if (silence >= SILENCE_MS) finish();
  }, 100);
}

function unwatch(current) {
  current.level.current = 0;
  clearInterval(current.monitor);
  current.context?.close?.().catch(() => {});
  current.context = null;
}

function release(current) {
  if (!current) return;
  unwatch(current);
  clearTimeout(current.deadline);
  clearTimeout(current.stopTimeout);
  if (current.recognition) {
    current.recognition.onresult = current.recognition.onend = null;
    try { current.recognition.abort(); } catch { /* Already stopped. */ }
  }
  if (current.recorder?.state === 'recording') {
    current.recorder.onstop = null;
    try { current.recorder.stop(); } catch { /* Device disconnected. */ }
  }
  current.stream?.getTracks().forEach(track => track.stop());
}

export default function useAnswerRecorder(onDenied) {
  const samples = useRef([]);
  const level = useRef(0);
  const active = useRef(null);
  const [phase, setPhase] = useState('idle');
  const [pausing, setPausing] = useState(false);
  const [captions, setCaptions] = useState(true);
  const [seconds, setSeconds] = useState(0);
  const [transcript, setTranscript] = useState('');
  const [clip, setClip] = useState(null);
  const [error, setError] = useState('');
  const recording = phase === 'recording';

  useEffect(() => () => { release(active.current); active.current = null; }, []);
  useEffect(() => {
    if (!recording) return;
    const started = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 500);
    return () => clearInterval(timer);
  }, [recording]);

  const cancel = useCallback(() => {
    const previous = active.current;
    active.current = null;
    release(previous);
    setPhase('idle');
    setPausing(false);
    setSeconds(0);
    setTranscript('');
    setClip(null);
    setError('');
  }, []);

  async function start(onAnswer, questionId) {
    if (active.current) return;
    cancel();
    stopSpeech();
    const current = { onAnswer, level, text: "" };
    active.current = current;
    setPhase('requesting');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      current.stream = stream;
      if (active.current !== current) { release(current); return; }
      const recorder = new MediaRecorder(stream, { audioBitsPerSecond: 64000 });
      current.recorder = recorder;
      const chunks = [];
      samples.current = [];
      recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      recorder.onerror = () => {
        if (active.current !== current) return;
        cancel();
        setError('Recording stopped unexpectedly. Try recording again or switch to text.');
      };
      recorder.onstop = async () => {
        if (active.current !== current) return;
        unwatch(current);
        clearTimeout(current.deadline);
        clearTimeout(current.stopTimeout);
        setPhase('processing');
        // Give the recognizer a chance to deliver the last words before submission.
        const finalWords = current.recognition ? new Promise(resolve => {
          current.recognition.onend = resolve;
          setTimeout(resolve, 700);
          try { current.recognition.stop(); } catch { resolve(); }
        }) : null;
        stream.getTracks().forEach(track => track.stop());
        const audio = new Blob(chunks, { type: recorder.mimeType });
        const [wav] = await Promise.all([asWav(audio).catch(() => audio), finalWords]);
        if (active.current !== current) return;
        active.current = null;
        current.stream = null;
        release(current);
        if (wav.size > 44 || (wav.size && wav.type !== 'audio/wav')) {
          const clip = { questionId, audio: wav.size > 4000000 && audio.size < wav.size ? audio : wav, ...averageFrames(samples.current) };
          setClip(clip);
          if (current.autoSend) current.onAnswer({ ...clip, text: current.text });
        } else {
          setError('No sound was recorded. Please try again or type your answer.');
        }
        setPhase('idle');
      };
      recorder.start(500);
      if (onAnswer) watchSpeech(current, () => stop(true), setPausing);
      current.deadline = setTimeout(() => {
        if (active.current === current) stop();
      }, maxSeconds * 1000);
      setPhase('recording');
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      setCaptions(Boolean(Recognition));
      if (Recognition) {
        // Transcription is optional. If unavailable the server can process the audio.
        try {
          const rec = new Recognition();
          current.recognition = rec;
          rec.continuous = true;
          rec.interimResults = true;
          rec.lang = localStorage.getItem('interview-language') || navigator.language || 'en-IN';
          let previous = '';
          let segment = '';
          let failed = false;
          rec.onerror = () => {
            failed = true;
            if (active.current === current && recorder.state === 'recording') setCaptions(false);
          };
          rec.onend = () => {
            if (active.current !== current || recorder.state !== 'recording' || failed || !segment) return;
            previous = [previous, segment].join(' ').trim();
            segment = '';
            try { rec.start(); } catch { /* The recording remains available for transcription. */ }
          };
          rec.onresult = event => {
            if (active.current === current) {
              segment = Array.from(event.results, r => r[0].transcript).join(' ').trim();
              current.text = [previous, segment].join(' ').trim();
              if (segment) current.heard = performance.now();
              setTranscript(current.text);
            }
          };
          rec.start();
        } catch { current.recognition = null; setCaptions(false); }
      }
    } catch {
      if (active.current !== current) return;
      cancel();
      setError('Microphone unavailable. You can type your answer or check your browser permissions.');
      onDenied();
    }
  }

  function stop(autoSend = false) {
    const recorder = active.current?.recorder;
    if (recorder?.state === 'recording') {
      setPhase('processing');
      const current = active.current;
      current.autoSend = autoSend === true && !!current.onAnswer && !!current.heard;
      unwatch(current);
      current.stopTimeout = setTimeout(() => {
        if (active.current !== current) return;
        cancel();
        setError('The recording did not finish. Please try again or type your answer.');
      }, 5000);
      try { recorder.stop(); }
      catch {
        cancel();
        setError('The microphone disconnected. Please try again or type your answer.');
      }
    }
  }
  return { samples, level, phase, pausing, captions, seconds, transcript, setTranscript, clip, error, recording, start, stop, cancel };
}
