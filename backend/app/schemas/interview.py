from datetime import datetime, timezone
from app.config import settings
from pydantic import field_serializer, BaseModel, Field
from typing import Literal, List, Dict, Any, Optional

class InterviewCreate(BaseModel):
    role: str = Field(..., max_length=100, example="Software Engineer")
    experience_level: Literal["Entry", "Mid", "Senior"] = Field(..., example="Mid")  # Entry, Mid, Senior
    interview_type: Literal["Technical", "HR", "Behavioral", "Resume-Based", "Mixed"] = Field(..., example="Technical")  # Technical, HR, Behavioral, Resume-Based, Mixed
    company_domain: Optional[str] = Field(None, max_length=150, example="TCS NQT / Digital")
    focus_question: Optional[str] = Field(None, max_length=2000, example="Can you describe your basic computer skills and analytical toolkit?")

class QuestionOut(BaseModel):
    id: int
    question_text: str
    answer_text: Optional[str] = None
    answered_at: Optional[datetime] = None

    @field_serializer("answered_at")
    def serialize_answer_time(self, value):
        return value.replace(tzinfo=timezone.utc) if value and not value.tzinfo else value

    emotion_summary: Optional[Dict[str, float]] = None
    eye_contact_score: Optional[float] = None
    voice_metrics: Optional[Dict[str, Any]] = None
    evaluation: Optional[Dict[str, Any]] = None
    topic: Optional[str] = None
    competency: Optional[str] = None
    question_kind: Optional[str] = None
    question_style: Optional[str] = None

    class Config:
        from_attributes = True

class InterviewOut(BaseModel):
    id: str
    role: str
    experience_level: str
    interview_type: str
    company_domain: Optional[str] = None
    status: str
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    questions: List[QuestionOut]
    elevenlabs_enabled: bool = Field(default_factory=lambda: bool(settings.ELEVENLABS_API_KEY.strip()))
    max_questions: int = Field(default_factory=lambda: settings.MAX_INTERVIEW_QUESTIONS)
    current_topic: Optional[str] = None
    current_competency: Optional[str] = None
    followup_count: Optional[int] = 0
    max_followups_for_topic: Optional[int] = 2
    covered_main_topics: Optional[List[str]] = None
    competencies_covered: Optional[List[str]] = None
    difficulty: Optional[str] = None
    overall_score: Optional[float] = None
    scores_breakdown: Optional[Dict[str, float]] = None
    feedback: Optional[Dict[str, Any]] = None
    duration_seconds: Optional[int] = None

    @field_serializer("created_at", "completed_at")
    def utc_timestamp(self, value):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    class Config:
        from_attributes = True

class EmotionRequest(BaseModel):
    frame: str  # Base64 string of webcam snapshot

class EmotionResponse(BaseModel):
    dominant_emotion: Optional[str] = None
    emotion_probabilities: Dict[str, float]
    eyes_detected: Optional[bool] = None
    eye_contact_score: Optional[float] = None
    face_detected: Optional[bool] = None
