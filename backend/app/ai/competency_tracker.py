"""
Semantic Topic & Competency Tracking for InterviewAI.

Identifies the underlying competency/concept tested by every question — even when
rephrased with completely different wording — using:
  1. Rich synonym & concept pattern taxonomy (works 100% offline, deterministic, zero latency)
  2. Optional embedding cosine similarity via the existing BGE embedding service
     (`app.ai.embedding_service`) when configured and reachable.

Ensures:
  - Behavioral / HR interviews rotate across all 12 core competencies without repeating
    or jumping between semantically overlapping clusters (e.g., Conflict resolution vs Teamwork).
  - Technical interviews rotate across distinct technical concepts instead of rephrasing
    the same concept with different words.
"""

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from app.ai.embedding_service import cosine_similarity, embed_texts
from app.config import settings

logger = logging.getLogger(__name__)

# ── Behavioral / HR Competency Taxonomy (12 Core Competencies) ───────────────

BEHAVIORAL_COMPETENCIES: Tuple[str, ...] = (
    "Leadership",
    "Problem-solving",
    "Adaptability",
    "Time management",
    "Decision-making",
    "Technical learning",
    "Teamwork",
    "Conflict resolution",
    "Creativity",
    "Handling pressure",
    "Career goals",
    "Strengths and weaknesses",
)

