from datetime import datetime, timezone
from pydantic import field_serializer, BaseModel
from typing import List, Dict, Any, Optional

class ResumeOut(BaseModel):
    id: str
    filename: str
    skills: List[str]
    experience: List[Dict[str, Any]]
    education: List[Dict[str, Any]]
    uploaded_at: datetime
    ats_role: Optional[str] = None
    ats_score: Optional[int] = None
    ats_matched_keywords: Optional[List[str]] = []
    ats_missing_keywords: Optional[List[str]] = []
    ats_section_scores: Optional[Dict[str, Any]] = {}
    ats_suggestions: Optional[List[str]] = []
    ats_summary: Optional[str] = ""
    resume_context: Optional[Dict[str, Any]] = None

    @field_serializer("uploaded_at")
    def utc_timestamp(self, value):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    class Config:
        from_attributes = True
