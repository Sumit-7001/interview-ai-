"""Comprehensive tests for the Semi-Adaptive Interview System."""
from copy import deepcopy
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from bson import ObjectId

from app.ai.interview_engine import generate_opening_question, process_candidate_answer_and_next_question
from app.ai.topic_syllabus import (
    MAX_FOLLOWUPS_PER_TOPIC,
    is_similar_question,
    pick_next_topic_question,
    should_force_topic_switch,
)
from app.routes import interview
from app.routes.interview_ws import question_message


class SemiAdaptiveUnitTests(IsolatedAsyncioTestCase):
    def test_followup_limit_and_clarification_cap(self):
        self.assertEqual(should_force_topic_switch(0, 2, "strong", 90), (False, "follow_up_allowed"))
        self.assertEqual(should_force_topic_switch(1, 2, "satisfactory", 75), (False, "follow_up_allowed"))
        self.assertEqual(should_force_topic_switch(1, 1, "strong", 90), (True, "topic_budget_complete"))
        self.assertEqual(should_force_topic_switch(2, 2, "strong", 95), (True, "max_followups_reached"))
        # After 1 clarification on weak / dont_know answer, force moving on
        self.assertEqual(should_force_topic_switch(1, 2, "dont_know", 0), (True, "move_on_after_clarification"))
        self.assertEqual(should_force_topic_switch(1, 2, "weak", 30, estimated=False), (True, "move_on_after_clarification"))
        # Even if caller passes a higher cap, hard limit of 2 applies
        self.assertEqual(should_force_topic_switch(2, 99, "strong", 95), (True, "max_followups_reached"))

    def test_similarity_deduplication(self):
        asked = ["What is the difference between a Stack and a Queue?"]
        self.assertTrue(is_similar_question("What is the difference between a stack and a queue", asked))
        self.assertTrue(is_similar_question("Explain the difference between Stack and Queue?", asked))
        self.assertFalse(is_similar_question("What is Hashing and how do collisions occur?", asked))

    def test_syllabus_picks_distinct_topics_and_styles(self):
        asked = []
        covered = []
        styles = []
        for idx in range(1, 7):
            pick = pick_next_topic_question(
                role="Software Engineer",
                interview_type="Technical",
                company_domain="DSA",
                current_topic=covered[-1] if covered else "",
                covered_main_topics=covered,
                asked_questions=asked,
                difficulty="medium",
                used_styles=styles,
                question_number=idx,
            )
            self.assertNotIn(pick["topic"], covered)
            self.assertFalse(is_similar_question(pick["question"], asked))
            covered.append(pick["topic"])
            asked.append(pick["question"])
            styles.append(pick["style"])
        self.assertEqual(len(set(covered)), 6)
        self.assertGreaterEqual(len(set(styles)), 4)

    async def test_multi_turn_offline_session_switches_topics_and_caps_followups(self):
        user = {"id": str(ObjectId())}
        created_holder = {}
        collection = AsyncMock()
        collection.insert_one.side_effect = lambda doc: created_holder.update(doc=deepcopy(doc), _id=ObjectId()) or type("R", (), {"inserted_id": created_holder["_id"]})()
        collection.find_one.side_effect = lambda *args: {**deepcopy(created_holder["doc"]), "_id": created_holder["_id"]}
        collection.update_one.side_effect = lambda flt, upd: (created_holder["doc"].update(deepcopy(upd["$set"])) or type("U", (), {"matched_count": 1})())

        answers = [
            "A stack is LIFO and a queue is FIFO, used for undo history and task scheduling.",
            "Push, pop, enqueue, and dequeue are O(1) using pointers or dynamic arrays.",
            "Because we only touch the top or front/rear index without shifting elements.",
            "Arrays give contiguous memory and O(1) indexing, while linked lists insert easily.",
            "Hashing maps keys to bucket indices using a hash function for fast lookup.",
            "Binary search divides a sorted array in half each step for O(log n) time.",
            "Linear search scans every element in O(n), while binary search needs sorted data.",
            "OOP organizes code around encapsulation, abstraction, inheritance, and polymorphism.",
            "ACID ensures reliable database transactions across concurrent operations.",
            "Processes have isolated memory while threads share memory inside a process.",
        ]

        with (
            patch.object(interview, "get_database", return_value={"interviews": collection, "resumes": AsyncMock()}),
            patch.object(interview.settings, "MAX_INTERVIEW_QUESTIONS", 10),
            patch("app.ai.interview_engine.call_llm_json", return_value=None),
        ):
            payload = interview.InterviewCreate(role="Software Engineer", experience_level="Mid", interview_type="Technical", company_domain="DSA")
            session = await interview.create_interview(payload, user)
            self.assertEqual(session["questions"][0]["question_kind"], "main_question")
            self.assertEqual(session["followup_count"], 0)

            seen_questions = [session["questions"][0]["question_text"]]
            kinds = ["main_question"]
            topics = [session["current_topic"]]
            followups_seen = [0]

            for q_id, ans in enumerate(answers[:-1], start=1):
                res = await interview.submit_answer(str(created_holder["_id"]), user, q_id, ans, None, None, None)
                self.assertLessEqual(res["followup_count"], MAX_FOLLOWUPS_PER_TOPIC)
                self.assertIn(res["question_kind"], ("follow_up", "new_topic"))
                self.assertNotIn(res["next_question"], seen_questions)
                seen_questions.append(res["next_question"])
                kinds.append(res["question_kind"])
                topics.append(res["current_topic"])
                followups_seen.append(res["followup_count"])

                # WebSocket message stays aligned with HTTP metadata
                ws_msg = question_message(res["next_question_id"], res["next_question"], res, res["question_type"])
                self.assertEqual(ws_msg["question_kind"], res["question_kind"])
                self.assertEqual(ws_msg["followup_count"], res["followup_count"])

        self.assertGreaterEqual(len(set(topics)), 4, f"Expected diverse topics, got: {topics}")
        self.assertNotIn("follow_up", kinds, "No mandatory probe for clear answers")
        self.assertIn("new_topic", kinds)
        self.assertLessEqual(max(followups_seen), 2)
        self.assertEqual(len(seen_questions), len(set(seen_questions)))

    async def test_stubborn_llm_cannot_chain_unlimited_followups(self):
        # LLM tries to keep asking follow-ups on Stack & Queue forever
        stubborn = {
            "answer_analysis": {"relevance": 88, "technical_accuracy": 85, "clarity": 82, "completeness": 80},
            "candidate_behavior": "strong",
            "detected_topics": ["Stack & Queue"],
            "missing_concepts": ["implementation trade-offs"],
            "feedback": "Strong explanation of time complexity.",
            "next_question": "You mentioned O(1) operations — are you assuming an array or linked list?",
            "question_type": "follow_up",
            "question_kind": "follow_up",
            "difficulty": "medium",
            "current_topic": "Stack & Queue",
            "switch_topic": False,
        }
        with patch("app.ai.interview_engine.call_llm_json", return_value=stubborn):
            result = await process_candidate_answer_and_next_question(
                prev_question="Why are push and pop O(1)?",
                candidate_answer="Because elements are added and removed at the top pointer without shifting.",
                role="Software Engineer",
                interview_type="Technical",
                current_topic="Stack & Queue",
                turns_on_topic=3,
                conversation_history=[
                    {"question": "What is the difference between Stack and Queue?", "answer": "LIFO vs FIFO."},
                    {"question": "What are their time complexities?", "answer": "O(1)."},
                ],
                resume_context={},
                topics_discussed=["Stack & Queue"],
                current_difficulty="medium",
                question_number=3,
                company_domain="DSA",
                followup_count=2,
                max_followups_for_topic=2,
                covered_main_topics=["Stack & Queue"],
            )
        # Must force switch to a completely new topic while preserving the LLM's valid grade!
        self.assertTrue(result["switch_topic"])
        self.assertEqual(result["question_kind"], "new_topic")
        self.assertEqual(result["followup_count"], 0)
        self.assertNotEqual(result["current_topic"], "Stack & Queue")
        self.assertNotIn("you mentioned", result["next_question"].lower())
        self.assertEqual(result["evaluation"]["correctness"], 85)
        self.assertFalse(result["evaluation"].get("estimated", False))

    async def test_selective_probes_preserve_grades_and_respect_spacing(self):
        response = {
            "answer_analysis": dict(relevance=90, technical_accuracy=82, completeness=51, clarity=85),
            "candidate_behavior": "vague",
            "missing_concepts": ["selection criteria"],
            "next_question": "Which requirement led you to choose Redis?",
            "question_kind": "follow_up", "switch_topic": False,
        }
        async def turn(answer, history, followup_count=0, **changes):
            with patch("app.ai.interview_engine.call_llm_json", return_value={**response, **changes}):
                return await process_candidate_answer_and_next_question(
                    "Why did you select this cache?", answer, "Developer", "Technical",
                    "Caching", 1 + followup_count, history, {}, followup_count=followup_count,
                    question_number=len(history) + 1,
                )

        partial = "I chose Redis."
        allowed = await turn(partial, [])
        self.assertEqual(allowed["question_kind"], "follow_up")
        self.assertEqual(allowed["max_followups_for_topic"], 1)
        for answer in ("I don't know.", "skip", "জানি না"):
            self.assertEqual((await turn(answer, []))["question_kind"], "new_topic")
        strong = await turn("We needed low latency and shared state.", [],
                            candidate_behavior="strong", answer_analysis={**response["answer_analysis"], "completeness": 95})
        self.assertEqual(strong["question_kind"], "new_topic")
        self.assertNotEqual(strong["next_question"], response["next_question"])
        self.assertEqual(strong["evaluation"]["correctness"], 82)
        self.assertEqual((await turn(partial, [], missing_concepts=[]))["question_kind"], "new_topic")

        # Even if every answer warrants a probe, leave two main questions between probes.
        history = []
        current_kind = "main_question"
        for _ in range(9):
            result = await turn(partial, history, followup_count=int(current_kind == "follow_up"))
            history.append({"question_kind": current_kind})
            current_kind = result["question_kind"]
        kinds = [item["question_kind"] for item in history] + [current_kind]
        self.assertEqual([i for i, kind in enumerate(kinds, 1) if kind == "follow_up"], [2, 5, 8])

        # A resumed session may already contain three more closely spaced probes.
        prior = [{"question_kind": "follow_up" if i in (2, 4, 6) else "new_topic"} for i in range(1, 9)]
        blocked = await turn(partial, prior)
        self.assertEqual(blocked["question_kind"], "new_topic")
        self.assertEqual(blocked["switch_reason"], "interview_followup_limit")

    async def test_weak_answer_gets_one_clarification_then_switches(self):
        with patch("app.ai.interview_engine.call_llm_json", return_value=None):
            # First weak answer on main question (followup_count=0) -> 1 clarification allowed
            first = await process_candidate_answer_and_next_question(
                prev_question="Why did you choose hashing?",
                candidate_answer="I chose hashing.",
                role="Software Engineer",
                interview_type="Technical",
                current_topic="Hashing",
                turns_on_topic=1,
                conversation_history=[],
                resume_context={},
                followup_count=0,
                max_followups_for_topic=2,
                covered_main_topics=["Hashing"],
            )
            self.assertEqual(first["question_kind"], "follow_up")
            self.assertEqual(first["followup_count"], 1)

            # Second weak answer (followup_count=1) -> MUST move on to a new topic
            second = await process_candidate_answer_and_next_question(
                prev_question=first["next_question"],
                candidate_answer="Still not sure.",
                role="Software Engineer",
                interview_type="Technical",
                current_topic="Hashing",
                turns_on_topic=2,
                conversation_history=[{"question": "Why did you choose hashing?", "answer": "I chose hashing."}],
                resume_context={},
                followup_count=1,
                max_followups_for_topic=2,
                covered_main_topics=["Hashing"],
            )
        self.assertTrue(second["switch_topic"])
        self.assertEqual(second["question_kind"], "new_topic")
        self.assertEqual(second["followup_count"], 0)
        self.assertNotEqual(second["current_topic"], "Hashing")

    async def test_resume_based_rotates_projects_after_followup_limit(self):
        resume_ctx = {
            "projects": [
                {"name": "ChatBot Alpha", "technologies": ["Python", "LangChain"]},
                {"name": "InvoiceFlow Beta", "technologies": ["React", "PostgreSQL"]},
            ],
            "skills": {"all_skills": ["Docker", "Redis"]},
        }
        with patch("app.ai.interview_engine.call_llm_json", return_value=None):
            opening = await generate_opening_question("Software Engineer", "Mid", "Resume-Based", resume_ctx)
            self.assertEqual(opening["question_kind"], "main_question")
            result = await process_candidate_answer_and_next_question(
                prev_question=opening["question"],
                candidate_answer="I used PostgreSQL and Docker for deployment.",
                role="Software Engineer",
                interview_type="Resume-Based",
                current_topic="ChatBot Alpha",
                turns_on_topic=2,
                conversation_history=[],
                resume_context=resume_ctx,
                followup_count=1,
                max_followups_for_topic=1,
                covered_main_topics=["ChatBot Alpha"],
            )
        self.assertTrue(result["switch_topic"])
        self.assertEqual(result["question_kind"], "new_topic")
        self.assertEqual(result["current_topic"], "InvoiceFlow Beta")
        self.assertIn("InvoiceFlow Beta", result["next_question"])

    async def test_reworded_behavioral_questions_blocked_as_semantic_repeats(self):
        from app.ai.competency_tracker import identify_competency, is_semantically_repeated

        # All four examples from user report map to the same underlying competency.
        examples = [
            "How do you handle disagreements with teammates?",
            "How do you resolve conflicts?",
            "How does open communication influence your feedback?",
            "How do you handle different opinions?",
        ]
        for q in examples:
            self.assertEqual(identify_competency(q, interview_type="Behavioral"), "Conflict resolution", f"Failed on: {q}")

        # Trying to switch after Conflict resolution to ANY of those rewordings (or overlapping Teamwork) must be rejected!
        for reworded in examples[1:] + ["Tell me about a time you collaborated in a team."]:
            repeated, reason, comp = await is_semantically_repeated(
                candidate_question=reworded,
                asked_questions=[examples[0]],
                interview_type="Behavioral",
                current_competency="Conflict resolution",
                covered_competencies=["Conflict resolution"],
                strict_new_topic=True,
            )
            self.assertTrue(repeated, f"Expected semantic repeat for '{reworded}', got {reason}/{comp}")

        # Stubborn LLM returning reworded conflict question after max follow-ups -> overridden to a new orthogonal competency!
        reworded_llm = {
            "answer_analysis": {"relevance": 85, "technical_accuracy": 85, "clarity": 85, "completeness": 80},
            "candidate_behavior": "strong",
            "detected_topics": ["communication"],
            "missing_concepts": [],
            "feedback": "Good point about staying calm.",
            "next_question": "How do you handle different opinions within a group?",
            "question_type": "new_topic",
            "question_kind": "new_topic",
            "current_topic": "Opinions",
            "competency": "Communication",
            "switch_topic": True,
        }
        with patch("app.ai.interview_engine.call_llm_json", return_value=reworded_llm):
            res = await process_candidate_answer_and_next_question(
                prev_question=examples[0],
                candidate_answer="I listen first, compare facts, and agree on a compromise.",
                role="Software Engineer",
                interview_type="Behavioral",
                current_topic="Conflict resolution",
                current_competency="Conflict resolution",
                turns_on_topic=2,
                conversation_history=[],
                resume_context={},
                followup_count=1,
                max_followups_for_topic=1,
                covered_main_topics=["Conflict resolution"],
                competencies_covered=["Conflict resolution"],
            )
        self.assertTrue(res["switch_topic"])
        self.assertNotIn(res["competency"], ("Conflict resolution", "Teamwork"))
        self.assertNotIn("different opinions", res["next_question"].lower())
        self.assertEqual(res["evaluation"]["correctness"], 85)

    async def test_full_behavioral_session_rotates_distinct_competencies(self):
        from app.ai.competency_tracker import competencies_overlap

        with patch("app.ai.interview_engine.call_llm_json", return_value=None):
            op = await generate_opening_question("Software Engineer", "Mid", "Behavioral", {})
            q = op["question"]
            topic = op["current_topic"]
            comp = op["competency"]
            turns = 1
            fc = 0
            budget = op["max_followups_for_topic"]
            covered_topics = [topic]
            covered_comps = [comp]
            styles = [op["question_style"]]
            history = []
            new_topic_comps = [comp]

            for q_num in range(1, 12):
                res = await process_candidate_answer_and_next_question(
                    prev_question=q,
                    candidate_answer="I aligned with stakeholders, broke down tasks clearly, and measured the outcome.",
                    role="Software Engineer",
                    interview_type="Behavioral",
                    current_topic=topic,
                    current_competency=comp,
                    turns_on_topic=turns,
                    conversation_history=history,
                    resume_context={},
                    question_number=q_num,
                    followup_count=fc,
                    max_followups_for_topic=budget,
                    covered_main_topics=covered_topics,
                    competencies_covered=covered_comps,
                    used_question_styles=styles,
                )
                self.assertLessEqual(res["followup_count"], MAX_FOLLOWUPS_PER_TOPIC)
                if res["question_kind"] == "new_topic":
                    self.assertFalse(
                        competencies_overlap(comp, res["competency"]),
                        f"Consecutive overlapping competencies: {comp} -> {res['competency']}",
                    )
                    new_topic_comps.append(res["competency"])
                history.append({"question": q, "answer": "Sample answer", "topic": topic, "competency": comp, "question_kind": "new_topic" if fc == 0 else "follow_up"})
                q = res["next_question"]
                topic = res["current_topic"]
                comp = res["competency"]
                turns = res["turns_on_topic"]
                fc = res["followup_count"]
                budget = res["max_followups_for_topic"]
                covered_topics = res["covered_main_topics"]
                covered_comps = res["competencies_covered"]
                styles = res["used_question_styles"]

        self.assertGreaterEqual(len(set(new_topic_comps)), 4, f"Expected diverse behavioral competencies, got {new_topic_comps}")

    async def test_embedding_similarity_catches_paraphrase_when_available(self):
        from app.ai import competency_tracker

        with (
            patch.object(competency_tracker.settings, "AI_MOCK_MODE", False),
            patch.object(competency_tracker.settings, "HF_TOKEN", "fake-token"),
            patch.object(competency_tracker, "embed_texts", return_value=[[1.0, 0.0], [0.98, 0.1]]),
        ):
            repeated, reason, _ = await competency_tracker.is_semantically_repeated(
                candidate_question="What happens when you face opposing ideas at work?",
                asked_questions=["Tell me about navigating workplace friction."],
                interview_type="Behavioral",
                strict_new_topic=True,
                cosine_threshold=0.78,
            )
        self.assertTrue(repeated)
        self.assertTrue(reason.startswith("embedding_similarity:"))

