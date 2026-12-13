from backend.services.rate_limit import user_limit
import secrets
import logging

logger = logging.getLogger(__name__)
import time
from threading import RLock
from backend.database import get_connection
from backend.routes.learning import load_learning_profile
from backend.services.adaptive_recommendations import quiz_level
from backend.services.chat_auth import require_owner
from fastapi import Depends, Header

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.services.quiz_ai import generate_quiz
from backend.services.document_service import extract_document, MAX_FILE_BYTES
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/quiz", tags=["AI Quiz"])

# Questions remain temporary; completed attempt metrics are persisted.
QUIZ_TTL_SECONDS = 60 * 60
QUIZ_QUESTION_COUNT = 5
quiz_store = {}
quiz_lock = RLock()

from backend.services.chat_auth import bearer

def quiz_owner(x_student_id: str = Header(...), authorization = Depends(bearer)):
    return require_owner(x_student_id, authorization)

def store_quiz(quiz_id, quiz, owner, source, course_code=None, academic_subject_id=None):
    with quiz_lock:
        _cleanup_expired_quizzes()
        if len(quiz_store) >= 512:
            raise HTTPException(503, "Quiz capacity reached. Try again later.")
        quiz_store[quiz_id] = {"created_at": time.monotonic(), "quiz": quiz, "owner": owner, "source": source, "course_code": course_code, "academic_subject_id": academic_subject_id}



class QuizRequest(BaseModel):
    academic_subject_id: int | None = Field(default=None, gt=0)
    course_code: str | None = Field(default=None, max_length=150)
    subject: str = Field(..., min_length=2, max_length=150)
    topic: str = Field(..., min_length=2, max_length=200)


class QuizSubmitRequest(BaseModel):
    quiz_id: str = Field(..., min_length=20, max_length=100)
    answers: dict[str, str]


def _cleanup_expired_quizzes():
    now = time.monotonic()
    expired = [
        quiz_id for quiz_id, item in quiz_store.items()
        if now - item["created_at"] > QUIZ_TTL_SECONDS
    ]
    for quiz_id in expired:
        quiz_store.pop(quiz_id, None)


def _public_quiz(quiz: dict) -> dict:
    """Remove answer keys before sending the quiz to the browser."""
    return {
        "title": quiz["title"],
        "subject": quiz["subject"],
        "topic": quiz["topic"],
        "questions": [
            {"id": q["id"], "question": q["question"], "options": q["options"]}
            for q in quiz["questions"]
        ],
    }


@router.get("/academic-courses")
def academic_courses(owner: str = Depends(quiz_owner)):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, course_code, course_name FROM academic_subjects WHERE student_id=? ORDER BY academic_year DESC, semester DESC, id DESC", (owner,))
        courses = {}
        for row in cur.fetchall():
            code = row['course_code'].strip().upper()
            courses.setdefault(code, {"course_code": code, "course_name": row['course_name'], "academic_subject_id": row['id']})
        return {"courses": list(courses.values())}
    finally:
        conn.close()


@router.post("/generate")
def create_quiz(request: QuizRequest, owner: str = Depends(quiz_owner)):
    """Generate a temporary five-question quiz."""
    user_limit("quiz", owner, 3)
    subject = request.subject.strip()
    topic = request.topic.strip()
    code = request.course_code.strip().upper() if request.course_code else None
    academic_subject_id = None
    if code:
        courses = {c['course_code']: c for c in academic_courses(owner)['courses']}
        if code not in courses:
            raise HTTPException(422, "Select a course from your academic profile.")
        if request.academic_subject_id is not None and request.academic_subject_id != courses[code]["academic_subject_id"]:
            raise HTTPException(409, "Course changed. Reload the quiz page and select it again.")
        subject = courses[code]["course_name"]
        academic_subject_id = courses[code]["academic_subject_id"]
    if not subject or not topic:
        raise HTTPException(status_code=400, detail="Subject and topic are required.")

    try:
        difficulty = quiz_level(load_learning_profile(owner), subject)
        quiz = generate_quiz(subject, topic, difficulty=difficulty)
        quiz["difficulty"] = difficulty
        if len(quiz.get("questions", [])) != QUIZ_QUESTION_COUNT:
            raise ValueError("Quiz generator did not return exactly five questions.")

        quiz_id = secrets.token_urlsafe(32)
        store_quiz(quiz_id, quiz, owner, "topic", code, academic_subject_id)
        return {
            "success": True,
            "quiz_id": quiz_id,
            "quiz": _public_quiz(quiz),
        }
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(
            status_code=502, detail="Unable to create a valid quiz. Please try again later."
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=502, detail="AI quiz generation failed. Please try again."
        ) from error


