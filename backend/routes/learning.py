from fastapi import APIRouter, Depends
from backend.database import get_connection
from backend.services.chat_auth import require_owner
from backend.services.course_recommender import catalog
from backend.services.adaptive_learning_service import build_profile

router = APIRouter(prefix='/students/{student_id}/learning-profile', tags=['Adaptive learning'])

@router.get('')
def learning_profile(student_id: str, owner: str = Depends(require_owner)):
    return load_learning_profile(owner)

def load_learning_profile(owner):
    return _load_learning_data(owner)[0]

def _load_learning_data(owner):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute('SELECT career_goal FROM academic_profiles WHERE student_id=?', (owner,))
        profile = cur.fetchone() or {}
        cur.execute('SELECT id, course_code, course_name, marks, attendance_percent FROM academic_subjects WHERE student_id=? ORDER BY academic_year DESC, semester DESC, id DESC', (owner,))
        subjects = cur.fetchall()
        cur.execute('SELECT course_code, subject, topic, source, difficulty, score, total, duration_seconds, academic_subject_id FROM quiz_attempts WHERE student_id=? AND completed_at >= NOW() - INTERVAL \'90 days\' ORDER BY completed_at DESC, quiz_id DESC LIMIT 1000', (owner,))
        attempts = cur.fetchall()
        cur.execute('SELECT course_id, click_count, status FROM course_progress WHERE student_id=?', (owner,))
        progress = cur.fetchall()
    finally:
        conn.close()
    return build_profile(profile, subjects, attempts, progress, catalog()), progress

@router.get('/courses')
def adaptive_courses(student_id: str, owner: str = Depends(require_owner)):
    from backend.services.adaptive_recommendations import rank_courses
    profile, progress = _load_learning_data(owner)
    return {'free_courses': rank_courses(profile, progress, catalog())}
