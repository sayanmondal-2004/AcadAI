from backend.services.chat_auth import require_owner
from fastapi import APIRouter, Depends
from backend.database import get_connection

router = APIRouter(prefix="/students", tags=["Academic Records"])

@router.get("/{student_id}/records", dependencies=[Depends(require_owner)])
def get_academic_records(student_id: str):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT student_id, semester, academic_year, course_code, course_name, marks, attendance_percent, status FROM academic_subjects WHERE student_id = ?", (student_id.strip().upper(),))
        return cur.fetchall() or {"error": "Academic records not found"}
    finally:
        conn.close()