# Keywords & semantic phrases that map differently worded questions to the SAME competency.
_BEHAVIORAL_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Conflict resolution": (
        r"\bconflict(s|ing)?\b",
        r"\bdisagree(ment|ments|d)?\b",
        r"\bdifferent opinion(s)?\b",
        r"\bopposing view(s|point|points)?\b",
        r"\bdiffering view(s|point|points)?\b",
        r"\bclash(es|ed|ing)?\b",
        r"\bdispute(s)?\b",
        r"\bfriction\b",
        r"\bargument(s)?\b",
        r"\btension(s)?\b",
        r"\bpush ?back\b",
        r"\bresolv(e|ed|ing) (a |an )?(issue|dispute|difference|tension)\b",
        r"\bsee eye to eye\b",
        r"\bdifficult (colleague|coworker|teammate|stakeholder|person)\b",
        r"\bfeedback.*(open communication|disagree|conflict|tension)\b",
        r"\bopen communication.*feedback\b",
        r"\bmediate|mediation|compromise|common ground\b",
        r"\brebuild trust\b",
    ),
    "Teamwork": (
        r"\bteamwork\b",
        r"\bcollaborat(e|ed|ion|ive|ing)\b",
        r"\bwork(ing|ed)? (together|with others|in a team|across teams)\b",
        r"\bcross[- ]functional\b",
        r"\bsupport(ed|ing)? a (teammate|colleague|peer)\b",
        r"\bgroup project\b",
        r"\bshared goal\b",
        r"\bhelp(ed|ing)? a teammate\b",
        r"\bteam environment\b",
    ),
    "Leadership": (
        r"\bleadership\b",
        r"\bled (a|the|your) (team|project|initiative|effort|group)\b",
        r"\bmentor(ed|ing)?\b",
        r"\bcoach(ed|ing)?\b",
        r"\binfluenc(e|ed|ing) (others|someone|stakeholders|a team)\b",
        r"\bwithout formal authority\b",
        r"\bdelegat(e|ed|ing|ion)\b",
        r"\btook (charge|the lead|initiative)\b",
        r"\bguid(e|ed|ing) (a |the )?(junior|teammate|team)\b",
        r"\bunblock(ed|ing)? (a |the )?(colleague|team)\b",
    ),
    "Problem-solving": (
        r"\bproblem[- ]?solv(e|ing)\b",
        r"\broot cause\b",
        r"\bobstacle(s)?\b",
        r"\bchalleng(e|ing) problem\b",
        r"\bcomplex (problem|issue|bug|challenge)\b",
        r"\btroubleshoot(ing)?\b",
        r"\bdebug(ged|ging)?\b",
        r"\bfigure(d)? out\b",
        r"\bproactively identified\b",
        r"\bprevented a .*problem\b",
        r"\bsolved a (difficult|tough|unexpected)\b",
    ),
    "Adaptability": (
        r"\badapt(able|ability|ed|ing)?\b",
        r"\bflexib(le|ility)\b",
        r"\bchang(e|ed|ing) (requirements|direction|plan|scope|priorities)\b",
        r"\bpivot(ed|ing)?\b",
        r"\bambiguous|ambiguity\b",
        r"\buncertain(ty)?\b",
        r"\bunexpected change\b",
        r"\badjust(ed|ing)? (your|to a) (approach|plan|environment)\b",
        r"\bnew environment\b",
        r"\bcurveball\b",
    ),
    "Time management": (
        r"\btime management\b",
        r"\bprioritiz(e|ed|ing|ation)\b",
        r"\bcompeting (deadlines|tasks|requests|priorities|expectations)\b",
        r"\bmultiple (deadlines|projects|tasks)\b",
        r"\bdeadline(s)?\b",
        r"\bjuggle|juggling\b",
        r"\bschedule|scheduling\b",
        r"\bon time\b",
        r"\bmanage your time\b",
        r"\bscope down|trade off.*time\b",
    ),
    "Decision-making": (
        r"\bdecision[- ]?mak(e|ing)\b",
        r"\btough decision\b",
        r"\bdifficult choice\b",
        r"\bjudgment call\b",
        r"\btrade[- ]?off(s)?\b",
        r"\bincomplete information\b",
        r"\bweighed (options|alternatives|pros and cons)\b",
        r"\bdecided (between|against|to)\b",
        r"\bdata[- ]driven decision\b",
        r"\brisky decision\b",
    ),
    "Technical learning": (
        r"\btechnical learning\b",
        r"\blearn(ed|ing)? (a )?(new|unfamiliar) (technology|tool|language|framework|skill|concept)\b",
        r"\bkeep (your )?skills up to date\b",
        r"\bup[- ]?skill\b",
        r"\bself[- ]taught\b",
        r"\bramp(ed)? up quickly\b",
        r"\bpicked up a new\b",
        r"\bmaster(ed|ing)? a new\b",
    ),
    "Creativity": (
        r"\bcreativ(e|ity)\b",
        r"\binnovat(e|ed|ive|ion)\b",
        r"\bout(side)?[- ]of[- ]the[- ]box\b",
        r"\bunconventional\b",
        r"\bnovel (solution|approach|idea)\b",
        r"\boriginal idea\b",
        r"\bbrainstorm\b",
        r"\binvent(ed|ive)?\b",
        r"\bcreative (way|approach|solution)\b",
    ),
    "Handling pressure": (
        r"\b(handling|under|high) pressure\b",
        r"\bstress(ful)?\b",
        r"\btight (timeline|deadline|time)\b",
        r"\bcrisis\b",
        r"\burgent|emergency\b",
        r"\bcrunch\b",
        r"\bcalm under\b",
        r"\boverwhelmed\b",
        r"\bburnout\b",
        r"\bhigh[- ]stakes\b",
        r"\bextreme time pressure\b",
    ),
    "Career goals": (
        r"\bcareer goal(s)?\b",
        r"\bthree to five years|3[- ]5 years|five years|long[- ]term\b",
        r"\bwhere do you see yourself\b",
        r"\bwhat draws you to\b",
        r"\bwhy (this role|do you want to join|this company|interested in this)\b",
        r"\bfirst (three months|90 days)\b",
        r"\bgrow (in|with) this role\b",
        r"\bmotivat(e|es|ion)\b",
        r"\bexcites you (most )?about\b",
    ),
    "Strengths and weaknesses": (
        r"\bstrength(s)?\b",
        r"\bweakness(es)?\b",
        r"\barea (you are|to) (actively )?improv(e|ing)\b",
        r"\bgrowth area\b",
        r"\bmistake(s)? (you made|at work)\b",
        r"\bfail(ure|ed)\b",
        r"\bself[- ]?awareness\b",
        r"\bconstructive feedback\b",
        r"\bcritical feedback\b",
        r"\bwhat (kind of )?feedback.*change\b",
        r"\bmost proud of\b",
        r"\blessons learned\b",
    ),
}

