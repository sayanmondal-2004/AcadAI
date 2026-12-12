import secrets
import logging

logger = logging.getLogger(__name__)
import time

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.services.quiz_ai import generate_quiz
from backend.services.document_service import extract_document, MAX_FILE_BYTES
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/quiz", tags=["AI Quiz"])

# Temporary in-memory quiz store only. Nothing is written to PostgreSQL.
QUIZ_TTL_SECONDS = 60 * 60
QUIZ_QUESTION_COUNT = 5
quiz_store = {}


class QuizRequest(BaseModel):
    subject: str = Field(..., min_length=2, max_length=150)
    topic: str = Field(..., min_length=2, max_length=200)


class QuizSubmitRequest(BaseModel):
    quiz_id: str = Field(..., min_length=20, max_length=100)
    answers: dict[str, str]


def _cleanup_expired_quizzes():
    now = time.time()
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


@router.post("/generate")
def create_quiz(request: QuizRequest):
    """Generate a temporary five-question quiz; do not save it to the database."""
    subject = request.subject.strip()
    topic = request.topic.strip()
    if not subject or not topic:
        raise HTTPException(status_code=400, detail="Subject and topic are required.")

    try:
        _cleanup_expired_quizzes()
        quiz = generate_quiz(subject, topic)
        if len(quiz.get("questions", [])) != QUIZ_QUESTION_COUNT:
            raise ValueError("Quiz generator did not return exactly five questions.")

        quiz_id = secrets.token_urlsafe(32)
        quiz_store[quiz_id] = {"created_at": time.time(), "quiz": quiz}
        return {
            "success": True,
            "quiz_id": quiz_id,
            "quiz": _public_quiz(quiz),
        }
    except ValueError as error:
        raise HTTPException(
            status_code=502, detail=f"Unable to create a valid quiz: {error}"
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
):
    try:
        content = await file.read(MAX_FILE_BYTES + 1)
        text = await run_in_threadpool(extract_document, file.filename or "", content)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    finally:
        await file.close()
    try:
        _cleanup_expired_quizzes()
        quiz = await run_in_threadpool(generate_quiz, subject.strip() or "Study material", topic.strip() or "Document concepts", text)
        quiz_id = secrets.token_urlsafe(32)
        quiz_store[quiz_id] = {"created_at": time.time(), "quiz": quiz}
        return {"success": True, "quiz_id": quiz_id, "quiz": _public_quiz(quiz)}
    except Exception as error:
        logger.warning("Document quiz failed: %s", type(error).__name__)
        raise HTTPException(status_code=502, detail="Unable to generate a valid document quiz. Please try again.") from error


@router.post("/submit")
def submit_quiz(request: QuizSubmitRequest):
    """Grade a temporary quiz in memory; results are not saved to the database."""
    _cleanup_expired_quizzes()
    item = quiz_store.get(request.quiz_id)
    if not item:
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
    if quiz_store.pop(request.quiz_id, None) is None:
        raise HTTPException(status_code=404, detail="Quiz already submitted.")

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

    return {
        "success": True,
        "score": score,
        "total": QUIZ_QUESTION_COUNT,
        "percentage": round(score * 100 / QUIZ_QUESTION_COUNT),
        "subject": quiz["subject"],
        "topic": quiz["topic"],
        "review": review,
    }
