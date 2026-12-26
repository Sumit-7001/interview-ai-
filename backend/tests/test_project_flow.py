"""Offline checks. These tests require neither MongoDB nor network access."""
from io import BytesIO
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from zipfile import ZipFile, BadZipFile

from bson import ObjectId
from fastapi import HTTPException, UploadFile

from app.ai.ats_scorer import calculate_ats_score
from app.ai.interview_engine import process_candidate_answer_and_next_question
from app.ai.interview_scorer import calculate_final_score
from app.ai.resume_parser import parse_resume_to_structured_context, get_or_create_resume_context
from app.routes.interview import get_next_question
from app.routes.resume import extract_resume_text, parse_experience_and_education, upload_resume
from app.services.auth_service import create_access_token, get_current_user
from app.services.pdf_service import generate_pdf_report


class ProjectTests(IsolatedAsyncioTestCase):
    async def test_upload_scores_selected_role(self):
        resumes = AsyncMock()
        resumes.find_one_and_replace.return_value = {"_id": ObjectId()}
        user = {"id": str(ObjectId())}
        file = UploadFile(BytesIO(b"Skills: Python, SQL"), filename="cv.txt")
        with patch("app.routes.resume.get_database", return_value={"resumes": resumes}), \
             patch("app.routes.resume.settings.ATS_ENABLED", True), \
             patch("app.routes.resume.parse_resume_to_structured_context", return_value={}):
            await upload_resume(file, user, " Data Analyst ")
            doc = resumes.find_one_and_replace.await_args.args[1]
            self.assertEqual(doc["ats_role"], "Data Analyst")
            result = calculate_ats_score(doc["parsed_text"], "Data Analyst")
            self.assertEqual(doc["ats_score"], result["score"])
            self.assertEqual(doc["ats_missing_keywords"], result["missing_keywords"])
            with self.assertRaises(HTTPException) as error:
                await upload_resume(file, user, "   ")
            self.assertEqual(error.exception.status_code, 422)

    def test_valid_docx_and_invalid_files(self):
        buf = BytesIO()
        with ZipFile(buf, "w") as doc:
            doc.writestr("word/document.xml", '<w:document xmlns:w="urn:test"><w:p><w:r><w:t>SQL</w:t></w:r></w:p></w:document>')
        self.assertEqual(extract_resume_text(buf.getvalue(), "docx"), "SQL")
        for ext, data in (("docx", b"invalid"), ("txt", b"  "), ("txt", b"ab\x00cd")):
            with self.assertRaises((ValueError, BadZipFile)):
                extract_resume_text(data, ext)
        self.assertEqual(parse_experience_and_education("I have experience in SQL\nSkills\nPython"), ([], []))

    def test_role_matching_and_punctuation(self):
        for title, term in (("Senior Python Developer", "django"), ("React Developer", "node.js"),
                            ("ML Engineer", "mlops"), ("DevOps Engineer", "ci/cd"),
                            ("Full-stack developer", "express"), ("Data Analyst", "power bi")):
            score = calculate_ats_score("someone@example.com " + term.upper(), title)
            self.assertIn(term, score["matched_keywords"])
            self.assertFalse(any("contact information" in s for s in score["suggestions"]))

    async def test_invalid_resume_payload_and_projectless_cache(self):
        payload = dict(skills=None, experience=[None], projects=[{"technologies": 34}])
        with patch("app.ai.resume_parser.call_llm_json", return_value=payload):
            context = await parse_resume_to_structured_context("Skills\nPython")
        self.assertIn("python", str(context["skills"]).lower())
        collection = AsyncMock()
        collection.find_one.return_value = {"resume_context": context}
        with patch("app.ai.resume_parser.parse_resume_to_structured_context") as parse:
            self.assertEqual(await get_or_create_resume_context(str(ObjectId()), {"resumes": collection}), context)
            parse.assert_not_called()

    async def test_password_reset_invalidates_old_tokens(self):
        user_id = str(ObjectId())
        users = AsyncMock()
        users.find_one.return_value = {"_id": ObjectId(user_id), "token_version": 1}
        with patch("app.services.auth_service.get_database", return_value={"users": users}):
            with self.assertRaises(HTTPException) as error:
                await get_current_user(create_access_token({"user_id": user_id}))
            self.assertEqual(error.exception.status_code, 401)
            user = await get_current_user(create_access_token({"user_id": user_id, "version": 1}))
            self.assertEqual(user["id"], user_id)

    async def test_rest_question_is_read_only(self):
        session = {"status": "active", "questions": [{"id": 1, "question_text": "Selected?"}]}
        with patch("app.routes.interview.get_interview", return_value=session):
            self.assertEqual((await get_next_question("test", {}))["question"], "Selected?")
            session["questions"][0]["answer_text"] = "Done"
            self.assertIsNone((await get_next_question("test", {}))["question"])

    async def turn(self, answer, payload, previous="What did you build?"):
        with patch("app.ai.interview_engine.call_llm_json", return_value=payload):
            return await process_candidate_answer_and_next_question(
                previous, answer, "Developer", "Technical", "Projects", 1, [], {})

    async def test_zero_and_percentage_are_preserved(self):
        result = await self.turn("I built a database.", {
            "next_question": "How did you measure query performance?",
            "answer_analysis": dict(technical_accuracy=0, clarity="85%", relevance=90, completeness=65),
            "detected_topics": None, "missing_concepts": [None], "feedback": {},
        })
        self.assertEqual(result["evaluation"]["correctness"], 0)
        self.assertEqual(result["evaluation"]["clarity"], 85)
        self.assertEqual(result["evaluation"]["completeness"], 65)
        self.assertEqual(result["evaluation"]["improvements"], [])

    async def test_offline_estimates_and_no_duplicate_prompt(self):
        text = "I built this Python project because it reduced waiting time by 20%."
        result = await self.turn(text, {"answer_analysis": "invalid"})
        self.assertNotIn("procurement", result["next_question"])
        retry = await self.turn(text, None, result["next_question"])
        self.assertNotEqual(retry["next_question"], result["next_question"])
        short = await self.turn("No idea", None)
        self.assertLess(short["score"], result["score"])
        with patch("app.ai.interview_scorer.call_llm_json", return_value=None):
            report = await calculate_final_score([result], "Technical", None)
        self.assertTrue(report["feedback"]["estimated"])
        self.assertEqual(report["scores_breakdown"], {"answer_quality": result["score"]})

    def test_pdf_escapes_user_markup(self):
        report = dict(role="R&D <b>", questions=[dict(question_text="What is <div>?", answer_text="x < y && <b>",
                                                     evaluation={"score": 0, "feedback": "Avoid <i>."})],
                      scores_breakdown={"answer_quality": 0}, feedback={"recommendations": "Use <p>."})
        self.assertEqual(generate_pdf_report(report).read(4), b"%PDF")