# Overlapping competency clusters: right after asking one competency, prefer switching
# outside the same cluster so consecutive independent questions feel genuinely distinct.
_OVERLAPPING_CLUSTERS: List[Set[str]] = [
    {"Conflict resolution", "Teamwork"},
    {"Time management", "Handling pressure"},
]

# ── Technical Concept Signatures (semantic grouping across rewordings) ───────

_TECHNICAL_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Stack & Queue": (r"\bstack(s)?\b", r"\bqueue(s)?\b", r"\blifo\b", r"\bfifo\b", r"\bdeque\b", r"\benqueue\b", r"\bpush\b.*\bpop\b"),
    "Arrays & Linked Lists": (r"\barray(s)?\b", r"\blinked list(s)?\b", r"\bdoubly linked\b", r"\bsingly linked\b", r"\bcycle.*linked\b", r"\bcache locality\b"),
    "Hashing": (r"\bhash(ing|map|table)?\b", r"\bcollision(s)?\b", r"\bopen addressing\b", r"\bchaining\b", r"\bconsistent hash"),
    "Searching & Sorting": (r"\bbinary search\b", r"\blinear search\b", r"\bmerge ?sort\b", r"\bquick ?sort\b", r"\bbubble ?sort\b", r"\binsertion ?sort\b", r"\bstable sort\b", r"\bsorting algorithm"),
    "Trees & Graphs": (r"\bbinary (search )?tree\b", r"\bbst\b", r"\bavl\b", r"\bb[- ]?tree\b", r"\bgraph(s)?\b", r"\bbfs\b", r"\bdfs\b", r"\btopological\b", r"\bdijkstra\b", r"\btraversal"),
    "Recursion & Dynamic Programming": (r"\brecurs(ion|ive)\b", r"\bbase case\b", r"\bdynamic programming\b", r"\bmemoiz(e|ation)\b", r"\btabulation\b", r"\bstack overflow\b"),
    "Object-Oriented Programming": (r"\boop(s)?\b", r"\bobject[- ]oriented\b", r"\bencapsulation\b", r"\babstraction\b", r"\binheritance\b", r"\bpolymorphism\b", r"\bsolid\b", r"\bliskov\b", r"\boverloading\b", r"\boverriding\b", r"\babstract class\b"),
    "Databases & SQL": (r"\bsql\b", r"\bacid\b", r"\bjoin(s)?\b", r"\bnormaliz(e|ation)\b", r"\bprimary key\b", r"\bforeign key\b", r"\bisolation level\b", r"\bindex(ing|es)?\b", r"\bwindow function\b", r"\bdense_rank\b", r"\btransaction(s)?\b", r"\bdbms\b", r"\bpostgres|mysql|nosql\b"),
    "Operating Systems": (r"\bprocess(es)?\b.*\bthread(s)?\b", r"\bdeadlock\b", r"\bcoffman\b", r"\bvirtual memory\b", r"\bpaging\b", r"\bmutex\b", r"\bsemaphore\b", r"\bcontext switch\b", r"\bthrashing\b", r"\bscheduling\b"),
    "Computer Networks": (r"\btcp\b", r"\budp\b", r"\bhttp/?[123]?\b", r"\bdns\b", r"\btls\b", r"\bhttps\b", r"\bosi\b", r"\bthree[- ]way handshake\b", r"\bcongestion control\b"),
    "System Design": (r"\bhorizontal scaling\b", r"\bvertical scaling\b", r"\bload balanc", r"\brate limit", r"\burl shortener\b", r"\bcap theorem\b", r"\bdistributed\b", r"\bmicroservice"),
    "React Rendering & Virtual DOM": (r"\bvirtual dom\b", r"\breconcil", r"\breact fiber\b", r"\bkey prop\b", r"\bre[- ]render"),
    "React Hooks & Lifecycle": (r"\buseeffect\b", r"\buselayouteffect\b", r"\buseref\b", r"\busememo\b", r"\busecallback\b", r"\brules of hooks\b", r"\bstale closure\b"),
    "JavaScript Event Loop & Async": (r"\bevent loop\b", r"\bmicrotask\b", r"\bmacrotask\b", r"\bpromise(s)?\b", r"\basync/?await\b", r"\bclosure(s)?\b", r"\bdebounce\b"),
    "State Management": (r"\bprop drilling\b", r"\bredux\b", r"\bzustand\b", r"\bcontext api\b", r"\boptimistic ui\b", r"\bstate management\b"),
    "CSS Layout & Accessibility": (r"\bflexbox\b", r"\bcss grid\b", r"\bsemantic html\b", r"\baccessib(le|ility)\b", r"\bwcag\b", r"\bstacking context\b", r"\bz[- ]index\b"),
    "Web Performance & Core Web Vitals": (r"\bcore web vitals\b", r"\blcp\b", r"\bcls\b", r"\binp\b", r"\bcode splitting\b", r"\blazy load", r"\bcritical rendering path\b"),
    "Web Security & TypeScript": (r"\bxss\b", r"\bcsrf\b", r"\bcors\b", r"\bcsp\b", r"\bsql injection\b", r"\btypescript\b", r"\bdiscriminated union"),
    "REST API Design": (r"\brest(ful)? api\b", r"\bidempoten", r"\bpagination\b", r"\bapi version", r"\bgraphql\b", r"\bgrpc\b"),
    "Authentication & Authorization": (r"\bauthenticat", r"\bauthoriz", r"\bjwt\b", r"\brbac\b", r"\bbcrypt\b", r"\bargon2\b", r"\brefresh token\b", r"\bsession\b"),
    "Caching & Performance": (r"\bredis\b", r"\bcache[- ]aside\b", r"\bcache invalidat", r"\bcache stampede\b", r"\bthundering herd\b", r"\beviction\b", r"\bwrite[- ]through\b"),
    "Concurrency & Async I/O": (r"\bi/o[- ]bound\b", r"\bcpu[- ]bound\b", r"\brace condition\b", r"\bconnection pool", r"\bbackpressure\b", r"\bgil\b", r"\bglobal interpreter lock\b"),
    "Microservices & Messaging": (r"\bmessage queue\b", r"\bdead[- ]letter\b", r"\bcircuit breaker\b", r"\bsaga pattern\b", r"\btwo[- ]phase commit\b", r"\b2pc\b"),
    "Observability & Reliability": (r"\bobservability\b", r"\bcorrelation id\b", r"\bliveness\b", r"\breadiness\b", r"\bp95\b", r"\bp99\b", r"\bgraceful shutdown\b"),
    "Containers & Orchestration": (r"\bdocker\b", r"\bkubernetes\b", r"\bpod(s)?\b", r"\bcrashloopbackoff\b", r"\brolling update\b"),
    "CI/CD & Deployment Strategies": (r"\bci/?cd\b", r"\bblue[- ]green\b", r"\bcanary\b", r"\bterraform\b", r"\binfrastructure as code\b"),
    "Data Quality & Cleaning": (r"\bmissing value", r"\bduplicate\b", r"\bimput", r"\boutlier", r"\biqr\b", r"\bdata clean", r"\bdata quality\b", r"\bpandas\b"),
    "Excel & Spreadsheets": (r"\bpivot table", r"\bvlookup\b", r"\bxlookup\b", r"\bindex/match\b", r"\bpower query\b", r"\bexcel\b"),
    "Data Visualization & BI": (r"\bpower bi\b", r"\btableau\b", r"\brow[- ]level security\b", r"\brls\b", r"\bstar schema\b", r"\bbar chart\b", r"\bdashboard\b", r"\bdax\b"),
    "Statistics Fundamentals": (r"\bp[- ]value\b", r"\bmedian\b.*\bmean\b", r"\bcorrelation\b.*\bcausation\b", r"\bsampling bias\b", r"\ba/b test\b", r"\bparadox\b"),
    "SAP MM & Enterprise ERP": (r"\bsap mm\b", r"\bpurchase requisition\b", r"\bpurchase order\b", r"\bgoods receipt\b", r"\b3[- ]way match"),
    "Bias-Variance Tradeoff": (r"\bbias[- ]variance\b", r"\boverfit", r"\bunderfit", r"\bbagging\b", r"\bboosting\b"),
    "Model Evaluation Metrics": (r"\bprecision\b", r"\brecall\b", r"\bf1\b", r"\broc[- ]auc\b", r"\bmae\b", r"\brmse\b"),
    "Optimization & Regularization": (r"\bgradient descent\b", r"\blearning rate\b", r"\bl1\b|\blasso\b", r"\bl2\b|\bridge\b", r"\bregulariz"),
    "Data Leakage & Feature Engineering": (r"\bdata leakage\b", r"\bfeature (engineering|scaling|drift)\b", r"\bconcept drift\b"),
}


