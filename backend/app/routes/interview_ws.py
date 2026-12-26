"""Live transport for the same saved interview turns as the HTTP API."""
import base64
import binascii
import json
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from app.config import settings
from app.routes.interview import MAX_AUDIO_BYTES, complete_interview, get_interview, submit_answer
from app.services.auth_service import get_current_user

router = APIRouter(tags=["Interview WebSocket"])
logger = logging.getLogger(__name__)


async def _authenticate_ws(token: Optional[str]) -> Optional[dict]:
    """Validate JWT token from WebSocket query param."""
    if not token:
        return None
    try:
        return await get_current_user(token)
    except HTTPException:
        return None


def question_message(number, text, context, question_type):
    return {
        "type": "question", "question": text, "question_number": number,
        "tts_text": text, "question_type": question_type,
        "question_kind": context.get("question_kind") or ("main_question" if number == 1 else "follow_up"),
        "question_style": context.get("question_style"),
        "competency": context.get("competency") or context.get("current_competency"),
        "followup_count": context.get("followup_count", 0),
        "max_followups_for_topic": context.get("max_followups_for_topic", 2),
        "switch_topic": context.get("switch_topic", False),
        "current_topic": context.get("current_topic"), "difficulty": context.get("difficulty"),
        "stage": "main_question" if number == 1 else (context.get("question_kind") or "dynamic"),
        "is_last": number == context.get("max_questions", settings.MAX_INTERVIEW_QUESTIONS),
        "topics_detected": context.get("strengths", []),
        "missing_concepts": context.get("improvements", []),
    }


@router.websocket("/ws/interview/{session_id}")
async def interview_websocket(websocket: WebSocket, session_id: str, token: Optional[str] = Query(None)):
    await websocket.accept()
    user = await _authenticate_ws(token)
    if not user:
        await websocket.close(code=4001)
        return

    async def finish(answered_count=None):
        report = await complete_interview(session_id, user, answered_count)
        await websocket.send_json({"type": "complete", "overall_score": report.get("overall_score"),
                                   "redirect_url": f"/reports/{session_id}"})

    current_id = None
    try:
        async for raw in websocket.iter_text():
            try:
                # Token expiry and password resets also apply to open connections.
                if not await _authenticate_ws(token):
                    await websocket.close(code=4001)
                    return
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    raise ValueError("Expected an object")
                kind = msg.get("type")
                if kind == "start":
                    await websocket.send_json({"type": "thinking"})
                    session = await get_interview(session_id, user)
                    current = next((q for q in session["questions"] if q.get("answer_text") is None), None)
                    if session["status"] == "completed" or current is None:
                        await finish()
                        break
                    current_id = current["id"]
                    start_context = {
                        **session,
                        "current_topic": current.get("topic") or session.get("current_topic"),
                        "competency": current.get("competency") or session.get("current_competency"),
                        "question_kind": current.get("question_kind") or ("main_question" if current_id == 1 else "follow_up"),
                        "question_style": current.get("question_style"),
                    }
                    await websocket.send_json(question_message(
                        current_id, current["question_text"], start_context,
                        session.get("opening_type") or "opening" if current_id == 1 else (current.get("question_kind") or "follow_up"),
                    ))
                elif kind == "answer" and current_id is not None:
                    if msg.get("question_id", current_id) != current_id:
                        raise HTTPException(status_code=409, detail="This question is no longer active.")
                    audio = msg.get("audio_b64") or ""
                    eye = msg.get("eye_contact")
                    if not isinstance(eye, (int, float)) or not 0 <= eye <= 100:
                        eye = None
                    text = msg.get("text") or ""
                    if not isinstance(text, str) or not isinstance(audio, str):
                        raise ValueError("Invalid answer")
                    audio = audio.split(",")[-1]
                    if len(audio) > 4 * ((MAX_AUDIO_BYTES + 2) // 3):
                        raise HTTPException(status_code=413, detail="Recording too large. Submit your transcript as text.")
                    await websocket.send_json({"type": "thinking"})
                    result = await submit_answer(
                        session_id, user, current_id, text,
                        base64.b64decode(audio, validate=True) if audio else None,
                        msg.get("emotion"), eye,
                    )
                    await websocket.send_json({
                        "type": "feedback", "question_number": current_id,
                        **{k: result[k] for k in ("answer_text", "score", "feedback", "strengths",
                                                  "improvements", "evaluation", "candidate_behavior")},
                    })
                    current_id = result["next_question_id"]
                    if current_id is None:
                        await finish()
                        break
                    await websocket.send_json(question_message(
                        current_id, result["next_question"], result, result["question_type"],
                    ))
                elif kind == "end" and current_id is not None:
                    count = msg.get("answered_count")
                    if count is not None and type(count) is not int:
                        raise ValueError("Invalid answer count")
                    await finish(count)
                    break
                else:
                    await websocket.send_json({"type": "error", "message": "Start the interview first."})
            except HTTPException as exc:
                await websocket.send_json({"type": "error", "message": exc.detail, "status": exc.status_code})
                if exc.status_code in (400, 404, 409):
                    break
            except (ValueError, binascii.Error):
                await websocket.send_json({"type": "error", "message": "Invalid response. Try again."})
        await websocket.close()
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("Interview connection interrupted")
        await websocket.close(code=1011)
