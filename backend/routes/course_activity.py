from contextlib import contextmanager
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from backend.database import get_connection
from backend.services.chat_auth import require_owner
from backend.services.course_recommender import catalog

router = APIRouter(prefix="/students/{student_id}/course-activity", tags=["Course activity"])

class Click(BaseModel):
    event_id: UUID
    source_page: Literal["dashboard", "recommendations"]

class Progress(BaseModel):
    status: Literal["not_started", "in_progress", "completed"]
    progress_percent: int = Field(ge=0, le=100)

@contextmanager
def transaction():
    conn = get_connection()
    try:
        yield conn.cursor()
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def validate_course(course_id):
    if not any(c["id"] == course_id for c in catalog()):
        raise HTTPException(404, "Unknown course")

@router.get("")
def list_progress(student_id: str, owner: str = Depends(require_owner)):
    with transaction() as cur:
        cur.execute("SELECT * FROM course_progress WHERE student_id=? ORDER BY last_accessed_at DESC NULLS LAST", (owner,))
        return cur.fetchall()

@router.post("/{course_id}/click")
def click(student_id: str, course_id: str, body: Click, owner: str = Depends(require_owner)):
    validate_course(course_id)
    with transaction() as cur:
        cur.execute("""INSERT INTO course_engagement(student_id,event_id,course_id,source_page)
            VALUES (?,?,?,?) ON CONFLICT(student_id,event_id) DO NOTHING RETURNING event_id""",
            (owner, str(body.event_id), course_id, body.source_page))
        if cur.fetchone():
            cur.execute("""INSERT INTO course_progress(student_id,course_id,click_count,first_accessed_at,last_accessed_at)
                VALUES (?,?,1,NOW(),NOW()) ON CONFLICT(student_id,course_id) DO UPDATE SET
                click_count=course_progress.click_count+1,
                first_accessed_at=COALESCE(course_progress.first_accessed_at,NOW()), last_accessed_at=NOW()""", (owner,course_id))
        cur.execute("SELECT * FROM course_progress WHERE student_id=? AND course_id=?", (owner,course_id))
        return cur.fetchone()

@router.put("/{course_id}/progress")
def progress(student_id: str, course_id: str, body: Progress, owner: str = Depends(require_owner)):
    validate_course(course_id)
    percent = body.progress_percent
    if (body.status == "completed" and percent != 100) or (body.status == "not_started" and percent != 0) or (body.status == "in_progress" and percent == 100):
        raise HTTPException(422, "Progress does not match status")
    with transaction() as cur:
        cur.execute("""INSERT INTO course_progress(student_id,course_id,status,progress_percent,completed_at)
            VALUES (?,?,?,?,CASE WHEN ?='completed' THEN NOW() ELSE NULL END)
            ON CONFLICT(student_id,course_id) DO UPDATE SET status=EXCLUDED.status,
            progress_percent=EXCLUDED.progress_percent, completed_at=CASE WHEN EXCLUDED.status='completed'
            THEN COALESCE(course_progress.completed_at,NOW()) ELSE NULL END RETURNING *""",
            (owner,course_id,body.status,percent,body.status))
        return cur.fetchone()