# ── Competency Classification ────────────────────────────────────────────────

def _score_signatures(text: str, signatures: Dict[str, Tuple[str, ...]]) -> List[Tuple[str, int]]:
    low = (text or "").lower()
    if not low.strip():
        return []
    scored = []
    for label, patterns in signatures.items():
        hits = sum(1 for pat in patterns if re.search(pat, low, re.I))
        if hits:
            scored.append((label, hits))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored


def identify_competency(
    question_text: str,
    interview_type: str = "Technical",
    topic_hint: Optional[str] = None,
    question_format: Optional[str] = None,
) -> str:
    """
    Identify the underlying competency (behavioral/HR) or core concept (technical)
    tested by a question — even when phrased differently.
    """
    fmt = (question_format or interview_type or "Technical").strip()
    combined = f"{topic_hint or ''} {question_text or ''}".strip()

    if fmt in ("HR", "Behavioral"):
        # Check topic_hint first if it's already a known canonical competency
        if topic_hint:
            for comp in BEHAVIORAL_COMPETENCIES:
                if comp.lower() == topic_hint.strip().lower():
                    return comp
        # Score behavioral signatures against the question text first (prevents mislabeling by hint)
        q_scores = _score_signatures(question_text, _BEHAVIORAL_SIGNATURES)
        if q_scores:
            return q_scores[0][0]
        hint_scores = _score_signatures(combined, _BEHAVIORAL_SIGNATURES)
        if hint_scores:
            return hint_scores[0][0]
        if topic_hint and topic_hint.strip().lower() not in ("hr", "behavioral", "general", "opening"):
            return topic_hint.strip()
        return "Career goals" if fmt == "HR" else "Problem-solving"

    # Technical / Full-Stack / Data / Resume-Based
    q_scores = _score_signatures(question_text, _TECHNICAL_SIGNATURES)
    if q_scores:
        return q_scores[0][0]
    hint_scores = _score_signatures(combined, _TECHNICAL_SIGNATURES)
    if hint_scores:
        return hint_scores[0][0]
    if topic_hint and topic_hint.strip():
        return topic_hint.strip()
    return "Technical Fundamentals"


