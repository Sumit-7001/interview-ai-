"""
Interview Engine — Dynamic, Resume-Centric Human Interview Intelligence.

This engine transforms the interview into an authentic, human-like dialogue:
1. RESUME-DRIVEN OPENING: Never asks generic 'tell me about yourself'.
   Directly picks a real project or internship from the candidate's resume.
2. ANSWER-AWARE COUNTER-QUESTIONS: Evaluates what the candidate said, detects
   missing concepts, and generates counter-questions drilling into their specific claims.
3. ADAPTIVE BEHAVIOR:
   - "I don't know" / weak → Guides from another angle with a simpler conceptual question.
   - Vague → Asks for a concrete example or individual contribution.
   - Strong → Raises difficulty, asks trade-offs, edge cases, 10x scale.
   - Mentions tech → Drills into that exact technology.
4. TOPIC CONTINUITY: Spends 2-3 turns exploring a project in depth before
   smoothly pivoting to the next resume topic.
"""

import re
import asyncio
import logging
from typing import Any, Dict, List, Optional

from app.ai.llm_service import call_llm_json
from app.ai.prompt_templates import (
    analyst_role, analytics_project, resume_opening_question_prompt,
    counter_question_analysis_prompt,
)
from app.ai.topic_syllabus import (
    MAX_FOLLOWUPS_PER_TOPIC,
    choose_followup_budget,
    is_similar_question,
    pick_next_topic_question,
    pick_preferred_style,
    should_force_topic_switch,
)
from app.ai.competency_tracker import (
    identify_competency,
    is_semantically_repeated,
)

logger = logging.getLogger(__name__)

# ── Authentic TCS Data Analyst Question Bank ──────────────────────────────────
# Extracted from AmbitionBox TCS Data Analyst Interview Guide
TCS_DATA_ANALYST_QUESTIONS = [
    {
        "question": "Can you describe your basic computer skills and analytical toolkit with MS Excel, SQL, and Python for data analysis and enterprise reporting?",
        "topic": "TCS Analytical Toolkit & Data Fundamentals",
        "stage": "analytical_toolkit",
        "category": "Excel & Analytics",
    },
    {
        "question": "What is SAP MM and what are its main functions in enterprise procurement and inventory management?",
        "topic": "SAP MM & Enterprise ERP",
        "stage": "enterprise_erp",
        "category": "Business Analytics",
    },
    {
        "question": "What is the difference between a Purchase Requisition (PR) and a Purchase Order (PO) in enterprise business systems?",
        "topic": "Procurement Lifecycle (PR vs PO)",
        "stage": "procurement_lifecycle",
        "category": "Business Analytics",
    },
    {
        "question": "What is the difference between a Purchase Order (PO) and a Goods Receipt (GR), and how does 3-way matching prevent invoice discrepancies?",
        "topic": "3-Way Matching & Procurement",
        "stage": "procurement_audit",
        "category": "Business Analytics",
    },
    {
        "question": "What is data and what are its main classifications: Structured, Semi-structured, and Unstructured?",
        "topic": "Data Architectures & Classifications",
        "stage": "data_classifications",
        "category": "Data Analysis",
    },
    {
        "question": "What are the key roles & responsibilities of a Data Analyst at TCS when delivering solutions to enterprise clients?",
        "topic": "TCS Data Analyst Responsibilities",
        "stage": "role_responsibilities",
        "category": "Data Analysis",
    },
    {
        "question": "Explain the functions in SQL (Aggregate vs Scalar) and write an example combining both in a single query.",
        "topic": "SQL Functions & Query Design",
        "stage": "sql_functions",
        "category": "SQL & DBMS",
    },
    {
        "question": "What is the difference between Power BI and Tableau: what are the key advantages and limitations of both?",
        "topic": "Power BI vs Tableau",
        "stage": "bi_tools",
        "category": "Power BI & Visualization",
    },
    {
        "question": "What is Row-Level Security (RLS) in Power BI and how do you implement Dynamic RLS using USERPRINCIPALNAME()?",
        "topic": "Power BI Row-Level Security",
        "stage": "bi_security",
        "category": "Power BI & Security",
    },
    {
        "question": "Explain SQL Constraints (Primary Key, Foreign Key, Unique) and types of Joins (Inner, Left, Right, Full Outer).",
        "topic": "SQL Joins & Constraints",
        "stage": "sql_joins",
        "category": "SQL & Relational Models",
    },
    {
        "question": "Write a SQL query to find the 2nd highest salary from an Employee table without using LIMIT or TOP.",
        "topic": "SQL Subqueries & Ranking (DENSE_RANK)",
        "stage": "sql_ranking",
        "category": "SQL & DBMS",
    },
    {
        "question": "How do you perform data cleaning and validation in Python using Pandas (handling missing values, deduplication, IQR outliers)?",
        "topic": "Data Cleaning & Anomaly Detection",
        "stage": "data_cleaning",
        "category": "Python & Pandas",
    },
    {
        "question": "Why do you want to join TCS as a Data Analyst?",
        "topic": "TCS Enterprise Fit & Motivation",
        "stage": "tcs_motivation",
        "category": "HR & Culture",
    },
]


# ── Opening Question Generator ────────────────────────────────────────────────

async def _interview_response(prompt, tokens):
    try:
        return await asyncio.wait_for(call_llm_json(prompt, max_new_tokens=tokens, temperature=0.2), timeout=32)
    except (asyncio.TimeoutError, ValueError, OSError):
        logger.warning("Interview provider unavailable. Using local questions.")
        return None


def _one_question(value):
    """Keep the first complete question from a model-generated multi-part prompt."""
    if not isinstance(value, str):
        return ""
    text = value.strip().strip('"“”')
    first = re.split(r"(?<=\?)\s+", text, maxsplit=1)[0]
    if len(first.split()) > 40:
        first = re.split(r"(?<=[.!])\s+", first)[-1]
    return first if len(first.split()) <= 45 and len(first) <= 360 else ""


