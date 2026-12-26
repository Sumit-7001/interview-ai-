import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import API from '../services/api';

export function saveDraft(id, number, text) {
  try {
    const key = 'interview-draft-' + id;
    if (text) sessionStorage.setItem(key, JSON.stringify({ number, text }));
    else sessionStorage.removeItem(key);
  } catch { /* In-memory editing still works when browser storage is blocked. */ }
}

export function readDraft(id, number) {
  try {
    const saved = JSON.parse(sessionStorage.getItem('interview-draft-' + id));
    return saved?.number === number && typeof saved.text === 'string' ? saved.text : '';
  } catch { return ''; }
}

function encodeAudio(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(/** @type {string} */ (reader.result).split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

const pendingQuestion = session => session?.questions.find(q => q.answer_text == null);
const answered = session => session?.questions.filter(q => q.answer_text != null) || [];
const finishError = 'Your answers are saved. Couldn’t prepare your report. Please try again.';

export default function useInterviewSession(id) {
  const navigate = useNavigate();
  const [session, setSession] = useState(null);
  const [phase, setPhase] = useState('loading');
  const [live, setLive] = useState(false);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const transport = useRef(null);
  const url = '/api/interviews/' + id;
  const question = pendingQuestion(session);
  const history = answered(session);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let socket, timeout, snapshot, feedback;
    let action = 'loading';
    const current = { signal };
    transport.current = current;

    function transition(next, message = '') {
      clearTimeout(timeout);
      action = next;
      setPhase(next);
      setError(message);
    }

    function disconnect() {
      clearTimeout(timeout);
      if (!socket) return;
      socket.onclose = socket.onerror = socket.onopen = socket.onmessage = null;
      socket.close();
      socket = null;
      if (!signal.aborted) setLive(false);
    }

    function showReport() {
      disconnect();
      if (signal.aborted) return;
      saveDraft(id);
      navigate('/reports/' + id, { replace: true });
    }

    function commit(data) {
      const pending = pendingQuestion(data);
      if (!pending || (snapshot && pendingQuestion(snapshot)?.id !== pending.id)) saveDraft(id);
      snapshot = data;
      setSession(data);
    }

    async function completeHttp() {
      transition('finishing');
      try {
        await API.post(url + '/complete', null, { signal, params: { answered_count: answered(snapshot).length } });
        showReport();
      } catch {
        if (!signal.aborted) load(false, finishError);
      }
    }

    // A dropped acknowledgement is ambiguous. Read back the saved turn before enabling a retry.
    async function load(allowLive, message = '') {
      const previous = action;
      const submitted = previous === 'submitting' ? pendingQuestion(snapshot)?.id : null;
      disconnect();
      feedback = null;
      transition(allowLive ? 'loading' : 'syncing');
      try {
        const { data } = await API.get(url, { signal, timeout: 15000 });
        if (signal.aborted) return;
        if (data.status === 'completed') return showReport();
        if (!Array.isArray(data.questions) || !data.questions.length) throw new Error('No questions');
        commit(data);
        const pending = pendingQuestion(data);
        if (!pending) {
          if (previous === 'finishing') return transition('ready', finishError);
          return completeHttp();
        }
        if (allowLive && import.meta.env.VITE_HTTP_ONLY !== 'true' && window.WebSocket && localStorage.getItem('token')) {
          transition('connecting');
          connect();
        } else {
          transition('ready', previous === 'finishing' || pending.id === submitted ? message : '');
        }
      } catch (err) {
        if (signal.aborted) return;
        const unavailable = [400, 404].includes(err.response?.status);
        transition('failed', unavailable ? 'This interview is unavailable.' : 'Check your connection and retry. Your submitted answers are saved.');
      }
    }

    function fallback() {
      if (signal.aborted || !socket) return;
      // An idle disconnect must not interrupt an active recording or hide a draft.
      if (action === 'ready') return disconnect();
      load(false, action === 'finishing' ? finishError : 'Couldn’t confirm your answer. Review it and try again.');
    }

    function receive(event) {
      let msg;
      try { msg = JSON.parse(event.data); }
      catch { fallback(); return; }
      if (!msg || typeof msg !== 'object') return fallback();
      const pending = pendingQuestion(snapshot);
      switch (msg.type) {
        case 'thinking':
          break;
        case 'question': {
          if (!pending || !msg.question?.trim?.() || !Number.isInteger(msg.question_number)) return fallback();
          if (action === 'connecting') {
            // Another tab may have answered between the initial GET and socket handshake.
            if (pending.id !== msg.question_number || pending.question_text !== msg.question) return fallback();
          } else if (action === 'submitting') {
            if (!feedback || msg.question_number !== pending.id + 1) return fallback();
          } else {
            return;
          }
          const next = { id: msg.question_number, question_text: msg.question, answer_text: null, is_last: msg.is_last };
          const questions = snapshot.questions.map(q => feedback && q.id === pending.id ? {
            ...q, answer_text: feedback.answer_text, evaluation: feedback.evaluation || feedback,
          } : q);
          const index = questions.findIndex(q => q.id === next.id);
          if (index >= 0) questions[index] = { ...questions[index], ...next };
          else questions.push(next);
          commit({ ...snapshot, questions, current_topic: msg.current_topic ?? snapshot.current_topic,
            difficulty: msg.difficulty ?? snapshot.difficulty });
          feedback = null;
          setLive(true);
          transition('ready');
          break;
        }
        case 'feedback':
          if (action !== 'submitting' || msg.question_number !== pending?.id || typeof msg.answer_text !== 'string') return fallback();
          // Commit the answer and the next question in one render.
          feedback = msg;
          break;
        case 'complete':
          showReport();
          break;
        case 'error':
          if (action === 'connecting' || action === 'finishing' || feedback || [400, 404, 409].includes(msg.status)) fallback();
          else transition('ready', msg.message || 'Couldn’t process this answer. Please try again.');
          break;
        default:
          fallback();
      }
    }

    function connect() {
      try {
        const base = new URL(API.defaults.baseURL, window.location.origin);
        const address = new URL(base.href.replace(/\/$/, '') + '/ws/interview/' + encodeURIComponent(id));
        address.protocol = address.protocol === 'https:' ? 'wss:' : 'ws:';
        address.searchParams.set('token', localStorage.getItem('token'));
        socket = new WebSocket(address);
        socket.onopen = () => send({ type: 'start' }, 8000);
        socket.onmessage = receive;
        socket.onclose = socket.onerror = fallback;
        timeout = setTimeout(fallback, 8000);
      } catch {
        disconnect();
        transition('ready');
      }
    }

    function send(payload, delay = 120000) {
      clearTimeout(timeout);
      timeout = setTimeout(fallback, delay);
      try {
        if (socket.readyState !== WebSocket.OPEN) return fallback();
        socket.send(JSON.stringify(payload));
      } catch { fallback(); }
    }

    current.submit = async (questionId, { text, audio, emotion, eye }) => {
      if (action !== 'ready' || pendingQuestion(snapshot)?.id !== questionId || (!text && !audio?.size)) return;
      if (audio?.size > 12 * 1024 * 1024) return transition('ready', 'Recording exceeds 12 MB. Submit the transcript as text or record a shorter answer.');
      if (text?.length > 20000) return transition('ready', 'Shorten your answer to 20,000 characters.');
      transition('submitting');
      try {
        // Large recordings can exceed the socket frame limit after base64 encoding.
        if (socket && (!audio || audio.size < 8 * 1024 * 1024)) {
          const audio_b64 = audio ? await encodeAudio(audio) : '';
          if (!signal.aborted && socket && /** @type {string} */ (action) === 'submitting') {
            send({ type: 'answer', question_id: questionId, text, audio_b64, emotion, eye_contact: eye });
          }
          return;
        }
        disconnect();
        const form = new FormData();
        form.append('question_id', questionId);
        if (text) form.append('browser_transcript', text);
        if (eye != null) form.append('eye_contact_score', eye);
        if (emotion) form.append('emotion_summary_json', JSON.stringify(emotion));
        if (audio) form.append('audio', audio, 'answer');
        await API.post(url + '/answer', form, { signal });
        if (!signal.aborted) load(false);
      } catch (err) {
        if (signal.aborted) return;
        const detail = err.response?.data?.detail;
        const message = typeof detail === 'string' ? detail : 'Unable to confirm your answer. Please try again.';
        if ([413, 422].includes(err.response?.status)) transition('ready', message);
        else load(false, message);
      }
    };

    current.finish = count => {
      if (!count || action !== 'ready' || answered(snapshot).length !== count) return;
      if (!socket) return completeHttp();
      transition('finishing');
      send({ type: 'end', answered_count: count });
    };
    load(true);
    return () => { controller.abort(); disconnect(); };
  }, [id, url, navigate, attempt]);

  return {
    session, phase, error, live, question, history,
    submit: payload => transport.current?.submit(question?.id, payload),
    finish: () => transport.current?.finish(history.length),
    retry: () => { setLive(false); setAttempt(n => n + 1); },
  };
}