@router.post("/generate-document")
async def create_document_quiz(
    file: UploadFile = File(...),
    subject: str = Form("", max_length=150),
    topic: str = Form("", max_length=200),
    owner: str = Depends(quiz_owner),
):
    await run_in_threadpool(user_limit, "quiz", owner, 3)
    try:
        content = await file.read(MAX_FILE_BYTES + 1)
        text = await run_in_threadpool(extract_document, file.filename or "", content)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    finally:
        await file.close()
    try:
        profile = await run_in_threadpool(load_learning_profile, owner)
        evidence = profile.get('quiz_intelligence', {}).get('categories', {}).get('document', {})
        difficulty = 'beginner' if evidence.get('attempts', 0) >= 2 and evidence.get('accuracy', 100) < 60 else 'intermediate'
        quiz = await run_in_threadpool(generate_quiz, subject.strip() or "Study material", topic.strip() or "Document concepts", text, difficulty=difficulty)
        quiz['difficulty'] = difficulty
        quiz_id = secrets.token_urlsafe(32)
        store_quiz(quiz_id, quiz, owner, "document")
        return {"success": True, "quiz_id": quiz_id, "quiz": _public_quiz(quiz)}
    except HTTPException:
        raise
    except Exception as error:
        logger.warning("Document quiz failed: %s", type(error).__name__)
        raise HTTPException(status_code=502, detail="Unable to generate a valid document quiz. Please try again.") from error


@router.post("/submit")
def submit_quiz(request: QuizSubmitRequest, owner: str = Depends(quiz_owner)):
    with quiz_lock:
        return _submit(request, owner)

def _submit(request, owner):
    _cleanup_expired_quizzes()
    item = quiz_store.get(request.quiz_id)
    if not item or item["owner"] != owner:
        raise HTTPException(
            status_code=404,
            detail="This quiz has expired or is no longer available. Please generate a new quiz.",
        )

    quiz = item["quiz"]
    questions = quiz["questions"]
    if len(questions) != QUIZ_QUESTION_COUNT:
        raise HTTPException(status_code=500, detail="Stored quiz is invalid. Generate a new quiz.")

    answers = {
        str(key): str(value).strip().upper()
        for key, value in request.answers.items()
    }
    expected_keys = {str(i) for i in range(QUIZ_QUESTION_COUNT)}
    if set(answers) != expected_keys:
        raise HTTPException(status_code=400, detail="Please submit answers for all 5 questions.")

    if any(value not in {"A", "B", "C", "D"} for value in answers.values()):
        raise HTTPException(status_code=400, detail="Answers must be A, B, C or D.")

    score = 0
    review = []
    for index, question in enumerate(questions):
        selected = answers[str(index)]
        correct = question["correct_answer"]
        is_correct = selected == correct
        if is_correct:
            score += 1
        review.append({
            "id": question["id"],
            "question": question["question"],
            "options": question["options"],
            "your_answer": selected,
            "correct_answer": correct,
            "explanation": question["explanation"],
            "is_correct": is_correct,
        })

    duration = max(0, int(time.monotonic() - item["created_at"]))
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT student_id FROM users WHERE student_id=? FOR UPDATE", (owner,))
        if not cur.fetchone():
            raise HTTPException(404, "Student not found.")
        cur.execute("SELECT id FROM academic_subjects WHERE id=? AND student_id=? AND UPPER(TRIM(course_code))=?", (item.get("academic_subject_id"), owner, item.get("course_code")))
        linked = cur.fetchone()
        cur.execute("""INSERT INTO quiz_attempts
            (quiz_id, student_id, subject, topic, source, difficulty, score, total, duration_seconds, course_code, academic_subject_id)
            VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT (quiz_id) DO NOTHING
            RETURNING quiz_id""", (request.quiz_id, owner, quiz["subject"], quiz["topic"], item["source"], quiz.get("difficulty", "unclassified"), score, QUIZ_QUESTION_COUNT, duration, item.get("course_code"), linked["id"] if linked else None))
        if not cur.fetchone():
            raise HTTPException(409, "Quiz already recorded.")
        conn.commit()
    except HTTPException:
        raise
    except Exception:
        logger.exception("Quiz attempt persistence failed")
        raise HTTPException(503, "Unable to save result. Please retry submission.") from None
    finally:
        if conn is not None:
            conn.close()
    quiz_store.pop(request.quiz_id, None)
    return {
        "saved": True,
        "duration_seconds": duration,
        "success": True,
        "score": score,
        "total": QUIZ_QUESTION_COUNT,
        "percentage": round(score * 100 / QUIZ_QUESTION_COUNT),
        "subject": quiz["subject"],
        "topic": quiz["topic"],
        "review": review,
    }


@router.get("/attempts")
def attempts(owner: str = Depends(quiz_owner)):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS attempt_count FROM quiz_attempts WHERE student_id = ?", (owner,))
        count = cur.fetchone()["attempt_count"]
        cur.execute("""SELECT course_code, subject, topic, source, difficulty, score, total, duration_seconds, completed_at
            FROM quiz_attempts WHERE student_id = ? ORDER BY completed_at DESC LIMIT 50""", (owner,))
        return {"attempt_count": count, "attempts": cur.fetchall()}
    finally:
        conn.close()
