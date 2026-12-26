/// <reference types="vite/client" />

interface HTMLAudioElement {
  captureStream?(): MediaStream
}

interface InterviewRecognition {
  continuous: boolean
  interimResults: boolean
  lang: string
  onerror: (() => void) | null
  onend: (() => void) | null
  onresult: ((event: {results: SpeechRecognitionResultList}) => void) | null
  start(): void
  stop(): void
  abort(): void
}

interface Window {
  _activeUtterance?: SpeechSynthesisUtterance
  webkitAudioContext?: typeof AudioContext
  SpeechRecognition?: new () => InterviewRecognition
  webkitSpeechRecognition?: new () => InterviewRecognition
}
