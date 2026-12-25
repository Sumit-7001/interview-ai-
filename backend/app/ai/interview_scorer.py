"""
Interview Scorer — Type-weighted final scoring engine.

Different interview types use different score weights:
  Technical:  emphasises technical knowledge & answer quality
  HR:         emphasises communication & answer quality
  Behavioral: emphasises answer structure & semantic relevance

Weights are fully configurable via the SCORE_WEIGHTS dict.
"""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.ai.llm_service import call_llm_json
from app.ai.prompt_templates import final_feedback_prompt

logger = logging.getLogger(__name__)


# ── Configurable Weight Tables ────────────────────────────────────────────────

SCORE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "Technical": {
        "technical_knowledge": 0.25,
        "answer_quality": 0.20,
        "semantic_relevance": 0.15,
        "communication": 0.10,
        "eye_contact": 0.10,
        "speech_quality": 0.10,
    },
    "HR": {
        "communication": 0.25,
        "answer_quality": 0.20,
        "semantic_relevance": 0.15,
        "eye_contact": 0.10,
        "speech_quality": 0.10,
        "technical_knowledge": 0.05,
    },
    "Behavioral": {
        "answer_quality": 0.25,
        "semantic_relevance": 0.20,
        "communication": 0.20,
        "eye_contact": 0.10,
        "speech_quality": 0.10,
        "technical_knowledge": 0.05,
    },
}

# Default weights if interview_type is unrecognised
_DEFAULT_WEIGHTS = {
    "technical_knowledge": 0.20,
    "answer_quality": 0.20,
    "semantic_relevance": 0.15,
    "communication": 0.15,
    "eye_contact": 0.10,
    "speech_quality": 0.10,
}


# ── Pydantic Models ────────────────────────────────────────────────────────────