async def generate_opening_question(
    role: str,
    experience_level: str,
    interview_type: str,
    resume_context: Dict[str, Any],
    company_domain: Optional[str] = None,
    focus_question: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate the first question of the interview based on resume or domain curriculum.
    Strictly avoids asking web dev questions when interviewing for Data Analyst roles.
    """
    domain_str = (company_domain or "").lower()
    is_data_analyst = analyst_role(role)
    is_tcs = "tcs" in domain_str

    # If focus question explicitly provided (e.g. from Question Bank practice click)
    if focus_question and focus_question.strip():
        clean_fq = focus_question.strip()
        topic = "TCS Data Analyst Assessment" if is_tcs and is_data_analyst else f"{role} Assessment"
        q_type = "tcs_data_analyst" if (is_tcs and is_data_analyst) else "company_curated"
        return {
            "question": clean_fq,
            "current_topic": topic,
            "stage": "question_bank",
            "difficulty": "medium",
            "question_type": q_type,
            "question_kind": "main_question",
            "question_style": "technical",
            "followup_count": 0,
            "max_followups_for_topic": choose_followup_budget(1, role),
            "tts_text": clean_fq,
        }

    # A company or project focus should not turn a people round into a coding test.
    if interview_type in ("HR", "Behavioral"):
        target = f"{role} at {company_domain}" if company_domain else role
        question = (
            f"What draws you to the {target} role, and how does it fit your career goals?"
            if interview_type == "HR" else
            f"Tell me about a time you resolved a disagreement on a team. What did you do, and how would that experience help you as a {role}?"
        )
        topic = "Career goals" if interview_type == "HR" else "Conflict resolution"
        comp = identify_competency(question, interview_type=interview_type, topic_hint=topic)
        return {"question": question, "current_topic": topic, "competency": comp,
                "stage": "opening", "difficulty": "easy", "question_type": interview_type.lower(),
                "question_kind": "main_question", "question_style": "conceptual" if interview_type == "HR" else "scenario",
                "followup_count": 0, "max_followups_for_topic": choose_followup_budget(1, role),
                "tts_text": question}

    if interview_type != "Resume-Based":
        resume_context = {}
    projects = [project for project in (resume_context.get("projects") or [])
                if isinstance(project, dict) and isinstance(project.get("name"), str) and project["name"].strip()]
    experience = resume_context.get("experience", [])
    skills_data = resume_context.get("skills", {})
    all_skills = skills_data.get("all_skills", []) if isinstance(skills_data, dict) else []
    has_resume_data = bool(projects or experience or all_skills)

    # Check for data/analytics relevant projects
    has_data_project = any(analytics_project(p) for p in projects)

    # If candidate is interviewing for TCS Data Analyst and has no dedicated data project in resume,
    # directly use the authentic TCS Data Analyst Question Bank to avoid asking about unrelated web/e-commerce apps!
    if is_tcs and is_data_analyst and not has_data_project and interview_type != "Resume-Based":
        q_first = TCS_DATA_ANALYST_QUESTIONS[0]
        logger.info("Using authentic TCS Data Analyst question bank opener: %s", q_first["question"])
        return {
            "question": q_first["question"],
            "current_topic": q_first["topic"],
            "stage": q_first["stage"],
            "difficulty": "easy",
            "question_type": "tcs_data_analyst",
            "question_kind": "main_question",
            "question_style": "conceptual",
            "followup_count": 0,
            "max_followups_for_topic": choose_followup_budget(1, role),
            "tts_text": q_first["question"],
        }

    # Log opening question context
    logger.info(
        "\n[OPENING QUESTION LLM CONTEXT]\n"
        "Has Resume Data: %s | Has Data Project: %s\n"
        "Projects: %d, Experience: %d, Skills: %d\n"
        "Role: %s | Experience Level: %s | Interview Type: %s | Company Domain: %s\n",
        has_resume_data,
        has_data_project,
        len(projects),
        len(experience),
        len(all_skills),
        role,
        experience_level,
        interview_type,
        company_domain,
    )

    # 1. Try LLM generation
    prompt = resume_opening_question_prompt(
        role=role,
        experience_level=experience_level,
        interview_type=interview_type,
        resume_context=resume_context,
        company_domain=company_domain,
    )
    llm_res = await _interview_response(prompt, 350)

    if llm_res and isinstance(llm_res, dict) and "question" in llm_res:
        q_text = _one_question(llm_res["question"])
        # Safety guard: if LLM still says "I noticed you built" but there is no resume or no data project for DA, reject
        if not has_resume_data and "i noticed you built" in q_text.lower():
            logger.warning(
                "LLM hallucinated a resume-based question despite no resume data. Rejecting. Q=%s",
                q_text[:80]
            )
        elif interview_type != "Resume-Based" and is_data_analyst and any(web_kw in q_text.lower() for web_kw in ["react", "frontend components", "css", "html", "vue"]):
            logger.warning("LLM generated frontend web question for Data Analyst role. Overriding with TCS Data Analyst bank.")
            q_first = TCS_DATA_ANALYST_QUESTIONS[0]
            return {
                "question": q_first["question"],
                "current_topic": q_first["topic"],
                "stage": q_first["stage"],
                "difficulty": "easy",
                "question_type": "tcs_data_analyst" if is_tcs else "data_analyst",
                "question_kind": "main_question",
                "question_style": "conceptual",
                "followup_count": 0,
                "max_followups_for_topic": choose_followup_budget(1, role),
                "tts_text": q_first["question"],
            }
        elif len(q_text) > 15:
            topic = (llm_res.get("target_topic") if isinstance(llm_res.get("target_topic"), str) else None) or (projects[0]["name"] if projects else "Technical Fundamentals")
            q_type = "tcs_data_analyst" if (is_tcs and is_data_analyst) else ("project_opening" if has_resume_data else "general_technical")
            logger.info("Generated opening question (has_resume=%s): %s...", has_resume_data, q_text[:80])
            return {
                "question": q_text,
                "current_topic": topic,
                "stage": "project_overview" if has_resume_data else q_type,
                "difficulty": "easy",
                "question_type": q_type,
                "question_kind": "main_question",
                "question_style": "conceptual" if not has_resume_data else "practical",
                "followup_count": 0,
                "max_followups_for_topic": choose_followup_budget(1, role),
                "tts_text": q_text,
            }

    # 2. Deterministic Fallback
    if interview_type == "Resume-Based":
        if projects:
            topic = projects[0]["name"]
            fallback_q = f"What was one decision you made while building {topic[:90]}, and how did it affect the outcome?"
        elif all_skills:
            topic = all_skills[0]
            fallback_q = f"Your resume lists {topic}. How have you applied it to solve a practical problem?"
        else:
            topic = "Experience"
            fallback_q = "Which experience on your resume best prepared you for this role, and why?"
    elif "tcs" in domain_str and is_data_analyst:
        fallback_q = TCS_DATA_ANALYST_QUESTIONS[0]["question"]
        topic = TCS_DATA_ANALYST_QUESTIONS[0]["topic"]
        q_type = "tcs_data_analyst"
    elif is_data_analyst and not has_data_project:
        fallback_q = "How would you check a sales dataset for missing or duplicate records before reporting revenue?"
        topic = "Data quality"
    elif "tcs" in domain_str:
        fallback_q = "Welcome to the TCS Technical Round! Can you explain the difference between Call by Value and Call by Reference in programming languages, and how memory (Stack vs Heap) is managed?"
        topic = "TCS Core Technical & Memory Management"
        q_type = "company_curated"
    elif "wipro" in domain_str:
        fallback_q = "Welcome to the Wipro Technical Assessment! Can you explain the difference between method overloading and overriding in OOP, and how garbage collection operates in your primary language?"
        topic = "Wipro Core Technical & OOP"
    elif "infosys" in domain_str:
        fallback_q = "Welcome to the Infosys Technical Round! Can you explain how you analyze algorithm complexity with Big-O notation, and how database indexes optimize query execution?"
        topic = "Infosys Technical & Algorithmic Analysis"
    elif "capgemini" in domain_str:
        fallback_q = "Welcome to the Capgemini Technical Round! Can you walk me through the 4 core pillars of Object-Oriented Programming (OOPs) and explain how Polymorphism is implemented with a practical example?"
        topic = "Capgemini OOPs & Technical Fundamentals"
    elif "accenture" in domain_str:
        fallback_q = "Welcome to the Accenture Technical Assessment! Can you explain RESTful API design principles, and how microservices manage state and distributed transactions?"
        topic = "Accenture System Design & API Architecture"
    elif "cognizant" in domain_str:
        fallback_q = "Welcome to the Cognizant Technical Round! Can you walk me through the lifecycle of an application request from client to database, and explain how multi-threading and concurrency are managed?"
        topic = "Cognizant Application Flow & Concurrency"
    elif "dsa" in domain_str or "algorithm" in domain_str:
        fallback_q = "What is the difference between a Stack and a Queue, and what order does each follow?"
        topic = "Stack & Queue"
    elif "dbms" in domain_str or "database" in domain_str:
        fallback_q = "What are ACID properties in a relational database, and why do they matter during concurrent transactions?"
        topic = "Databases & SQL"
    elif "operating system" in domain_str or "os" == domain_str:
        fallback_q = "What is the difference between a Process and a Thread in an operating system?"
        topic = "Operating Systems"
    elif "oop" in domain_str or "object" in domain_str:
        fallback_q = "What is Object-Oriented Programming, and what are its four core pillars?"
        topic = "Object-Oriented Programming"
    elif "web" in domain_str or "frontend" in domain_str:
        fallback_q = "Welcome to the Web Development Track! Can you explain the Critical Rendering Path in modern web browsers, how the DOM is constructed, and state management strategies in modern web apps?"
        topic = "Web Architecture & Frontend Systems"
    elif "machine learning" in domain_str or re.search(r"\b(ml|ai)\b", domain_str):
        fallback_q = "Welcome to the Machine Learning Track! Can you explain the bias-variance tradeoff, how gradient descent optimizes neural weights, and techniques to prevent overfitting?"
        topic = "Machine Learning & Model Optimization"
    elif "python" in domain_str:
        fallback_q = "Welcome to the Python Technical Track! Can you explain Python's Global Interpreter Lock (GIL), memory management via reference counting, and when to use generators vs list comprehensions?"
        topic = "Python Internals & Execution"
    elif "javascript" in domain_str:
        fallback_q = "How does the JavaScript event loop handle a resolved promise and a timer scheduled in the same task?"
        topic = "JavaScript event loop"
    elif "java" in domain_str:
        fallback_q = "Welcome to the Java Technical Track! Can you explain JVM architecture (Heap vs Stack), garbage collection algorithms, and how String immutability is implemented?"
        topic = "Java JVM Architecture & Memory"
    elif "banking" in domain_str or "fintech" in domain_str:
        fallback_q = "Welcome to the Banking & FinTech Domain Track! In financial transaction processing, data integrity is paramount. Can you explain ACID properties and how you handle race conditions during concurrent account transfers?"
        topic = "Banking System Security & ACID Integrity"
    elif has_resume_data:
        # Resume-based fallback
        if projects:
            top_project = projects[0]
            p_name = top_project.get("name", "your project")
            techs = ", ".join(top_project.get("technologies", [])[:3])
            tech_clause = f" using {techs}" if techs else ""
            fallback_q = (
                f"I noticed you built {p_name}{tech_clause}. "
                f"Can you explain the architecture and your personal contribution to it?"
            )
            topic = p_name
        elif experience:
            top_exp = experience[0]
            company = top_exp.get("company") or top_exp.get("role_or_company", "your previous company")
            role_t = top_exp.get("role", role)
            fallback_q = (
                f"I see from your resume that you worked as a {role_t} at {company}. "
                f"Can you walk me through the technical systems and responsibilities you had there?"
            )
            topic = f"{role_t} at {company}"
        else:
            # Skills only — no projects/experience
            skill_list = ", ".join(all_skills[:4])
            fallback_q = (
                f"I can see you have experience with {skill_list}. "
                f"Can you describe a real system or project where you applied these technologies and explain the architecture?"
            )
            topic = "Technical Skills"
    else:
        # No resume at all — general role-specific question
        general_questions = {
            "react": "How do you decide whether state belongs in a component or should be shared with its parent?",
            "python": "When would you choose a generator over a list in Python?",
            "devops": "How would you roll back a failed deployment while keeping the service available?",
            "product manager": "What evidence would you use to prioritize competing requests from customers?",
            "data scientist": "How would you avoid data leakage when evaluating a prediction model?",
            "database": "How would you identify the cause of a slow query before changing an index?",
            "backend": f"Can you walk me through how you would design a scalable REST API for a high-traffic application, including authentication, rate limiting, and database architecture?",
            "frontend": f"Can you explain how you would architect a large React application for maintainability, performance, and scalability?",
            "full stack": f"Can you walk me through the architecture of a full-stack web application — from the frontend to the backend to the database — including how you would handle authentication and state management?",
            "machine learning": f"Can you explain how you would design and deploy a machine learning pipeline from data collection to model serving in production?",
            "data": f"Can you describe how you would build a data pipeline for ingesting, transforming, and analyzing large-scale datasets?",
        }
        role_lower = role.lower()
        fallback_q = next(
            (q for keyword, q in general_questions.items() if keyword in role_lower),
            f"Can you walk me through how you would architect a system for a typical {role} project, covering the key design decisions and trade-offs you would consider?"
        )
        topic = f"{role} System Design"

    return {
        "question": fallback_q,
        "current_topic": topic,
        "stage": "project_overview" if has_resume_data else "general_technical",
        "difficulty": "easy",
        "question_type": "project_opening" if has_resume_data else "general_technical",
        "question_kind": "main_question",
        "question_style": "practical" if has_resume_data else "conceptual",
        "followup_count": 0,
        "max_followups_for_topic": choose_followup_budget(1, role),
        "tts_text": fallback_q,
    }


# ── Intelligent Answer-Driven Counter-Question Heuristic Fallback ────────────

def _heuristic_counter_question(
    prev_question: str,
    candidate_answer: str,
    current_topic: str,
    turns_on_topic: int,
    resume_context: Dict[str, Any],
    topics_discussed: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Intelligent answer-driven counter-question fallback when LLM is offline or invalid.
    Extracts explicit claims, technologies, and reasoning directly from candidate's answer.
    """
    answer_lower = candidate_answer.lower().strip()
    words = candidate_answer.split()
    word_count = len(words)

    # 1. Handle "I don't know" or empty refusal
    dont_know_signals = ["don't know", "dont know", "not sure", "no idea", "forgot", "can't recall", "cant recall"]
    if any(sig in answer_lower for sig in dont_know_signals) or word_count < 3:
        return {
            "candidate_behavior": "dont_know",
            "detected_topics": [],
            "missing_concepts": ["core concept explanation"],
            "feedback": "No problem! Interviews are a discussion. Let's look at this from a different angle.",
            "next_question": f"Let's take a step back on {current_topic}: conceptually, what problem does this approach solve, and what is the primary benefit of using it?",
            "question_type": "pivot_angle",
            "difficulty": "easy",
            "current_topic": current_topic,
            "switch_topic": False,
        }

    # 2. Extract technologies mentioned
    known_techs = [
        "FastAPI", "React", "MongoDB", "Python", "JavaScript", "TypeScript", "Node.js", "Express",
        "Django", "Flask", "PostgreSQL", "MySQL", "Redis", "Docker", "Kubernetes", "WebSockets",
        "GraphQL", "REST", "LangChain", "PyTorch", "TensorFlow", "OpenCV", "Whisper", "Next.js",
        "SQL", "Excel", "Power BI", "Tableau", "Pandas", "NumPy", "DAX", "SAP MM", "SAP",
        "Power Query", "ETL", "Statistics", "Pivot Tables", "VLOOKUP",
    ]
    mentioned_techs = [tech for tech in known_techs if re.search(r'\b' + re.escape(tech.lower()) + r'\b', answer_lower)]

    # 3. Detect explicit claims and conversational intent
    has_sql = re.search(r"\b(sql|joins?|groupby|group by|postgresql|mysql)\b", answer_lower)
    has_bi = any(w in answer_lower for w in ["power bi", "powerbi", "dax"])
    has_excel = any(w in answer_lower for w in ["excel", "vlookup", "pivot table", "pivot", "power query"])
    has_sap = re.search(r"\b(sap|procurement|purchase order|goods receipt|purchase requisition)\b", answer_lower)
    has_cleaning = any(w in answer_lower for w in ["cleaning", "clean", "outlier", "outliers", "missing values", "null", "fillna", "dropna", "iqr"])
    has_async = any(w in answer_lower for w in ["async", "asynchronous", "asyncio"])
    has_realtime = any(w in answer_lower for w in ["real-time", "realtime", "websocket", "streaming"])
    has_backend_choice = any(w in answer_lower for w in ["backend", "server", "api"]) and any(t in answer_lower for t in ["fastapi", "flask", "django", "express", "node"])
    because_match = re.search(r'because\s+(.+)', candidate_answer, re.IGNORECASE)

    next_q = None
    detected = mentioned_techs[:]
    missing = []
    question_type = "counter_question"

    if has_sql:
        next_q = "You mentioned SQL querying. How do you differentiate between Aggregate and Scalar functions in SQL, and when would you use a window function like DENSE_RANK over RANK?"
        detected.append("SQL query optimization")
        missing.append("aggregate vs scalar functions and window ranking")
        question_type = "counter_question"
    elif has_bi:
        next_q = "You highlighted Business Intelligence dashboards. How do you implement Dynamic Row-Level Security (RLS) in Power BI using USERPRINCIPALNAME() for enterprise users?"
        detected.append("Power BI & RLS")
        missing.append("dynamic DAX filtering with USERPRINCIPALNAME")
        question_type = "counter_question"
    elif has_excel:
        next_q = "You mentioned Excel. How do you leverage Pivot Tables and Power Query for automated data cleanup, and what are the advantages of INDEX/MATCH or XLOOKUP over traditional VLOOKUP?"
        detected.append("Advanced Excel Analysis")
        missing.append("data modeling and lookup resilience")
        question_type = "counter_question"
    elif has_sap:
        next_q = "You referred to enterprise procurement. What is the fundamental difference between a Purchase Requisition (PR) and a Purchase Order (PO), and how does 3-way matching operate?"
        detected.append("SAP MM & Procurement")
        missing.append("procurement controls and invoice reconciliation")
        question_type = "counter_question"
    elif has_cleaning:
        next_q = "How do you detect and handle numerical outliers using the Interquartile Range (IQR) method in Python Pandas, and how do you decide whether to impute or drop missing records?"
        detected.append("Data Hygiene & Outlier Treatment")
        missing.append("IQR formula and imputation trade-offs")
        question_type = "counter_question"
    elif has_async:
        next_q = "You mentioned asynchronous APIs. Where did you use asynchronous processing in your project, and what benefit did it provide?"
        detected.append("asynchronous processing")
        missing.append("concurrency handling and non-blocking I/O")
        question_type = "deep_dive"
    elif has_realtime:
        next_q = "You mentioned real-time communication. How did you implement that in your application, and why did you choose WebSockets?"
        detected.append("real-time communication")
        missing.append("socket connection lifecycle and event handling")
        question_type = "deep_dive"
    elif has_backend_choice:
        backend_tech = next((t for t in ["FastAPI", "Django", "Flask", "Express", "Node.js"] if t.lower() in answer_lower), "your backend framework")
        next_q = f"Why did you choose {backend_tech} for the backend?"
        detected.append(backend_tech)
        missing.append(f"architectural rationale for {backend_tech}")
        question_type = "counter_question"
    elif because_match and mentioned_techs:
        tech = mentioned_techs[0]
        reason_clause = because_match.group(1)[:120].strip().rstrip(".")
        next_q = f"You mentioned that {reason_clause}. Why was {tech} a better choice for this in your project compared to alternatives?"
        missing.append(f"evaluation of {tech}")
        question_type = "counter_question"
    elif because_match:
        reason_clause = because_match.group(1)[:120].strip().rstrip(".")
        next_q = f"You mentioned that {reason_clause}. Can you walk through the trade-offs or an edge case of that in {current_topic}?"
        missing.append("trade-offs and edge cases")
        question_type = "counter_question"
    elif mentioned_techs:
        tech = mentioned_techs[0]
        next_q = f"What specific role did {tech} play in {current_topic}, and how did you handle data flow through it?"
        missing.append(f"{tech} architecture")
        question_type = "counter_question"
    else:
        # Quote a key phrase directly when natural; keep phrasing conceptual for CS/syllabus topics.
        key_phrase = " ".join(words[:6]).rstrip(",.")
        if turns_on_topic >= 2:
            next_q = f"What trade-offs or edge cases come up with that approach in {current_topic}?"
        else:
            next_q = f"Building on your point about '{key_phrase}' — why does that work that way in {current_topic}, and what is its time or practical trade-off?"
        missing.append("trade-offs and deeper reasoning")
        question_type = "follow_up"

    return {
        "candidate_behavior": "strong" if word_count > 8 else "satisfactory",
        "detected_topics": list(dict.fromkeys(detected)),
        "missing_concepts": missing,
        "feedback": "Clear explanation acknowledging your technical decisions.",
        "next_question": next_q,
        "question_type": question_type,
        "difficulty": "medium",
        "current_topic": current_topic,
        "switch_topic": False,
    }


# ── Answer Processing & Counter-Question Engine ───────────────────────────────

def _practice_estimate(answer, declined):
    """Measure detail and structure only. This cannot verify correctness."""
    words = set(re.findall(r"\w+", answer.casefold()))
    if declined or len(words) < 3:
        return 0, "Explain the concept in your own words, then give an example."
    signals = [
        (r"\b(because|therefore|so that|instead|since|trade.off)\b", "Explain why you chose this approach."),
        (r"\b(for example|for instance|i used|i built|i led|we used|we built|i implemented)\b", "Give a specific example of what you did."),
        (r"\b(result|reduced|improved|increased|saved|outcome|measured|tested)\b|\d+%", "Describe the result or how you checked it."),
    ]
    tips = [tip for pattern, tip in signals if not re.search(pattern, answer, re.I)]
    score = min(40, 2 * len(words)) + 20 * (len(signals) - len(tips))
    return score, tips[0] if tips else "Review your example for accuracy and explain any trade-offs."


def _validated_turn(data):
    """Treat malformed model responses like an unavailable model."""
    if not isinstance(data, dict) or not isinstance(data.get("answer_analysis"), dict):
        return None
    result = data.copy()
    scores = {}
    for field in ("relevance", "technical_accuracy", "clarity", "completeness"):
        try:
            score = float(str(data["answer_analysis"].get(field)).strip().removesuffix("%"))
        except ValueError:
            return None
        if not 0 <= score <= 100:
            return None
        scores[field] = round(score)
    result["answer_analysis"] = scores
    for field in ("detected_topics", "missing_concepts"):
        values = data.get(field)
        result[field] = [v.strip() for v in values if isinstance(v, str) and v.strip()] if isinstance(values, list) else []
    for field in ("current_topic", "competency", "feedback", "candidate_behavior", "question_type", "question_kind", "question_style", "stage"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            result.pop(field, None)
    if result.get("question_kind") not in ("main_question", "follow_up", "new_topic"):
        result.pop("question_kind", None)
    if data.get("difficulty") not in ("easy", "medium", "hard"):
        result.pop("difficulty", None)
    result["switch_topic"] = data.get("switch_topic") is True
    return result


_FOLLOWUP_THREAD_PATTERNS = re.compile(
    r"^\s*(you mentioned|you noted|you said|you referred|building (directly )?on|based on your|"
    r"following up on|in your previous|why did you choose|elaborate on that|can you elaborate)",
    re.IGNORECASE,
)


def _looks_like_followup(question: str, prev_topic: str) -> bool:
    """Detect when an LLM accidentally stays on the old thread during a mandatory topic switch."""
    if not question:
        return True
    if _FOLLOWUP_THREAD_PATTERNS.search(question):
        return True
    topic_norm = (prev_topic or "").strip().lower()
    if len(topic_norm) >= 4 and topic_norm not in ("technical", "general", "hr", "behavioral"):
        # Only flag if a distinctive multi-word topic phrase repeats directly inside the new question
        if len(topic_norm.split()) >= 2 and topic_norm in question.lower():
            return True
    return False


def _is_obviously_dont_know(answer: str) -> bool:
    lower = (answer or "").strip().lower()
    signals = ("don't know", "dont know", "not sure", "no idea", "forgot", "can't recall", "cant recall", "skip")
    return any(sig in lower for sig in signals) or len(lower.split()) < 3


async def process_candidate_answer_and_next_question(
    prev_question: str,
    candidate_answer: str,
    role: str,
    interview_type: str,
    current_topic: str,
    turns_on_topic: int,
    conversation_history: List[Dict[str, Any]],
    resume_context: Dict[str, Any],
    topics_discussed: Optional[List[str]] = None,
    current_difficulty: str = "medium",
    question_number: int = 2,
    company_domain: Optional[str] = None,
    followup_count: Optional[int] = None,
    max_followups_for_topic: Optional[int] = None,
    covered_main_topics: Optional[List[str]] = None,
    used_question_styles: Optional[List[str]] = None,
    competencies_covered: Optional[List[str]] = None,
    current_competency: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Semi-adaptive interview intelligence pass with semantic competency tracking:
    1. Evaluates the candidate's answer (relevance, accuracy, completeness, clarity).
    2. Identifies the underlying competency/concept of every question (including rewordings).
    3. Tracks follow-up count (strictly capped at MAX_FOLLOWUPS_PER_TOPIC = 2 per main topic).
    4. After 1-2 follow-ups (or 1 clarification on a weak/dont_know answer), automatically
       switches to an unexplored, non-overlapping competency/concept from the domain syllabus.
    5. Prevents exact, near-duplicate, AND semantically repeated questions.
    """
    cleaned_answer = candidate_answer.strip()
    if not cleaned_answer:
        cleaned_answer = "(No response provided)"

    if interview_type != "Resume-Based":
        resume_context = {}
    current_format = next_format = interview_type
    if interview_type == "Mixed":
        formats = ("Technical", "Behavioral", "HR")
        current_format = formats[(question_number - 1) % 3]
        next_format = formats[question_number % 3]

    format_rotation = interview_type == "Mixed" and next_format != current_format

    topics_list = list(topics_discussed or [])
    if current_topic and current_topic not in topics_list:
        topics_list.append(current_topic)

    covered_topics = list(covered_main_topics or [])
    if current_topic and current_topic not in covered_topics:
        covered_topics.append(current_topic)

    active_competency = current_competency or identify_competency(
        prev_question,
        interview_type=interview_type,
        topic_hint=current_topic,
        question_format=current_format,
    )
    covered_comps = list(competencies_covered or [])
    if active_competency and active_competency not in covered_comps:
        covered_comps.append(active_competency)

    # Backfill competencies from conversation history so even old sessions stay deduplicated
    question_competency_log: List[str] = []
    for turn in conversation_history:
        if not isinstance(turn, dict):
            continue
        tq = (turn.get("question") or "").strip()
        if not tq:
            continue
        t_comp = turn.get("competency") or identify_competency(
            tq,
            interview_type=interview_type,
            topic_hint=turn.get("topic"),
        )
        if t_comp and t_comp not in covered_comps and turn.get("question_kind") != "follow_up":
            covered_comps.append(t_comp)
        question_competency_log.append(f"[{t_comp}] {tq}")
    if prev_question:
        question_competency_log.append(f"[{active_competency}] {prev_question}")

    styles_used = list(used_question_styles or [])

    # Explicit follow-up counting (0 = answering main/new-topic Q, 1 = answering 1st follow-up, 2 = answering 2nd follow-up)
    if followup_count is None:
        current_followups = max(0, min(MAX_FOLLOWUPS_PER_TOPIC, int(turns_on_topic or 1) - 1))
    else:
        current_followups = max(0, int(followup_count))

    topic_budget = (
        max(1, min(MAX_FOLLOWUPS_PER_TOPIC, int(max_followups_for_topic)))
        if max_followups_for_topic is not None
        else choose_followup_budget(len(covered_topics), role)
    )

    asked_questions = [
        turn.get("question", "")
        for turn in conversation_history
        if isinstance(turn, dict) and turn.get("question")
    ]
    if prev_question:
        asked_questions.append(prev_question)

    # Decide upfront whether this turn MUST switch to a brand-new topic/competency.
    pre_switch, switch_reason = should_force_topic_switch(
        followup_count=current_followups,
        max_followups_for_topic=topic_budget,
        candidate_behavior="dont_know" if _is_obviously_dont_know(cleaned_answer) else None,
    )
    if format_rotation:
        pre_switch = True
        switch_reason = "format_rotation"

    next_mode = "new_topic" if pre_switch else "follow_up"

    # Pre-select an independent syllabus candidate from an UNEXPLORED, non-overlapping competency
    syllabus_format = next_format if interview_type == "Mixed" else interview_type
    preferred_style = pick_preferred_style(styles_used, turn_index=question_number)
    next_topic_pick = pick_next_topic_question(
        role=role,
        interview_type=syllabus_format,
        company_domain=company_domain,
        current_topic=current_topic,
        covered_main_topics=covered_topics,
        asked_questions=asked_questions,
        difficulty=current_difficulty,
        used_styles=styles_used,
        resume_context=resume_context,
        question_number=question_number,
        current_competency=active_competency,
        competencies_covered=covered_comps,
    )
    suggested_topic = next_format if format_rotation else next_topic_pick["topic"]

    # 1. Try high-intelligence LLM pass
    prompt = counter_question_analysis_prompt(
        prev_question=prev_question,
        candidate_answer=cleaned_answer,
        role=role,
        current_topic=current_topic,
        turns_on_topic=turns_on_topic,
        conversation_history=conversation_history,
        resume_context=resume_context,
        topics_discussed=topics_list,
        current_difficulty=current_difficulty,
        company_domain=company_domain,
        next_format=next_format,
        current_format=current_format,
        next_mode=next_mode,
        followup_count=current_followups,
        max_followups=topic_budget,
        candidate_next_topic=suggested_topic,
        preferred_style=next_topic_pick.get("style", preferred_style),
        covered_main_topics=covered_topics,
        asked_questions=asked_questions,
        competencies_covered=covered_comps,
        question_competency_log=question_competency_log,
    )

    llm_res = _validated_turn(await _interview_response(prompt, 450))

    result = None
    if llm_res and isinstance(llm_res, dict) and "next_question" in llm_res:
        next_q = _one_question(llm_res.get("next_question"))
        generic_resets = [
            "what does your project do",
            "what does the system do",
            "can you explain what this project does",
            "tell me about yourself",
            "what are your strengths",
        ]
        is_generic_reset = any(gr in next_q.lower() for gr in generic_resets)
        repeated = is_similar_question(next_q, asked_questions)
        if len(next_q) > 15 and not repeated and not (is_generic_reset and len(cleaned_answer) > 10):
            result = {**llm_res, "next_question": next_q}
            logger.info("LLM generated %s question: %s...", next_mode, next_q[:80])
        else:
            logger.warning("LLM returned repeated/generic question: %s. Using semi-adaptive fallback.", next_q)

    estimated = llm_res is None
    if not result:
        logger.warning("Using semi-adaptive fallback (mode=%s, reason=%s)", next_mode, switch_reason)
        if pre_switch:
            result = {
                "candidate_behavior": "dont_know" if _is_obviously_dont_know(cleaned_answer) else "satisfactory",
                "detected_topics": [],
                "missing_concepts": [],
                "feedback": "Let's move on to a different topic to cover more ground.",
                "next_question": next_topic_pick["question"],
                "question_type": "new_topic",
                "question_kind": "new_topic",
                "question_style": next_topic_pick["style"],
                "difficulty": current_difficulty,
                "current_topic": next_topic_pick["topic"],
                "switch_topic": True,
            }
        else:
            if next_format in ("HR", "Behavioral"):
                beh_followups = [
                    "What specific action did you take there, and what was the measurable outcome?",
                    "Looking back, what did you learn from that experience that changed how you work today?",
                    "How did the other people involved respond to your approach?",
                    "What would you handle differently if you faced a similar situation again?",
                    "What constraint made that situation hardest to navigate?",
                    "How did you know your decision was the right one at the time?",
                    "What signal told you it was time to adjust your plan?",
                    "Who did you rely on or communicate with to keep things moving forward?",
                ]
                chosen_fu = next(
                    (q for q in beh_followups if not is_similar_question(q, asked_questions)),
                    beh_followups[question_number % len(beh_followups)],
                )
                result = {
                    "candidate_behavior": "dont_know" if _is_obviously_dont_know(cleaned_answer) else "satisfactory",
                    "detected_topics": [],
                    "missing_concepts": ["specific action and outcome"],
                    "feedback": "Thank you for sharing that context.",
                    "next_question": chosen_fu,
                    "question_type": "follow_up",
                    "question_kind": "follow_up",
                    "question_style": "clarification" if _is_obviously_dont_know(cleaned_answer) else "follow_up",
                    "difficulty": current_difficulty,
                    "current_topic": current_topic,
                    "competency": active_competency,
                    "switch_topic": False,
                }
            else:
                result = _heuristic_counter_question(
                    prev_question=prev_question,
                    candidate_answer=cleaned_answer,
                    current_topic=current_topic,
                    turns_on_topic=turns_on_topic,
                    resume_context=resume_context,
                    topics_discussed=topics_list,
                )
                result["question_kind"] = "follow_up"
                result["competency"] = active_competency
                result["question_style"] = (
                    "clarification" if result.get("candidate_behavior") == "dont_know" else "follow_up"
                )

        if interview_type == "Mixed" and next_format == "Technical":
            options = [
                f"What technical trade-off would you expect to face as a {role}?",
                "How would you test your solution before releasing it?",
                "How would you investigate an unexpected drop in performance?",
            ]
            result.update(
                next_question=options[(question_number // 3 - 1) % len(options)],
                current_topic="Technical",
                question_kind="new_topic",
                question_type="new_topic",
                question_style="scenario",
                switch_topic=True,
            )
        elif next_format in ("HR", "Behavioral") and format_rotation:
            prompts = {
                "Behavioral": [
                    "What specific action did you take, and how did the other people involved respond?",
                    "How did you know your approach worked? Give an example of a measurable outcome.",
                    "What would you do differently if you faced a similar challenge again?",
                    "Tell me about a time you adjusted your priorities to help a teammate meet a deadline.",
                    "What feedback did you receive and how did it change your approach?",
                    "How have you handled a mistake that affected someone else?",
                    "How did you communicate the impact and rebuild trust?",
                    "Tell me about a time you had to influence someone without formal authority.",
                    "How did you balance their concerns against your team's goals?",
                ],
                "HR": [
                    "Which skill would you most like to develop in this role, and why?",
                    "What kind of team environment helps you do your best work?",
                    "What motivates you when a project gets difficult?",
                    "How do you prefer to receive feedback from your manager?",
                    "What would you hope to achieve in your first three months?",
                    "What support would help you achieve that goal?",
                    "How do you manage competing expectations at work?",
                    "What would make you want to stay and grow with a company?",
                    "What would you like to ask the hiring manager about the role?",
                ],
            }
            options = prompts[next_format]
            position = (question_number - 1) // 3 if interview_type == "Mixed" else question_number - 1
            chosen_q = options[position % len(options)]
            result.update(
                next_question=chosen_q,
                current_topic=next_format,
                competency=identify_competency(chosen_q, interview_type=next_format),
                missing_concepts=[],
                question_kind="new_topic",
                question_type="new_topic",
                question_style="scenario" if next_format == "Behavioral" else "conceptual",
                switch_topic=True,
            )

    if estimated:
        final_score, tip = _practice_estimate(cleaned_answer, result["candidate_behavior"] == "dont_know")
        result["feedback"] = "Practice estimate based on detail and structure. " + tip
        result["missing_concepts"] = [tip]
        evaluation = {"estimated": True}
    else:
        # A repeated or unusable follow-up does not invalidate a valid evaluation.
        analysis = llm_res["answer_analysis"]
        for key in ("feedback", "detected_topics", "missing_concepts", "candidate_behavior"):
            if key in llm_res:
                result[key] = llm_res[key]
        final_score = round((4 * analysis["technical_accuracy"] + 3 * analysis["relevance"]
                             + 2 * analysis["completeness"] + analysis["clarity"]) / 10)
        evaluation = {
            "relevance": analysis["relevance"], "correctness": analysis["technical_accuracy"],
            "completeness": analysis["completeness"], "clarity": analysis["clarity"],
        }
        if current_format not in ("HR", "Behavioral"):
            evaluation["technical_depth"] = analysis["technical_accuracy"]

    # ── Hard Semi-Adaptive Enforcement (runs AFTER evaluation) ───────────────
    behavior = result.get("candidate_behavior", "satisfactory")
    post_switch, post_reason = should_force_topic_switch(
        followup_count=current_followups,
        max_followups_for_topic=topic_budget,
        candidate_behavior=behavior,
        final_score=final_score,
        estimated=estimated,
    )
    must_switch = pre_switch or post_switch or format_rotation
    effective_reason = switch_reason if pre_switch else (post_reason if post_switch else "llm_switch")

    llm_chose_switch = bool(result.get("switch_topic")) or result.get("question_kind") == "new_topic"
    if must_switch or llm_chose_switch:
        # Verify the question truly switched to a DIFFERENT competency/concept (catches rewordings!)
        candidate_q = result.get("next_question", "")
        candidate_topic = (result.get("current_topic") or "").strip()
        same_topic = candidate_topic.lower() == (current_topic or "").strip().lower()
        stayed_on_thread = (
            not format_rotation
            and (same_topic or _looks_like_followup(candidate_q, current_topic))
        )
        if not estimated and not format_rotation:
            sem_repeat, sem_reason, detected_comp = await is_semantically_repeated(
                candidate_question=candidate_q,
                asked_questions=asked_questions,
                interview_type=syllabus_format,
                candidate_topic=result.get("competency") or candidate_topic,
                current_competency=active_competency,
                covered_competencies=covered_comps,
                question_format=next_format,
                strict_new_topic=True,
            )
        else:
            sem_repeat, sem_reason = False, "syllabus_verified"
            detected_comp = result.get("competency") or identify_competency(
                candidate_q, interview_type=syllabus_format, topic_hint=candidate_topic, question_format=next_format,
            )
        if stayed_on_thread or is_similar_question(candidate_q, asked_questions) or (not format_rotation and sem_repeat):
            logger.info(
                "Semi-adaptive engine replacing repeated/overlapping topic (%s | %s): %s -> %s",
                effective_reason, sem_reason, active_competency, next_topic_pick.get("competency", next_topic_pick["topic"]),
            )
            result["next_question"] = next_topic_pick["question"]
            result["current_topic"] = next_topic_pick["topic"]
            result["competency"] = next_topic_pick.get("competency", next_topic_pick["topic"])
            result["question_style"] = next_topic_pick["style"]
        else:
            result["competency"] = detected_comp or result.get("competency") or candidate_topic
        if format_rotation:
            result["current_topic"] = next_format
        elif not result.get("current_topic") or result["current_topic"].lower() == (current_topic or "").lower():
            result["current_topic"] = next_topic_pick["topic"]
            result["competency"] = next_topic_pick.get("competency", next_topic_pick["topic"])
        result["switch_topic"] = True
        result["question_kind"] = "new_topic"
        result["question_type"] = "new_topic"
        result["question_style"] = result.get("question_style") or next_topic_pick["style"]
    else:
        # Valid follow-up within the allowed 1-2 limit — still guard against mere rephrasing
        candidate_q = result.get("next_question", "")
        if is_similar_question(candidate_q, asked_questions):
            result["next_question"] = (
                "Could you share a concrete example of the action you took and its outcome?"
                if next_format in ("HR", "Behavioral")
                else "What trade-off or edge case matters most with that approach?"
            )
        result["switch_topic"] = False
        result["question_kind"] = "follow_up"
        if not result.get("question_type") or result["question_type"] == "new_topic":
            result["question_type"] = "clarification" if behavior in ("dont_know", "weak", "vague") else "follow_up"
        result["question_style"] = result.get("question_style") or (
            "clarification" if behavior in ("dont_know", "weak", "vague") else "follow_up"
        )
        result["current_topic"] = current_topic
        result["competency"] = active_competency

    # TCS Data Analyst Track Alignment Guard:
    domain_str = (company_domain or "").lower()
    is_data_analyst = analyst_role(role)
    is_tcs = "tcs" in domain_str

    if is_tcs and is_data_analyst and next_format == "Technical":
        curr_next_q = (result.get("next_question") or "").lower()
        is_off_topic_web = any(w in curr_next_q for w in ["react", "frontend", "html", "css", "websocket", "fastapi", "vue", "django", "express"])
        if is_off_topic_web or result.get("switch_topic"):
            if is_off_topic_web or not result.get("current_topic") or result["current_topic"].lower() == (current_topic or "").lower():
                result["next_question"] = next_topic_pick["question"]
                result["current_topic"] = next_topic_pick["topic"]
                result["question_type"] = "tcs_data_analyst"
                result["question_kind"] = "new_topic"
                result["question_style"] = next_topic_pick["style"]
                result["switch_topic"] = True

    # Final anti-duplicate guard (exact + near-duplicate)
    if is_similar_question(result.get("next_question", ""), asked_questions):
        if result["question_kind"] == "new_topic":
            result["next_question"] = next_topic_pick["question"]
            result["current_topic"] = next_topic_pick["topic"]
            result["question_style"] = next_topic_pick["style"]
        else:
            if next_format in ("HR", "Behavioral"):
                alternatives = [
                    "What made that approach work well for you?",
                    "How did you measure whether your action actually helped?",
                    "What would you do differently if this happened again?",
                    "What was the hardest trade-off you had to balance there?",
                    "How did you communicate your reasoning to others involved?",
                    "What did you learn about yourself from that moment?",
                    "How has that experience shaped how you handle similar situations now?",
                    "What support or feedback helped you move forward?",
                ]
            else:
                alternatives = [
                    "What alternative approach did you consider, and why did you rule it out?",
                    "How would you verify that your approach works in an edge case?",
                    "What was the most difficult part of implementing this solution?",
                    "How would your design change if usage grew tenfold?",
                    "Which metric would tell you that your changes helped?",
                    "How would you explain the trade-offs to a nontechnical teammate?",
                    "What would you change if you could start this project again?",
                    "What could go wrong in production and how would you detect it?",
                    "What is another example where you used this skill?",
                ]
            result["next_question"] = next(
                (q for q in alternatives if not is_similar_question(q, asked_questions)),
                next_topic_pick["question"],
            )

    # Determine next topic tracking, competency tracking, follow-up count, and style tracking
    switch_topic = bool(result.get("switch_topic", False))
    new_topic = result.get("current_topic", current_topic)
    next_competency = result.get("competency") or identify_competency(
        result["next_question"],
        interview_type=syllabus_format,
        topic_hint=new_topic,
        question_format=next_format,
    )
    next_question_kind = "new_topic" if switch_topic else "follow_up"
    next_question_style = result.get("question_style") or ("conceptual" if switch_topic else "follow_up")

    updated_covered_main = list(covered_topics)
    updated_covered_comps = list(covered_comps)
    if switch_topic:
        next_turns = 1
        next_followup_count = 0
        if new_topic and new_topic not in updated_covered_main:
            updated_covered_main.append(new_topic)
        if next_competency and next_competency not in updated_covered_comps:
            updated_covered_comps.append(next_competency)
        next_max_followups = choose_followup_budget(len(updated_covered_main), role)
    else:
        next_turns = turns_on_topic + 1
        next_followup_count = min(MAX_FOLLOWUPS_PER_TOPIC, current_followups + 1)
        next_max_followups = topic_budget

    updated_used_styles = list(styles_used)
    if next_question_style:
        updated_used_styles.append(next_question_style)

    # Update topics_discussed
    updated_topics = list(topics_list)
    for topic_item in result.get("detected_topics", []):
        if topic_item and topic_item not in updated_topics:
            updated_topics.append(topic_item)
    if new_topic and new_topic not in updated_topics:
        updated_topics.append(new_topic)

    levels = ["easy", "medium", "hard"]
    level = levels.index(current_difficulty) if current_difficulty in levels else 1
    if behavior == "dont_know" or (not estimated and final_score < 45):
        level = max(0, level - 1)
    elif not estimated and final_score >= 80:
        level = min(2, level + 1)
    next_diff = levels[level]
    evaluation["format"] = current_format

    return {
        # Evaluation component (compatible with reporting & DB)
        "evaluation": {
            "score": final_score,
            "final_score": final_score,
            **evaluation,
            "feedback": result.get("feedback", "Review your answer against the question and include a concrete example."),
            "strengths": result.get("detected_topics", []),
            "improvements": result.get("missing_concepts", []),
        },
        "score": final_score,
        "feedback": result.get("feedback", "Review your answer against the question and include a concrete example."),
        "detected_topics": result.get("detected_topics", []),
        "missing_concepts": result.get("missing_concepts", []),
        "candidate_behavior": behavior,

        # Semi-Adaptive Next Question component
        "next_question": result["next_question"],
        "question_type": result.get("question_type", next_question_kind),
        "question_kind": next_question_kind,
        "question_style": next_question_style,
        "competency": next_competency,
        "difficulty": next_diff,
        "current_topic": new_topic,
        "turns_on_topic": next_turns,
        "followup_count": next_followup_count,
        "max_followups_for_topic": next_max_followups,
        "topics_discussed": updated_topics,
        "covered_main_topics": updated_covered_main,
        "competencies_covered": updated_covered_comps,
        "used_question_styles": updated_used_styles,
        "switch_topic": switch_topic,
        "switch_reason": effective_reason if switch_topic else "follow_up_allowed",
        "tts_text": result["next_question"],
    }
