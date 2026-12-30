import os
from pydantic_settings import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    SECRET_KEY: str = "9a8b7c6d5e4f3g2h1i0j_interview_ai_secret_key_2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120

    # Optional password recovery via SMTP with STARTTLS
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = "JBFqnCBsd6RMkjVDRZzb"

    # Google Sign-In (OAuth 2.0 Web Client ID from Google Cloud Console)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # Database
    MONGODB_URL: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "interview_ai"

    # Comma-separated browser origins permitted to call this API.
    FRONTEND_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Regex allowing local dev servers on any port (e.g. Vite fallback 5174, preview 4173).
    FRONTEND_ORIGIN_REGEX: Optional[str] = r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$"

    # ── LLM Provider ──────────────────────────────────────────────────────────
    # Options: "groq" (default when key set) | "huggingface" | "ollama"
    LLM_PROVIDER: str = "groq"

    # ── Groq (Ultra-fast cloud LLM & Whisper) ─────────────────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "qwen/qwen3.8-27b"
    GROQ_WHISPER_MODEL: str = "whisper-large-v3-turbo"

    # ── Ollama (local LLM) ────────────────────────────────────────────────────
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"       # Any model pulled in Ollama

    # ── Hugging Face ──────────────────────────────────────────────────────────
    # Token is read from .env only — never hardcoded in source files
    HF_TOKEN: str = ""

    # LLM (primary + fallback)
    HF_LLM_MODEL: str = "Qwen/Qwen3-8B"
    HF_LLM_FALLBACK_MODEL: str = "Qwen/Qwen3-4B"

    # Speech-to-Text
    HF_WHISPER_MODEL: str = "openai/whisper-large-v3-turbo"

    # Semantic Embeddings
    HF_EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"

    # Feature flag: when True, realistic mocks are used instead of HF API calls
    AI_MOCK_MODE: bool = False

    # ── ATS / Resume ──────────────────────────────────────────────────────────
    ATS_ENABLED: bool = True          # Toggle ATS scoring on resume upload

    # ── Dynamic Interview ─────────────────────────────────────────────────────
    # Max number of questions per dynamic interview session (0 = unlimited)
    MAX_INTERVIEW_QUESTIONS: int = 10

    # Legacy OpenAI key (kept for backward compat, no longer used)
    OPENAI_API_KEY: str = ""

    class Config:
        env_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"
        )
        extra = "ignore"

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.FRONTEND_ORIGINS.split(",") if origin.strip()]

settings = Settings()