class FinalScoreResult(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    scores_breakdown: Dict[str, int]
    feedback: Dict[str, Any]


# ── Helper: derive individual dimension scores from question data ──────────────

def _derive_dimension_scores(
    questions: List[Dict[str, Any]],
    eye_contact_avg: Optional[float],
) -> Dict[str, float]:
    """
    Extract raw dimension scores from per-question evaluation data.
    Returns float values in [0, 100] for each weight key.
    """
    answered = [q for q in questions if q.get("evaluation")]

    if not answered:
        return {}

    # Aggregate per-question scores
    llm_scores: List[float] = []
    semantic_scores: List[float] = []
    clarity_scores: List[float] = []
    technical_scores: List[float] = []
    speech_quality_scores: List[float] = []

    for q in answered:
        ev = q.get("evaluation", {})
        vm = q.get("voice_metrics", {})

        for values, value in (
            (llm_scores, ev.get("score")),
            (semantic_scores, ev.get("semantic_score", ev.get("relevance"))),
            (clarity_scores, ev.get("clarity")),
            (technical_scores, ev.get("technical_depth")),
        ):
            if isinstance(value, (float, int)) and 0 <= value <= 100:
                values.append(value)

        # Speech quality from voice metrics
        if vm and vm.get("speaking_speed") is not None:
            speed_score = max(0, 100 - abs(vm["speaking_speed"] - 135) * 0.5)
            filler_penalty = min(40, (vm.get("filler_words_count") or 0) * 5)
            speech_quality_scores.append(max(0, speed_score - filler_penalty))

    # A facial expression alone is not a confidence measurement.
    metrics = {
        "technical_knowledge": technical_scores,
        "answer_quality": llm_scores,
        "semantic_relevance": semantic_scores,
        "communication": clarity_scores,
        "speech_quality": speech_quality_scores,
    }
    dimensions = {name: sum(values) / len(values) for name, values in metrics.items() if values}
    if eye_contact_avg is not None:
        dimensions["eye_contact"] = eye_contact_avg
    return dimensions


def _apply_weights(
    dimensions: Dict[str, float],
    interview_type: str,
) -> int:
    """Apply type-specific weights to dimension scores → overall score."""
    weights = SCORE_WEIGHTS.get(interview_type, _DEFAULT_WEIGHTS)
    measured = {key: weight for key, weight in weights.items() if key in dimensions}
    total = sum(dimensions[key] * weight for key, weight in measured.items())
    return max(0, min(100, round(total / (sum(measured.values()) or 1))))


def _local_feedback(answered):
    """Summarize the saved answers when final feedback generation fails."""
    tips = [tip for q in answered for tip in (q["evaluation"].get("improvements") or [])
            if isinstance(tip, str) and tip.strip()]
    scores = [(q["evaluation"]["score"], i) for i, q in enumerate(answered, 1)
              if isinstance(q["evaluation"].get("score"), (float, int))]
    summary = [f"You completed {len(answered)} response{'s' if len(answered) != 1 else ''}."]
    if scores:
        best, number = max(scores)
        summary.append(f"Your highest practice score was {best}/100 on question {number}.")
    return {
        "what_went_well": summary,
        "areas_to_improve": list(dict.fromkeys(tips))[:4] or ["Explain your reasoning and include a specific example."],
        "recommendations": "Review the transcript, check your facts and try answering again with a concrete outcome.",
    }


# ── Public API ────────────────────────────────────────────────────────────────

async def calculate_final_score(
    questions_data: List[Dict[str, Any]],
    interview_type: str,
    eye_contact_avg: Optional[float],
    role: str = "Software Engineer",
) -> Dict[str, Any]:
    """
    Calculate weighted final interview score and generate overall feedback.

    Returns a dict with:
      - overall_score: int
      - scores_breakdown: Dict[str, int]
      - feedback: Dict (what_went_well, areas_to_improve, recommendations)
    """
    logger.info(
        "Calculating final score for %s interview (type=%s, eye=%s)",
        role,
        interview_type,
        eye_contact_avg,
    )

    # Derive dimension scores
    dimensions = _derive_dimension_scores(questions_data, eye_contact_avg)

    # Apply type-specific weights
    overall_score = _apply_weights(dimensions, interview_type)

    # Build breakdown (round to int, clamp 0-100)
    scores_breakdown = {
        dim: max(0, min(100, round(val)))
        for dim, val in dimensions.items()
    }

    logger.info(
        "Score breakdown: %s → overall %d",
        scores_breakdown,
        overall_score,
    )

    # Generate LLM feedback
    answered = [q for q in questions_data if q.get("evaluation")]
    # Give final answers the same prompt budget as opening questions.
    summary_lines = []
    allowance = max(100, 7200 // max(1, len(answered)))
    for number, q in enumerate(answered, 1):
        ev = q["evaluation"]
        source = "structure estimate" if ev.get("estimated") else "evaluated"
        question = str(q.get("question_text") or "")[:allowance // 3]
        note = str(ev.get("feedback") or "")[:allowance // 2]
        summary_lines.append(f"Q{number} ({source}, {ev.get('score', '?')}/100): {question}\n{note}")
    eval_summary = "\n\n".join(summary_lines)

    prompt = final_feedback_prompt(
        eval_summary=eval_summary,
        role=role,
        interview_type=interview_type,
        eye_contact_avg=eye_contact_avg,
        overall_score=overall_score,
    )
    try:
        llm_data = await asyncio.wait_for(call_llm_json(prompt, max_new_tokens=768), timeout=30)
    except (asyncio.TimeoutError, ValueError, OSError):
        llm_data = None

    if (isinstance(llm_data, dict) and isinstance(llm_data.get("recommendations"), str)
            and all(isinstance(llm_data.get(k), list) and all(isinstance(s, str) for s in llm_data[k])
                    for k in ("what_went_well", "areas_to_improve"))):
        feedback = {
            "what_went_well": llm_data.get("what_went_well", []),
            "areas_to_improve": llm_data.get("areas_to_improve", []),
            "recommendations": llm_data.get("recommendations", ""),
        }
    else:
        logger.warning("LLM feedback generation failed — using saved answers")
        feedback = _local_feedback(answered)

    if any(q["evaluation"].get("estimated") for q in answered):
        feedback["estimated"] = True
    return {
        "overall_score": overall_score,
        "scores_breakdown": scores_breakdown,
        "feedback": feedback,
    }
