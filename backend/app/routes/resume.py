import re
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree
from fastapi.concurrency import run_in_threadpool
from pymongo import ReturnDocument
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from bson import ObjectId
from app.database import get_database
from app.schemas.resume import ResumeOut
from app.services.auth_service import get_current_user
from app.ai.ats_scorer import calculate_ats_score
from app.ai.resume_parser import parse_resume_to_structured_context
from app.config import settings

router = APIRouter(prefix="/api/resume", tags=["Resume"])

# Predefined common skills list for parsing extraction
TECH_SKILLS = [
    "Python", "JavaScript", "TypeScript", "React", "Vue", "Angular", "Next.js", "Node.js",
    "Express", "Django", "FastAPI", "Flask", "Java", "Spring Boot", "C++", "C#", "Go",
    "Rust", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Kubernetes",
    "AWS", "GCP", "Azure", "Git", "Machine Learning", "Deep Learning", "TensorFlow",
    "PyTorch", "NLP", "HTML", "CSS", "Tailwind CSS", "Redux", "GraphQL"
]

def extract_skills_from_text(text: str) -> list:
    extracted = []
    text_lower = text.lower()
    for skill in TECH_SKILLS:
        # Match word boundaries or symbols
        pattern = r'\b' + re.escape(skill.lower()) + r'\b'
        # Special cases like C++ or C#
        if skill in ["C++", "C#"]:
            pattern = re.escape(skill.lower())
        if re.search(pattern, text_lower):
            extracted.append(skill)
    return extracted

def parse_experience_and_education(text: str) -> tuple:
    """Rough parse of experience and education sections for personalization."""
    exp_list = []
    edu_list = []
    
    # Try simple segmentation based on section headers
    text_lines = text.split("\n")
    current_section = None
    
    for line in text_lines:
        line_strip = line.strip()
        if not line_strip:
            continue
        
        # Check section boundaries
        heading = line_strip.lower().rstrip(":").strip()
        if re.fullmatch(r"(?:(?:professional|work|relevant|industry) )?experience|work history|employment(?: history)?", heading):
            current_section = "experience"
        elif re.fullmatch(r"education|academic(?:s| background)?|(?:educational )?qualifications?", heading):
            current_section = "education"
        elif re.fullmatch(r"(?:(?:technical|personal|key|academic) )?(?:skills|projects|certifications|languages|summary|awards|interests)", heading):
            current_section = None
        elif current_section == "experience":
            exp_list.append({"description": line_strip})
        elif current_section == "education":
            edu_list.append({"description": line_strip})
    return exp_list[:3], edu_list[:2]


def extract_resume_text(contents: bytes, ext: str) -> str:
    if ext == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(contents))
        if len(reader.pages) > 100:
            raise ValueError("Too many pages")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext == "docx":
        with ZipFile(BytesIO(contents)) as archive:
            part = archive.getinfo("word/document.xml")
            if part.file_size > 8 * 1024 * 1024:
                raise ValueError("Document too large")
            xml = archive.read(part).decode("utf-8-sig")
        if "<!" in xml or "\x00" in xml:
            raise ValueError("Invalid document markup")
        root = ElementTree.fromstring(xml)
        text = "\n".join("".join(t.text or "" for t in para.findall(".//{*}t"))
                         for para in root.findall(".//{*}p"))
    else:
        text = contents.decode("utf-8-sig")
    if not text.strip() or "\x00" in text or len(text) > 250_000:
        raise ValueError("Missing or invalid resume text")
    return text.strip()


