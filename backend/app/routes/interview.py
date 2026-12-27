import httpx
import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, StreamingResponse
from bson import ObjectId
from typing import List, Optional
from app.database import get_database
from app.config import settings
from app.schemas.interview import InterviewCreate, InterviewOut, EmotionRequest, EmotionResponse
from app.services.auth_service import get_current_user
from app.ai.speech_service import transcribe_audio_hf
from app.ai.interview_scorer import calculate_final_score
from app.ai.resume_parser import get_or_create_resume_context
from app.ai.interview_engine import (
    generate_opening_question,
    process_candidate_answer_and_next_question,
)
from app.services.audio_service import analyze_voice
from app.services.pdf_service import generate_pdf_report

router = APIRouter(tags=["Interviews"])
logger = logging.getLogger(__name__)

# Ensure media directory exists deterministically
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDIO_UPLOAD_DIR = os.path.join("/tmp" if os.getenv("VERCEL") else BASE_DIR, "uploads", "audio")
try:
    os.makedirs(AUDIO_UPLOAD_DIR, exist_ok=True)
except OSError as e:
    logger.warning(f"Could not create audio upload directory {AUDIO_UPLOAD_DIR}: {e}")

@router.post("/api/interviews", response_model=InterviewOut, status_code=status.HTTP_201_CREATED)
async def create_interview(
    payload: InterviewCreate,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    
    if not payload.role.strip():
        raise HTTPException(status_code=422, detail="Enter a job title.")
    payload.role = payload.role.strip()
    if payload.interview_type == "Resume-Based" and not await db["resumes"].find_one(
        {"user_id": ObjectId(current_user["id"])}, {"_id": 1}
    ):
        raise HTTPException(status_code=422, detail="Upload a resume to start a resume-based interview.")

    resume_context = {}
    if payload.interview_type == "Resume-Based":
        resume_context = await get_or_create_resume_context(current_user["id"], db)
    company_domain = payload.company_domain
    
    # Generate dynamic opening question from candidate's resume or domain
    opening_res = None
    try:
        opening_res = await generate_opening_question(
            role=payload.role,
            experience_level=payload.experience_level,
            interview_type=payload.interview_type,
            resume_context=resume_context,
            company_domain=company_domain,
            focus_question=payload.focus_question,
        )
        first_q_text = opening_res["question"]
        current_topic = opening_res["current_topic"]
    except Exception as e:
        logger.error(f"Error generating dynamic opening question: {e}")
        first_q_text = payload.focus_question or f"Can you describe your analytical toolkit and foundational skills for {payload.role}?"
        current_topic = "Technical Assessment"
        
    from app.ai.competency_tracker import identify_competency

    opening_kind = opening_res.get("question_kind", "main_question") if opening_res else "main_question"
    opening_style = opening_res.get("question_style", "conceptual") if opening_res else "conceptual"
    opening_budget = opening_res.get("max_followups_for_topic", 2) if opening_res else 2
    opening_competency = (
        opening_res.get("competency") if opening_res else None
    ) or identify_competency(first_q_text, interview_type=payload.interview_type, topic_hint=current_topic)

    db_questions = [{
        "id": 1,
        "question_text": first_q_text,
        "answer_text": None,
        "audio_path": None,
        "emotion_summary": None,
        "eye_contact_score": None,
        "voice_metrics": None,
        "evaluation": None,
        "topic": current_topic,
        "competency": opening_competency,
        "question_kind": opening_kind,
        "question_style": opening_style,
    }]
        
    interview_doc = {
        "user_id": ObjectId(current_user["id"]),
        "role": payload.role,
        "experience_level": payload.experience_level,
        "interview_type": payload.interview_type,
        "company_domain": company_domain,
        "current_topic": current_topic,
        "current_competency": opening_competency,
        "turns_on_topic": 1,
        "followup_count": 0,
        "max_followups_for_topic": opening_budget,
        "topics_discussed": [current_topic],
        "covered_main_topics": [current_topic],
        "competencies_covered": [opening_competency],
        "used_question_styles": [opening_style],
        "difficulty": {"Entry": "easy", "Senior": "hard"}.get(payload.experience_level, "medium"),
        "status": "active",
        "max_questions": settings.MAX_INTERVIEW_QUESTIONS,
        "opening_type": opening_res.get("question_type") if opening_res else "opening",
        "created_at": datetime.utcnow(),
        "completed_at": None,
        "questions": db_questions,
        "overall_score": None,
        "scores_breakdown": None,
        "feedback": None,
        "duration_seconds": None
    }
    
    result = await db["interviews"].insert_one(interview_doc)
    created = await db["interviews"].find_one({"_id": result.inserted_id})
    created["id"] = str(created["_id"])
    return created

@router.get("/api/activity/logins")
async def login_history(current_user: dict = Depends(get_current_user)):
    events = get_database()["login_events"]
    cursor = events.find({
        "user_id": ObjectId(current_user["id"]),
        "at": {"$gte": datetime.utcnow() - timedelta(days=367)},
    }, {"at": 1})
    return [event["at"].replace(tzinfo=timezone.utc) async for event in cursor]


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


@router.get("/api/history")
async def history_summary(current_user: dict = Depends(get_current_user)):
    # Reports, transcripts and per-question analysis stay on the individual session route.
    projection = dict.fromkeys((
        "role", "experience_level", "interview_type", "company_domain", "status",
        "created_at", "completed_at", "overall_score", "scores_breakdown",
        "questions.answer_text", "questions.answered_at",
    ), 1)
    cursor = get_database()["interviews"].find(
        {"user_id": ObjectId(current_user["id"])}, projection
    ).sort("created_at", -1)
    sessions = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        doc["created_at"] = _utc(doc.get("created_at"))
        doc["completed_at"] = _utc(doc.get("completed_at"))
        doc["answer_times"] = [
            _utc(q.get("answered_at")) for q in doc.pop("questions", [])
            if (q.get("answer_text") or "").strip()
        ]
        sessions.append(doc)
    return sessions


@router.get("/api/dashboard")
async def dashboard_summary(current_user: dict = Depends(get_current_user)):
    resume_query = get_database()["resumes"].find_one(
        {"user_id": ObjectId(current_user["id"])}, {"_id": 0, "ats_score": 1}
    )
    sessions, resume, logins = await asyncio.gather(
        history_summary(current_user), resume_query, login_history(current_user),
        return_exceptions=True,
    )
    if isinstance(sessions, Exception):
        raise sessions
    return {
        "interviews": sessions,
        "resume": None if isinstance(resume, Exception) else resume,
        "logins": None if isinstance(logins, Exception) else logins,
        "failed": isinstance(resume, Exception) or isinstance(logins, Exception),
    }


@router.get("/api/interviews", response_model=List[InterviewOut])
async def get_interviews_history(current_user: dict = Depends(get_current_user)):
    db = get_database()
    cursor = db["interviews"].find({"user_id": ObjectId(current_user["id"])}).sort("created_at", -1)
    interviews = []
    async for doc in cursor:
        doc["id"] = str(doc["_id"])
        interviews.append(doc)
    return interviews

@router.get("/api/interviews/{id}", response_model=InterviewOut)
async def get_interview(id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    if not ObjectId.is_valid(id):
        raise HTTPException(status_code=400, detail="Invalid interview ID format.")
        
    doc = await db["interviews"].find_one({"_id": ObjectId(id), "user_id": ObjectId(current_user["id"])})
    if not doc:
        raise HTTPException(status_code=404, detail="Interview session not found.")
        
    doc["id"] = str(doc["_id"])
    return doc

@router.post("/api/interviews/{id}/answer")
async def answer_question(
    id: str,
    question_id: int = Form(...),
    eye_contact_score: Optional[float] = Form(None, ge=0, le=100),
    emotion_summary_json: Optional[str] = Form(None),
    audio: Optional[UploadFile] = File(None),
    browser_transcript: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    try:
        emotion = json.loads(emotion_summary_json) if emotion_summary_json else None
    except ValueError:
        emotion = None
    return await submit_answer(
        id, current_user, question_id, browser_transcript,
        await audio.read(MAX_AUDIO_BYTES + 1) if audio else None, emotion, eye_contact_score,
    )


MAX_AUDIO_BYTES = 12 * 1024 * 1024


def audio_extension(data):
    """Keep the actual container when a browser cannot decode its recording to WAV."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return ".wav"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm"
    if data[4:8] == b"ftyp":
        return ".mp4"
    if data.startswith(b"OggS"):
        return ".ogg"
    raise HTTPException(status_code=422, detail="Unsupported recording. Submit the transcript as text or record again.")


async def submit_answer(id, current_user, question_id, transcript, audio_bytes, emotion, eye_contact_score):
    """Score and persist one turn for both HTTP and live interviews."""
    db = get_database()
    interview = await get_interview(id, current_user)
    questions = interview["questions"]
    target_q = next((q for q in questions if q.get("answer_text") is None), None)
    if interview["status"] != "active" or not target_q or target_q["id"] != question_id:
        raise HTTPException(status_code=409, detail="The current question changed. Reload the interview.")

    if len(audio_bytes or b"") > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Recording too large. Use a shorter answer or submit text.")
    answer_text = (transcript or "").strip()
    audio_path = None
    if audio_bytes:
        suffix = audio_extension(audio_bytes)
        audio_path = Path(AUDIO_UPLOAD_DIR) / f"{interview['_id']}_q{question_id}_{uuid4().hex}{suffix}"
    saved = False
    try:
        voice_metrics = emotion_summary = None
        if audio_path:
            if isinstance(emotion, dict):
                emotion_summary = {key: value for key, value in emotion.items()
                                   if key in {"neutral", "happy", "surprise", "sad", "angry", "disgust", "fear", "contempt"}
                                   and isinstance(value, (int, float)) and 0 <= value <= 100} or None
            await run_in_threadpool(audio_path.write_bytes, audio_bytes)
            if not answer_text:
                try:
                    spoken = await asyncio.wait_for(transcribe_audio_hf(str(audio_path)), timeout=40)
                    answer_text = (spoken or "").strip()
                except (asyncio.TimeoutError, ValueError, OSError) as exc:
                    raise HTTPException(status_code=422, detail="Transcription unavailable. Add your transcript or retry.") from exc
            if answer_text:
                voice_metrics = await analyze_voice(str(audio_path), answer_text)
        else:
            eye_contact_score = None
        if not answer_text or answer_text.lower().startswith(("(no audio captured", "(no transcript", "(transcription failed", "(no answer provided", "(audio was recorded")):
            raise HTTPException(status_code=422, detail="No answer detected. Add a transcript, record again or type your answer.")
        if len(answer_text) > 20000:
            raise HTTPException(status_code=422, detail="Limit the answer to 20,000 characters.")
        response = await _save_answer(db, interview, target_q, answer_text, str(audio_path) if audio_path and not os.getenv("VERCEL") else None,
                                      voice_metrics, emotion_summary, eye_contact_score)
        saved = True
        return response
    finally:
        if audio_path and (not saved or os.getenv("VERCEL")):
            try:
                audio_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not clean up an unsubmitted recording for %s", id)


async def _save_answer(db, interview, target_q, answer_text, audio_path, voice_metrics, emotion_summary, eye_contact_score):
    questions = interview["questions"]
    question_id = target_q["id"]
    resume_context = {}
    if interview.get("interview_type") == "Resume-Based":
        resume_context = await get_or_create_resume_context(str(interview["user_id"]), db)
    current_topic = interview.get("current_topic") or interview.get("role", "Technical")
    current_competency = interview.get("current_competency")
    turns_on_topic = interview.get("turns_on_topic", 1)
    followup_count = interview.get("followup_count")
    max_followups_for_topic = interview.get("max_followups_for_topic")
    current_diff = interview.get("difficulty", "medium")
    topics_discussed = interview.get("topics_discussed") or []
    covered_main_topics = interview.get("covered_main_topics")
    competencies_covered = interview.get("competencies_covered")
    used_question_styles = interview.get("used_question_styles") or []

    # Build history from previously answered questions
    history = []
    for q in interview.get("questions", []):
        if q.get("answer_text") and q.get("id") != question_id:
            history.append({
                "question": q.get("question_text", ""),
                "answer": q.get("answer_text", ""),
                "topic": q.get("topic"),
                "competency": q.get("competency"),
                "question_kind": q.get("question_kind"),
                "question_style": q.get("question_style"),
                "score": q.get("evaluation", {}).get("score", 75) if isinstance(q.get("evaluation"), dict) else 75,
                "detected_topics": q.get("evaluation", {}).get("strengths", []) if isinstance(q.get("evaluation"), dict) else [],
                "missing_concepts": q.get("evaluation", {}).get("improvements", []) if isinstance(q.get("evaluation"), dict) else [],
            })

    result = await process_candidate_answer_and_next_question(
        prev_question=target_q["question_text"],
        candidate_answer=answer_text,
        role=interview.get("role", "Software Engineer"),
        interview_type=interview.get("interview_type", "Technical"),
        current_topic=current_topic,
        turns_on_topic=turns_on_topic,
        conversation_history=history,
        resume_context=resume_context,
        topics_discussed=topics_discussed,
        current_difficulty=current_diff,
        question_number=question_id,
        company_domain=interview.get("company_domain"),
        followup_count=followup_count,
        max_followups_for_topic=max_followups_for_topic,
        covered_main_topics=covered_main_topics,
        used_question_styles=used_question_styles,
        competencies_covered=competencies_covered,
        current_competency=current_competency,
    )
    evaluation = result["evaluation"]
    updated_topics = result.get("topics_discussed", topics_discussed)
    updated_covered_main = result.get("covered_main_topics", covered_main_topics or [current_topic])
    updated_competencies = result.get("competencies_covered", competencies_covered or [])
    updated_used_styles = result.get("used_question_styles", used_question_styles)
    
    # Compare and save the whole turn once. A retry or a stale tab cannot
    # overwrite an answer or append a second follow-up to the same question.
    target_q.update(
        answered_at=datetime.utcnow(),
        answer_text=answer_text, audio_path=audio_path, emotion_summary=emotion_summary,
        eye_contact_score=eye_contact_score, voice_metrics=voice_metrics, evaluation=evaluation,
    )
    limit = interview.get("max_questions", settings.MAX_INTERVIEW_QUESTIONS)
    if target_q is questions[-1] and (not limit or len(questions) < limit):
        questions.append({
            "id": question_id + 1,
            "question_text": result["next_question"],
            "answer_text": None,
            "topic": result["current_topic"],
            "competency": result["competency"],
            "question_kind": result["question_kind"],
            "question_style": result["question_style"],
        })
    next_q = next((q for q in questions if q.get("answer_text") is None), None)
    saved = await db["interviews"].update_one(
        {"_id": interview["_id"], "user_id": interview["user_id"], "status": "active",
         "questions": {"$elemMatch": {"id": question_id, "answer_text": None}}},
        {"$set": {
            "questions": questions, "topics_discussed": updated_topics, "max_questions": limit,
            "covered_main_topics": updated_covered_main, "used_question_styles": updated_used_styles,
            "competencies_covered": updated_competencies, "current_competency": result["competency"],
            "current_topic": result["current_topic"], "turns_on_topic": result["turns_on_topic"],
            "followup_count": result["followup_count"],
            "max_followups_for_topic": result["max_followups_for_topic"],
            "difficulty": result["difficulty"],
        }}
    )
    if not saved.matched_count:
        raise HTTPException(status_code=409, detail="This question has already been answered.")

    # Return full evaluation data including transcript & semi-adaptive metadata
    return {
        "question_id": question_id,
        "max_questions": limit,
        "answer_text": answer_text,
        "eye_contact_score": eye_contact_score,
        "emotion_summary": emotion_summary,
        "voice_metrics": voice_metrics,
        "evaluation": evaluation,
        "score": result["score"],
        "feedback": result["feedback"],
        "strengths": result["detected_topics"],
        "improvements": result["missing_concepts"],
        "next_question": next_q["question_text"] if next_q else None,
        "next_question_id": next_q["id"] if next_q else None,
        "current_topic": result["current_topic"],
        "competency": result["competency"],
        "difficulty": result["difficulty"],
        "candidate_behavior": result["candidate_behavior"],
        "question_type": result["question_type"],
        "question_kind": result["question_kind"],
        "question_style": result["question_style"],
        "followup_count": result["followup_count"],
        "max_followups_for_topic": result["max_followups_for_topic"],
        "switch_topic": result["switch_topic"],
        "covered_main_topics": updated_covered_main,
        "competencies_covered": updated_competencies,
    }

@router.post("/api/interviews/{id}/complete", response_model=InterviewOut)
async def complete_interview(
    id: str,
    current_user: dict = Depends(get_current_user),
    answered_count: Optional[int] = None
):
    db = get_database()
    if not ObjectId.is_valid(id):
        raise HTTPException(status_code=400, detail="Invalid interview ID format.")
        
    interview = await db["interviews"].find_one({"_id": ObjectId(id), "user_id": ObjectId(current_user["id"])})
    if not interview:
        raise HTTPException(status_code=404, detail="Interview session not found.")
        
    if interview.get("status") == "completed":
        interview["id"] = id
        return interview

    # Aggregate evaluations
    valid_qs = [q for q in interview["questions"] if q.get("answer_text") and q.get("evaluation")]
    if answered_count is not None and len(valid_qs) != answered_count:
        raise HTTPException(status_code=409, detail="Answers changed in another tab. Review the saved answers before finishing.")
    if not valid_qs:
        raise HTTPException(status_code=400, detail="Cannot complete an interview without answering any questions.")
        
    # Average eye contact
    eye_scores = [q["eye_contact_score"] for q in valid_qs if q.get("eye_contact_score") is not None]
    eye_avg = sum(eye_scores) / len(eye_scores) if eye_scores else None
    
    # Use weighted scoring engine (type-specific weights)
    feedback_report = await calculate_final_score(
        questions_data=valid_qs,
        interview_type=interview.get("interview_type", "Technical"),
        eye_contact_avg=eye_avg,
        role=interview.get("role", "Software Engineer"),
    )
    
    # Calculate session duration
    completed_at = datetime.utcnow()
    created_at = interview.get("created_at") or completed_at
    duration = max(0, int((completed_at - created_at).total_seconds()))
    
    # Persist results
    update_doc = {
        "status": "completed",
        "completed_at": completed_at,
        "overall_score": feedback_report["overall_score"],
        "scores_breakdown": feedback_report["scores_breakdown"],
        "feedback": feedback_report["feedback"],
        "duration_seconds": duration
    }
    
    await db["interviews"].update_one(
        {"_id": interview["_id"], "user_id": interview["user_id"], "status": "active",
         "questions": interview["questions"]},
        {"$set": update_doc}
    )
    
    updated = await db["interviews"].find_one({"_id": ObjectId(id), "user_id": ObjectId(current_user["id"])})
    if not updated:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if updated["status"] != "completed":
        raise HTTPException(status_code=409, detail="An answer changed. Review the interview and finish again.")
    updated["id"] = str(updated["_id"])
    return updated

@router.get("/api/reports/{id}/pdf")
async def get_pdf_report(
    id: str,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    if not ObjectId.is_valid(id):
        raise HTTPException(status_code=400, detail="Invalid report/interview ID format.")
        
    interview = await db["interviews"].find_one({"_id": ObjectId(id), "user_id": ObjectId(current_user["id"])})
    if not interview:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    if interview.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Interview session is not completed yet.")
        
    try:
        pdf_buffer = await run_in_threadpool(generate_pdf_report, interview)
    except Exception as e:
        logger.error(f"Failed to generate PDF report for session {id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate PDF report.")
    
    filename = f"InterviewAI_Report_{id[:8]}.pdf"
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.post("/api/emotion/analyze", response_model=EmotionResponse)
async def analyze_frame(
    payload: EmotionRequest,
    current_user: dict = Depends(get_current_user)
):
    """Real-time endpoint called periodically during interview to detect facial expression signals."""
    try:
        from app.ai.emotion_service import analyze_emotion
        dominant, probs, eyes_detected, eye_contact_score, face_detected = await analyze_emotion(payload.frame)
        return {
            "dominant_emotion": dominant,
            "emotion_probabilities": probs,
            "eyes_detected": eyes_detected,
            "eye_contact_score": eye_contact_score,
            "face_detected": face_detected
        }
    except ValueError as e:
        raise HTTPException(status_code=422, detail="Invalid camera frame.") from e
    except Exception as e:
        logger.error(f"Emotion analysis route failed: {e}")
        raise HTTPException(status_code=503, detail="Camera analysis unavailable.") from e


@router.post("/api/interviews/{id}/next-question")
async def get_next_question(id: str, current_user: dict = Depends(get_current_user)):
    """Return the same pending question as the live session, including on retries."""
    interview = await get_interview(id, current_user)
    if interview["status"] != "active":
        raise HTTPException(status_code=400, detail="Interview session is already completed.")
    questions = interview["questions"]
    pending = next((q for q in questions if q.get("answer_text") is None), None)
    return {
        "question": pending["question_text"] if pending else None,
        "question_number": pending["id"] if pending else len(questions),
        "stage": ("opening" if pending["id"] == 1 else "dynamic") if pending else "complete",
        "difficulty": interview.get("difficulty", "medium"),
        "topics_detected": interview.get("topics_discussed", []),
    }


@router.delete("/api/interviews/{id}")
async def delete_interview(
    id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete an interview session and remove from history."""
    db = get_database()
    if not ObjectId.is_valid(id):
        raise HTTPException(status_code=400, detail="Invalid interview ID format.")
    deleted = await db["interviews"].find_one_and_delete({
        "_id": ObjectId(id),
        "user_id": ObjectId(current_user["id"])
    })
    if not deleted:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    for question in deleted.get("questions", []):
        name = os.path.basename(question.get("audio_path") or "")
        if name.startswith(f"{deleted['_id']}_q{question['id']}_") and name.endswith((".wav", ".ogg", ".webm", ".mp4")):
            try:
                os.unlink(os.path.join(AUDIO_UPLOAD_DIR, name))
            except FileNotFoundError:
                pass
            except OSError:
                logger.warning("Could not remove interview recording for %s", id)
    return {"message": "Interview deleted successfully.", "id": id}



INTERVIEW_VOICES = {
    "Alice": "Xb7hH8MSUJpSbSDYk0k2",
    "Sarah": "EXAVITQu4vr4xnSDxMaL",
    "Jessica": "cgSgspJ2msm6clMCkdW9",
    "Brian": "nPczCjzI2devNBz1zQrb",
    "Roger": "CwhRBWXzGAHq8TQ4Fs17",
}


@router.post("/api/interviews/{id}/voice/{question_id}")
async def question_voice(id: str, question_id: int, current_user: dict = Depends(get_current_user),
                         voice: str = "default"):
    voice_id = settings.ELEVENLABS_VOICE_ID if voice == "default" else INTERVIEW_VOICES.get(voice)
    if not voice_id:
        raise HTTPException(422, "Unknown interviewer voice.")
    session = await get_interview(id, current_user)
    pending = next((q for q in session["questions"] if q.get("answer_text") is None), None)
    if session["status"] != "active" or not pending or pending["id"] != question_id:
        raise HTTPException(409, "Question is no longer active.")
    key = settings.ELEVENLABS_API_KEY.strip()
    if not key:
        raise HTTPException(503, "Voice is not configured.")
    # Synthesize only the saved prompt. Never forward candidate audio or answers.
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={"xi-api-key": key, "Accept": "audio/mpeg"},
                json={"text": pending["question_text"], "model_id": "eleven_multilingual_v2"},
            )
        if response.is_success and response.content and response.headers.get("content-type", "").startswith("audio/"):
            return Response(response.content, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})
    except httpx.HTTPError:
        pass
    raise HTTPException(503, "Voice is temporarily unavailable.")