def get_related_competencies(competency: str) -> Set[str]:
    """Return competencies in the same overlapping semantic cluster as `competency`."""
    related = {competency}
    comp_low = (competency or "").strip().lower()
    for cluster in _OVERLAPPING_CLUSTERS:
        if any(c.lower() == comp_low for c in cluster):
            related.update(cluster)
    return related


def competencies_overlap(comp_a: str, comp_b: str) -> bool:
    """True if two competency/concept labels represent the same or tightly overlapping skill."""
    a = (comp_a or "").strip().lower()
    b = (comp_b or "").strip().lower()
    if not a or not b:
        return False
    if a == b:
        return True
    related_a = {c.lower() for c in get_related_competencies(comp_a)}
    return b in related_a


def is_competency_covered(
    competency: str,
    covered_competencies: Sequence[str],
    check_cluster: bool = False,
) -> bool:
    """Check whether a competency (or optionally its overlapping cluster) was already covered."""
    comp_low = (competency or "").strip().lower()
    if not comp_low:
        return False
    for seen in covered_competencies:
        s_low = (seen or "").strip().lower()
        if not s_low:
            continue
        if comp_low == s_low:
            return True
        if check_cluster and competencies_overlap(competency, seen):
            return True
    return False


# ── Semantic Duplicate Detection (Offline Competency + Optional BGE Embeddings) ──

