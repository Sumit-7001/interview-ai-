import { useEffect, useRef, useState } from 'react';
import { CameraOff, ScanFace } from 'lucide-react';
import API from '../services/api';

// Keep delivery of a slow response from a previous answer out of the next one.
function FrameFeedback({ video, samples }) {
  const [label, setLabel] = useState('Checking framing…');
  useEffect(() => {
    const controller = new AbortController();
    const canvas = document.createElement('canvas');
    let misses = 0;
    let timer;
    async function capture() {
      const source = video.current;
      if (!source || controller.signal.aborted) return;
      if (source.readyState < 2 || !source.videoWidth || !source.videoHeight) {
        timer = setTimeout(capture, 300);
        return;
      }
      const scale = Math.min(1, 640 / Math.max(source.videoWidth, source.videoHeight));
      canvas.width = Math.round(source.videoWidth * scale);
      canvas.height = Math.round(source.videoHeight * scale);
      try {
        canvas.getContext('2d').drawImage(source, 0, 0, canvas.width, canvas.height);
        const { data } = await API.post('/api/emotion/analyze', { frame: canvas.toDataURL('image/jpeg', .82) },
          { signal: controller.signal, timeout: 5000 });
        if (controller.signal.aborted) return;
        if (data.face_detected === true) {
          misses = 0;
          samples.current.push(data);
          setLabel(data.eyes_detected ? 'Face in frame' : 'Face in frame · Eyes unclear');
        } else if (data.face_detected === false) {
          misses += 1;
          if (misses >= 3) setLabel('Try facing the light or moving closer');
        } else {
          setLabel('Camera feedback unavailable');
        }
      } catch {
        if (!controller.signal.aborted) setLabel('Camera feedback unavailable');
      }
      if (!controller.signal.aborted) timer = setTimeout(capture, 1400);
    }
    capture();
    return () => { clearTimeout(timer); controller.abort(); };
  }, [video, samples]);
  return <span className="frame-status" role="status"><ScanFace size={15}/>{label}</span>;
}

export default function CameraPanel({ recording, samples }) {
  const video = useRef(null);
  const [state, setState] = useState('waiting');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let stream;
    let closed = false;
    async function open() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 960 }, height: { ideal: 720 }, facingMode: 'user' },
          audio: false,
        });
        if (closed) { stream.getTracks().forEach(track => track.stop()); return; }
        video.current.srcObject = stream;
        stream.getVideoTracks()[0].onended = () => { if (!closed) setState('error'); };
      } catch {
        if (!closed) setState('error');
      }
    }
    open();
    return () => {
      closed = true;
      stream?.getTracks().forEach(track => track.stop());
    };
  }, [attempt]);

  return <div className="live-camera">
    <video ref={video} autoPlay playsInline muted aria-label="Your camera preview" onPlaying={() => setState('ready')}/>
    {state === 'waiting' && <p role="status">Waiting for camera access…</p>}
    {state === 'error' && <div className="camera-failed" role="status">
      <CameraOff size={24}/><p>Camera unavailable. Check permissions or continue without video.</p>
      <button onClick={() => { setState('waiting'); setAttempt(n => n + 1); }}>Retry camera</button>
    </div>}
    {state === 'ready' && (recording ? <FrameFeedback video={video} samples={samples}/> :
      <span className="frame-status"><i/>Camera ready</span>)}
  </div>;
}
