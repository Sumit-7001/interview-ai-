"""Offline regression checks for the interview setup and answer flow."""
from copy import deepcopy
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from fastapi import HTTPException

from app.ai.interview_engine import generate_opening_question
from app.ai.interview_scorer import calculate_final_score
from app.routes import interview
from app.services.audio_service import analyze_voice


class InterviewFlowTests(IsolatedAsyncioTestCase):
    async def test_resume_is_opt_in_for_opening_and_followup(self):
        user = {"id": str(ObjectId())}
        context = {"projects": [{"name": "PrivateProjectXYZ"}]}
        for kind in ("Technical", "Mixed", "HR", "Behavioral", "Resume-Based"):
            with self.subTest(kind=kind):
                sessions = AsyncMock()
                sessions.find_one.side_effect = lambda *_: {
                    **sessions.insert_one.await_args.args[0], "_id": ObjectId()
                }
                db = {"interviews": sessions, "resumes": AsyncMock()}
                payload = interview.InterviewCreate(role="Developer", experience_level="Mid", interview_type=kind)
                with (
                    patch.object(interview, "get_database", return_value=db),
                    patch.object(interview, "get_or_create_resume_context", return_value=context) as load,
                    patch("app.ai.interview_engine.call_llm_json", return_value=None) as model,
                ):
                    session = await interview.create_interview(payload, user)
                    await interview._save_answer(db, session, session["questions"][0],
                                                 "I would test the inputs.", None, None, None, None)
                    prompts = [call.args[0] for call in model.await_args_list]
                    self.assertTrue(prompts)
                    if kind == "Resume-Based":
                        self.assertEqual(load.await_count, 2)
                        self.assertIn("PrivateProjectXYZ", prompts[0])
                        self.assertIn("PrivateProjectXYZ", prompts[-1])
                    else:
                        load.assert_not_awaited()
                        self.assertNotIn("PrivateProjectXYZ", str(prompts))

    async def test_selected_question_takes_priority_over_company_and_format(self):
        for kind, phrase in (("HR", "career"), ("Behavioral", "disagreement")):
            args = dict(role="Data Analyst", experience_level="Entry", interview_type=kind,
                        resume_context={}, company_domain="TCS")
            opening = await generate_opening_question(**args)
            self.assertIn(phrase, opening["question"])
            chosen = await generate_opening_question(**args, focus_question="Why SQL?")
            self.assertEqual(chosen["question"], "Why SQL?")

    async def test_generated_opening_is_focused_and_matches_the_role(self):
        model_question = "How did you model your data? How did you handle updates?"
        args = dict(role="Mobile Developer", experience_level="Entry", interview_type="Technical",
                    resume_context={}, company_domain=None)
        with patch("app.ai.interview_engine.call_llm_json", return_value={"question": model_question}) as model:
            opening = await generate_opening_question(**args)
        self.assertEqual(opening["question"], "How did you model your data?")
        self.assertNotIn("TCS Data Analyst", model.call_args.args[0])
        explicit = await generate_opening_question(**args, focus_question=model_question)
        self.assertEqual(explicit["question"], model_question)

    async def test_delivery_metrics_need_recording_duration(self):
        self.assertIsNone(await analyze_voice("missing-interview-recording.wav", "Hello there"))
        with patch("soundfile.info") as info:
            info.return_value.duration = 3
            result = await analyze_voice("sample.wav", "Um I built a ticketing system.")
        self.assertEqual(result["speaking_speed"], 120)
        self.assertEqual(result["filler_words_count"], 1)

    async def test_text_only_report_excludes_unmeasured_dimensions(self):
        evaluation = dict(score=80, relevance=80, technical_depth=80, clarity=80)
        with patch("app.ai.interview_scorer.call_llm_json", return_value=None):
            report = await calculate_final_score([{"evaluation": evaluation}], "Technical", None)
        self.assertEqual(report["overall_score"], 80)
        self.assertTrue({"eye_contact", "confidence", "speech_quality"}.isdisjoint(report["scores_breakdown"]))

    async def test_typed_answer_saves_once_and_respects_limit(self):
        user = {"id": str(ObjectId())}
        session = {
            "_id": ObjectId(), "user_id": ObjectId(user["id"]), "status": "active",
            "interview_type": "Mixed", "role": "Developer",
            "questions": [dict(id=1, question_text="What did you build?", answer_text=None)],
        }
        collection = AsyncMock()
        collection.find_one.side_effect = lambda *args: deepcopy(session)
        collection.update_one.return_value.matched_count = 1
        session_id = str(session["_id"])

        async def answer(number, text):
            return await interview.submit_answer(session_id, user, number, text, None, None, None)

        with (
            patch.object(interview, "get_database", return_value={"interviews": collection}),
            patch.object(interview, "get_or_create_resume_context", return_value={}),
            patch.object(interview.settings, "MAX_INTERVIEW_QUESTIONS", 2),
            patch("app.ai.interview_engine.call_llm_json", return_value=None),
        ):
            with self.assertRaises(HTTPException) as empty:
                await answer(1, "    ")
            self.assertEqual(empty.exception.status_code, 422)
            collection.update_one.assert_not_called()
            result = await answer(1, "  I built a ticketing system.  ")
            self.assertEqual(result["next_question_id"], 2)
            self.assertEqual(result["current_topic"], "Behavioral")
            self.assertEqual(result["answer_text"], "I built a ticketing system.")
            self.assertIsNone(result["voice_metrics"])
            self.assertIsNone(result["eye_contact_score"])
            session.update(collection.update_one.call_args.args[1]["$set"])
            with self.assertRaises(HTTPException) as stale:
                await answer(1, "Duplicate answer")
            self.assertEqual(stale.exception.status_code, 409)
            result = await answer(2, "Our support team triaged issues faster.")
            self.assertIsNone(result["next_question"])
            self.assertEqual(collection.update_one.await_count, 2)