@router.post("/upload", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    role: Optional[str] = None,
):
    if role is not None:
        role = role.strip()
        if not role or len(role) > 100:
            raise HTTPException(status_code=422, detail="Enter a valid job title.")
    # Validate extension
    ext = (file.filename or "").rpartition(".")[2].lower()
    if ext not in ["pdf", "txt", "docx"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload PDF, TXT, or DOCX."
        )
        
    # Read file
    contents = await file.read(5 * 1024 * 1024 + 1)
    if len(contents) > 5 * 1024 * 1024:  # 5MB Limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds limit (5MB)."
        )
        
    try:
        parsed_text = await run_in_threadpool(extract_resume_text, contents, ext)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Could not read this resume. Upload a searchable PDF, DOCX or UTF-8 text file with selectable text.") from exc

    # Extract structural details
    skills = extract_skills_from_text(parsed_text)
    experience, education = parse_experience_and_education(parsed_text)
    resume_context = await parse_resume_to_structured_context(parsed_text)
    
    # ── ATS Scoring ────────────────────────────────────────────────────────────
    ats_result = role_for_ats = None
    if settings.ATS_ENABLED:
        try:
            role_for_ats = role
            if not role_for_ats:
                last_interview = await get_database()["interviews"].find_one(
                    {"user_id": ObjectId(current_user["id"])},
                    sort=[("created_at", -1)]
                )
                role_for_ats = (last_interview or {}).get("role") or "Software Engineer"
            ats_result = calculate_ats_score(parsed_text, role_for_ats)
        except Exception as e:
            # ATS scoring is non-critical — don't fail the upload
            import logging
            logging.getLogger(__name__).warning(f"ATS scoring failed (non-critical): {e}")

    db = get_database()
    owner = {"user_id": ObjectId(current_user["id"])}
    await db["resumes"].create_index("user_id", unique=True)
    resume_doc = {
        "user_id": ObjectId(current_user["id"]),
        "filename": file.filename,
        "parsed_text": parsed_text,
        "skills": skills,
        "experience": experience,
        "education": education,
        "resume_context": resume_context,
        "uploaded_at": datetime.utcnow(),
        "ats_role": role_for_ats if ats_result else None,
        "ats_score": ats_result["score"] if ats_result else None,
        "ats_matched_keywords": ats_result["matched_keywords"] if ats_result else [],
        "ats_missing_keywords": ats_result["missing_keywords"] if ats_result else [],
        "ats_section_scores": ats_result["section_scores"] if ats_result else {},
        "ats_suggestions": ats_result["suggestions"] if ats_result else [],
        "ats_summary": ats_result["summary"] if ats_result else "",
    }
    
    created = await db["resumes"].find_one_and_replace(
        owner, resume_doc, upsert=True, return_document=ReturnDocument.AFTER
    )
    created["id"] = str(created["_id"])
    return created


@router.get("", response_model=Optional[ResumeOut])
async def get_resume(current_user: dict = Depends(get_current_user)):
    db = get_database()
    resume = await db["resumes"].find_one({"user_id": ObjectId(current_user["id"])})
    if not resume:
        return None
    resume["id"] = str(resume["_id"])
    return resume


@router.post("/analyze-ats")
async def analyze_resume_ats(
    role: str = "Software Engineer",
    current_user: dict = Depends(get_current_user)
):
    if not settings.ATS_ENABLED:
        raise HTTPException(status_code=503, detail="Resume scoring is disabled.")
    role = role.strip()
    if not role or len(role) > 100:
        raise HTTPException(status_code=422, detail="Enter a valid job title.")
    db = get_database()
    resume = await db["resumes"].find_one({"user_id": ObjectId(current_user["id"])})
    if not resume:
        raise HTTPException(status_code=404, detail="No resume found. Please upload a resume first.")
    
    parsed_text = resume.get("parsed_text", "")
    if not parsed_text.strip():
        raise HTTPException(status_code=400, detail="Resume text is empty.")
    
    ats_result = calculate_ats_score(parsed_text, role)
    
    # Update in MongoDB
    updated = await db["resumes"].update_one(
        {"_id": resume["_id"], "uploaded_at": resume["uploaded_at"]},
        {"$set": {
            "ats_role": role,
            "ats_score": ats_result["score"],
            "ats_matched_keywords": ats_result["matched_keywords"],
            "ats_missing_keywords": ats_result["missing_keywords"],
            "ats_section_scores": ats_result["section_scores"],
            "ats_suggestions": ats_result["suggestions"],
            "ats_summary": ats_result["summary"],
        }}
    )
    
    if not updated.matched_count:
        raise HTTPException(status_code=409, detail="Resume changed. Reload and retry.")
    return ats_result


@router.delete("")
async def delete_resume(current_user: dict = Depends(get_current_user)):
    """Delete the current user's resume and cached structured context."""
    db = get_database()
    res = await db["resumes"].delete_many({"user_id": ObjectId(current_user["id"])})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="No resume found to delete.")
    return {"message": "Resume deleted successfully."}

