from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from bson import ObjectId

from app.routes import auth, interview
from app.schemas.auth import UserLogin


class DashboardSummaryTests(IsolatedAsyncioTestCase):
    async def test_summary_omits_answers_and_keeps_utc_activity(self):
        user_id = ObjectId()
        session_id = ObjectId()
        now = datetime.utcnow()
        db = {"interviews": MagicMock(), "resumes": AsyncMock(), "login_events": MagicMock()}
        db["interviews"].find.return_value.sort.return_value.__aiter__.return_value = [{
            "_id": session_id, "created_at": now, "status": "active",
            "questions": [{"answer_text": "private", "answered_at": now},
                          {"answer_text": "legacy"}, {"answer_text": " "}],
        }]
        db["resumes"].find_one.return_value = {"ats_score": 73}
        db["login_events"].find.return_value.__aiter__.return_value = [{"at": now}]
        with patch.object(interview, "get_database", return_value=db):
            response = await interview.dashboard_summary({"id": str(user_id)})
        query, fields = db["interviews"].find.call_args.args
        self.assertEqual(query, {"user_id": user_id})
        self.assertNotIn("feedback", fields)
        self.assertNotIn("questions.evaluation", fields)
        session, = response["interviews"]
        self.assertEqual(session["id"], str(session_id))
        self.assertNotIn("questions", session)
        self.assertEqual(session["answer_times"], [now.replace(tzinfo=timezone.utc), None])
        self.assertEqual(response["resume"]["ats_score"], 73)
        self.assertEqual(response["logins"], [now.replace(tzinfo=timezone.utc)])

    async def test_login_returns_only_public_profile(self):
        db = {"users": AsyncMock(), "login_events": AsyncMock()}
        db["users"].find_one.return_value = {
            "_id": ObjectId(), "email": "tester@example.com", "first_name": "Test",
            "last_name": "User", "hashed_password": "private", "reset_digest": "private",
        }
        with patch.object(auth, "get_database", return_value=db), patch.object(auth, "verify_password", return_value=True):
            response = await auth.login(UserLogin(email="tester@example.com", password="example"))
        self.assertEqual(set(response["user"].model_dump()), {"id", "email", "first_name", "last_name", "created_at"})
        db["login_events"].insert_one.assert_awaited_once()