class RoomRecoveryTests(IsolatedAsyncioTestCase):
    async def test_completed_count_from_old_tab_rejected_before_grading(self):
        user = {"id": str(ObjectId())}
        interviews = AsyncMock()
        interviews.find_one.return_value = {
            "status": "active",
            "questions": [{"answer_text": "Saved", "evaluation": {"score": 0}}],
        }
        with patch.object(interview, "get_database", return_value={"interviews": interviews}):
            with self.assertRaises(HTTPException) as stale:
                await interview.complete_interview(str(ObjectId()), user, answered_count=0)
            self.assertEqual(stale.exception.status_code, 409)
            interviews.update_one.assert_not_awaited()

    async def test_repeated_followup_keeps_grade_and_mixed_format(self):
        question = "What helped you resolve the conflict?"
        model = {
            "answer_analysis": {"relevance": 95, "clarity": 85, "technical_accuracy": 90, "completeness": 80},
            "feedback": "Your example includes an outcome.",
            "next_question": question,
        }
        with patch("app.ai.interview_engine.call_llm_json", return_value=model):
            result = await interview.process_candidate_answer_and_next_question(
                question, "I compared two plans with the team.", "Developer", "Mixed",
                "Behavioral", 1, [], {}, question_number=2,
            )
        self.assertNotEqual(result["next_question"], question)
        self.assertEqual(result["current_topic"], "HR")
        self.assertEqual(result["evaluation"]["format"], "Behavioral")
        self.assertEqual(result["evaluation"]["correctness"], 90)
        self.assertNotIn("technical_depth", result["evaluation"])
        self.assertEqual(result["feedback"], model["feedback"])
        self.assertEqual(result["difficulty"], "hard")

    async def test_timeout_keeps_next_technical_round(self):
        with patch("app.ai.interview_engine.call_llm_json", side_effect=TimeoutError):
            result = await interview.process_candidate_answer_and_next_question(
                "What motivates you?", "I love challenges.", "Python Developer", "Mixed",
                "HR", 1, [], {}, question_number=3,
            )
        self.assertTrue(result["evaluation"]["estimated"])
        self.assertEqual(result["current_topic"], "Technical")
        self.assertIn("Python Developer", result["next_question"])

    async def test_focus_and_role_are_not_matched_by_partial_words(self):
        with patch("app.ai.interview_engine.call_llm_json", return_value=None):
            js = await generate_opening_question("Frontend Developer", "Mid", "Technical", {}, "JavaScript")
            dba = await generate_opening_question("Database Engineer", "Mid", "Technical", {}, "TCS")
            cv = await generate_opening_question("Developer", "Mid", "Resume-Based",
                                                {"skills": {"all_skills": ["Java"]}}, None)
        self.assertIn("JavaScript", js["question"])
        self.assertNotIn("analytical toolkit", dba["question"])
        self.assertIn("Java", cv["question"])

    async def test_report_includes_last_feedback_and_recovers_from_timeout(self):
        turns = [{"question_text": f"Question number {i}",
                  "evaluation": {"score": 60, "feedback": "Example " * 100}} for i in range(1, 11)]
        with patch("app.ai.interview_scorer.call_llm_json", side_effect=TimeoutError) as model:
            result = await calculate_final_score(turns, "Technical", None)
        self.assertIn("Question number 10", model.call_args.args[0])
        self.assertEqual(result["overall_score"], 60)
        self.assertIn("10 responses", result["feedback"]["what_went_well"][0])

    async def test_recording_container_and_mock_mode_do_not_invent_transcripts(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from app.ai.speech_service import transcribe_audio_hf

        for raw, ext in [(b"RIFF0000WAVE", ".wav"), (b"OggS", ".ogg"),
                         (b"0000ftyp", ".mp4"), (bytes.fromhex("1a45dfa3"), ".webm")]:
            self.assertEqual(interview.audio_extension(raw), ext)
        with self.assertRaises(HTTPException):
            interview.audio_extension(b"invalid")
        with TemporaryDirectory() as folder, patch.object(interview.settings, "AI_MOCK_MODE", True):
            path = Path(folder) / "test.webm"
            path.write_bytes(bytes.fromhex("1a45dfa3") + bytes(120))
            self.assertEqual(await transcribe_audio_hf(str(path), "Explain Python"), "")
