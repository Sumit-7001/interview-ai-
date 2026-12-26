// Browser speech preferences for reading the current interview question.

export const getSoftGeminiVoice = (overrideVoiceName = null, ignoreSaved = false) => {
  if (typeof window === 'undefined' || !window.speechSynthesis) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices || voices.length === 0) return null;

  // 1. If user explicitly provided a voice
  if (overrideVoiceName) {
    const userChoice = voices.find(v => v.name === overrideVoiceName);
    if (userChoice) return userChoice;
  }

  // If saved voice exists and we are not ignoring it, check if it's not a known robotic voice
  if (!ignoreSaved) {
    const saved = localStorage.getItem('ai_selected_voice');
    const isRobotic = saved && (
      saved.toLowerCase().includes('daniel') ||
      saved.toLowerCase().includes('albert') ||
      saved.toLowerCase().includes('fred') ||
      saved.toLowerCase().includes('bad news') ||
      saved.toLowerCase().includes('whisper') ||
      saved.toLowerCase().includes('zarvox')
    );
    if (saved && !isRobotic) {
      const savedChoice = voices.find(v => v.name === saved);
      if (savedChoice) return savedChoice;
    }
  }

  const natural = voices.find(v => /^en[-_]/i.test(v.lang) && /natural|premium|enhanced|neural/i.test(v.name));
  if (natural) return natural;

  // 2. High-priority soft, warm, natural voices (macOS & Browser neural voices)
  const softVoiceKeywords = [
    // Soft Google / Natural voices (Chrome / Edge)
    'Google UK English Female',
    'Google US English',
    'Microsoft Jenny Online (Natural)',
    'Microsoft Aria Online (Natural)',
    // macOS Softest, gentlest voices installed on Mac
    'Karen',      // Australian, warm, soft, natural conversational
    'Moira',      // Irish, very gentle, calm & soothing
    'Sandy',      // US, friendly & natural
    'Shelley',    // US, soft female
    'Tessa',      // South African, soft & melodic
    'Samantha',   // US Siri clear conversational
    'Siri',
    'Serena',
    'Ava',
    'Zoe',
    'Allison',
    'Susan',
  ];

  for (const keyword of softVoiceKeywords) {
    const match = voices.find(v => v.name.toLowerCase().includes(keyword.toLowerCase()));
    if (match) return match;
  }

  // 3. Any English voice that is NOT an old harsh robotic legacy voice
  const roboticBlacklist = [
    'daniel', 'alex', 'fred', 'albert', 'junior', 'bad news', 'bahh', 'bells',
    'boing', 'cellos', 'deranged', 'good news', 'hysterical', 'pipe organ',
    'trinoids', 'whisper', 'zarvox', 'ralph', 'wobble', 'jester'
  ];
  const fallbackEnglish = voices.find(v =>
    (v.lang.startsWith('en-US') || v.lang.startsWith('en-GB') || v.lang.startsWith('en')) &&
    !roboticBlacklist.some(bad => v.name.toLowerCase().includes(bad))
  );

  return fallbackEnglish || voices[0] || null;
};

export const cleanTextForSpeech = (text) => {
  if (!text) return '';
  return text
    .replace(/[*_#`~]/g, '')           // Strip markdown formatting symbols
    .replace(/https?:\/\/\S+/g, '')     // Strip links
    .replace(/\s+/g, ' ')              // Normalize spacing
    .trim();
};

export const speakText = (text, { voiceName = null, rate = null, pitch = null, volume = 0.95 } = {}) => {
  if (!window.speechSynthesis || !text) return null;

  // Fix Chrome/Safari suspension bug
  try {
    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
    }
    window.speechSynthesis.cancel();
  } catch (e) {
    console.warn("SpeechSynthesis resume/cancel warning:", e);
  }

  if (!window.SpeechSynthesisUtterance) return null;
  const clean = cleanTextForSpeech(text);
  const utter = new SpeechSynthesisUtterance(clean);

  // Rate & pitch from params, localStorage or soft defaults
  const userRate = rate !== null ? rate : (parseFloat(localStorage.getItem('ai_voice_rate')) || 0.92);
  const userPitch = pitch !== null ? pitch : (parseFloat(localStorage.getItem('ai_voice_pitch')) || 1.0);

  // Soft, warm, conversational Gemini-style pacing and pitch
  utter.rate = userRate;     // 0.92: calm, thoughtful, conversational cadence
  utter.pitch = userPitch;   // 1.0: warm, natural conversational pitch
  utter.volume = volume;     // 0.95: soft and gentle delivery
  utter.lang = 'en-US';

  const softVoice = getSoftGeminiVoice(voiceName);
  if (softVoice) {
    utter.voice = softVoice;
  }

  // Preserve global reference to prevent Chrome garbage-collection speech cutoff bug
  window._activeUtterance = utter;

  utter.onend = utter.onerror = () => {
    if (window._activeUtterance === utter) window._activeUtterance = null;
  };

  try { window.speechSynthesis.speak(utter); } catch { window._activeUtterance = null; return null; }
  return utter;
};

export const stopSpeech = () => {
  if (typeof window !== 'undefined' && window.speechSynthesis) {
    try {
      window.speechSynthesis.cancel();
    } catch {}
  }
};

// Convert Web Audio API decoded AudioBuffer to standard 16kHz 16-bit Mono WAV Blob
export const audioBufferToWav = (buffer, targetSampleRate = 16000) => {
  const numChannels = buffer.numberOfChannels;
  const originalSampleRate = buffer.sampleRate;
  const length = buffer.length;

  let mono = new Float32Array(length);
  if (numChannels === 1) {
    mono = buffer.getChannelData(0);
  } else {
    const ch0 = buffer.getChannelData(0);
    const ch1 = buffer.getChannelData(1);
    for (let i = 0; i < length; i++) {
      mono[i] = (ch0[i] + ch1[i]) / 2;
    }
  }

  let downsampled;
  if (originalSampleRate === targetSampleRate) {
    downsampled = mono;
  } else {
    const ratio = originalSampleRate / targetSampleRate;
    const newLength = Math.round(length / ratio);
    downsampled = new Float32Array(newLength);
    for (let i = 0; i < newLength; i++) {
      const srcIdx = Math.min(Math.round(i * ratio), length - 1);
      downsampled[i] = mono[srcIdx];
    }
  }

  const wavBuffer = new ArrayBuffer(44 + downsampled.length * 2);
  const view = new DataView(wavBuffer);

  const writeString = (offset, string) => {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  };

  writeString(0, 'RIFF');
  view.setUint32(4, 36 + downsampled.length * 2, true);
  writeString(8, 'WAVE');
  writeString(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, targetSampleRate, true);
  view.setUint32(28, targetSampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeString(36, 'data');
  view.setUint32(40, downsampled.length * 2, true);

  let offset = 44;
  for (let i = 0; i < downsampled.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, downsampled[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }

  return new Blob([view], { type: 'audio/wav' });
};