async def is_semantically_repeated(
    candidate_question: str,
    asked_questions: Sequence[str],
    interview_type: str = "Technical",
    candidate_topic: Optional[str] = None,
    current_competency: Optional[str] = None,
    covered_competencies: Optional[Sequence[str]] = None,
    question_format: Optional[str] = None,
    strict_new_topic: bool = True,
    cosine_threshold: float = 0.78,
) -> Tuple[bool, str, str]:
    """
    Determine whether `candidate_question` semantically repeats a previous question or competency.

    Returns:
      (is_repeated: bool, reason: str, detected_competency: str)
    """
    detected_comp = identify_competency(
        candidate_question,
        interview_type=interview_type,
        topic_hint=candidate_topic,
        question_format=question_format,
    )

    if strict_new_topic:
        # 1. Same or tightly overlapping competency as immediately preceding question
        if current_competency and competencies_overlap(detected_comp, current_competency):
            return True, f"same_or_overlapping_competency:{detected_comp}", detected_comp

        # 2. Already covered competency anywhere earlier in this interview
        if covered_competencies and is_competency_covered(detected_comp, covered_competencies, check_cluster=False):
            return True, f"already_covered_competency:{detected_comp}", detected_comp

        # 3. Any previously asked question independently maps to the same competency/cluster
        for prev_q in asked_questions[-12:]:
            prev_comp = identify_competency(prev_q, interview_type=interview_type, question_format=question_format)
            if prev_comp and (
                detected_comp.lower() == prev_comp.lower()
                or (current_competency and competencies_overlap(detected_comp, current_competency))
            ):
                return True, f"matches_previous_question_competency:{prev_comp}", detected_comp

    # 4. Optional embedding cosine similarity (BGE) when configured & reachable
    if (
        asked_questions
        and not settings.AI_MOCK_MODE
        and settings.HF_TOKEN
        and settings.HF_TOKEN.strip()
    ):
        try:
            recent = [q for q in asked_questions[-8:] if q and q.strip()]
            if recent:
                vectors = await asyncio.wait_for(embed_texts([candidate_question, *recent]), timeout=3.5)
                if vectors and len(vectors) == len(recent) + 1:
                    cand_vec = vectors[0]
                    for idx, prev_vec in enumerate(vectors[1:]):
                        sim = cosine_similarity(cand_vec, prev_vec)
                        if sim >= cosine_threshold:
                            logger.info(
                                "Embedding detected semantic duplicate (cos=%.3f): %s ~ %s",
                                sim, candidate_question[:60], recent[idx][:60],
                            )
                            return True, f"embedding_similarity:{sim:.2f}", detected_comp
        except (asyncio.TimeoutError, Exception) as exc:
            logger.debug("Embedding semantic check skipped: %s", exc)

    return False, "unique", detected_comp
