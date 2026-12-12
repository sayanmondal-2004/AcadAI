from fastapi import APIRouter, Depends, HTTPException
from uuid import UUID
import logging
from backend.services.chat_auth import require_owner
from backend.services import memory_service as memory
from pydantic import BaseModel
import pandas as pd

from backend.database import get_connection

from backend.services.academic_analyzer import (
    calculate_average_attendance,
    find_weak_subjects,
    calculate_academic_risk,
    generate_recommendations,
)

from backend.services.chatbot_service import generate_ai_response


router = APIRouter(
    prefix="/students",
    tags=["AI Chatbot"]
)


class ChatRequest(BaseModel):
    message: str
    session_id: UUID | None = None


def get_student_context(student_id: str):

    student_id = student_id.strip().upper()

    connection = get_connection()
    cursor = connection.cursor()

    # ---------------------------------------------------------
    # GET SAVED ACADEMIC PROFILE
    # ---------------------------------------------------------

    cursor.execute(
        """
        SELECT
            student_id,
            cgpa,
            target_cgpa,
            career_goal,
            current_semester,
            academic_year
        FROM academic_profiles
        WHERE student_id = ?
        """,
        (student_id,)
    )

    profile = cursor.fetchone()

    if not profile:
        connection.close()
        return None


    # ---------------------------------------------------------
    # GET SAVED SUBJECTS
    # ---------------------------------------------------------

    cursor.execute(
        """
        SELECT
            course_code,
            course_name,
            marks,
            attendance_percent,
            status
        FROM academic_subjects
        WHERE student_id = ?
        ORDER BY id
        """,
        (student_id,)
    )

    subject_rows = cursor.fetchall()

    connection.close()


    if not subject_rows:
        return None


    # ---------------------------------------------------------
    # CONVERT SUBJECTS TO DATAFRAME
    # ---------------------------------------------------------

    records = []

    for row in subject_rows:

        records.append({
            "student_id": student_id,
            "course_code": row["course_code"],
            "course_name": row["course_name"],
            "marks": float(row["marks"]),
            "attendance_percent": float(
                row["attendance_percent"]
            )
        })


    records_df = pd.DataFrame(records)


    # ---------------------------------------------------------
    # STUDENT VALUES
    # ---------------------------------------------------------

    cgpa = float(profile["cgpa"])

    target_cgpa = float(
        profile["target_cgpa"]
    )


    # ---------------------------------------------------------
    # CALCULATE ACADEMIC INFORMATION
    # ---------------------------------------------------------

    average_attendance = (
        calculate_average_attendance(
            records_df
        )
    )


    weak_subjects = (
        find_weak_subjects(
            records_df
        )
    )


    academic_risk = (
        calculate_academic_risk(
            records_df,
            cgpa
        )
    )


    recommendations = (
        generate_recommendations(
            records_df,
            cgpa
        )
    )


    # ---------------------------------------------------------
    # WEAK SUBJECTS
    # ---------------------------------------------------------

    weak_subject_data = []


    for _, subject in weak_subjects.iterrows():

        weak_subject_data.append({

            "course_code":
                subject["course_code"],

            "course_name":
                subject["course_name"],

            "marks":
                float(subject["marks"]),

            "attendance":
                float(
                    subject["attendance_percent"]
                )
        })


    # ---------------------------------------------------------
    # COMPLETE STUDENT CONTEXT FOR AI
    # ---------------------------------------------------------

    student_context = {

        "student_id":
            student_id,

        "cgpa":
            cgpa,

        "target_cgpa":
            target_cgpa,

        "career_goal":
            profile["career_goal"],

        "current_semester":
            profile["current_semester"],

        "academic_year":
            profile["academic_year"],

        "average_attendance":
            average_attendance,

        "academic_risk":
            academic_risk,

        "weak_subjects":
            weak_subject_data,

        "subjects":
            records,

        "recommendations":
            recommendations
    }


    return student_context


# =============================================================
# CHAT ENDPOINT
# =============================================================


class RenameRequest(BaseModel):
    title: str

@router.get('/{student_id}/chat/sessions')
def list_sessions(student_id: str, sid: str = Depends(require_owner)):
    return memory.sessions(sid)

@router.post('/{student_id}/chat/sessions')
def create_session(student_id: str, sid: str = Depends(require_owner)):
    return memory.create(sid)

@router.get('/{student_id}/chat/sessions/{session_id}/messages')
def get_messages(student_id: str, session_id: UUID, before: int | None = None, sid: str = Depends(require_owner)):
    return memory.messages(sid, session_id, before)

@router.patch('/{student_id}/chat/sessions/{session_id}')
def rename_session(student_id: str, session_id: UUID, request: RenameRequest, sid: str = Depends(require_owner)):
    title = request.title.strip()
    if not title or len(title)>100: raise HTTPException(400,'Title must contain 1–100 characters.')
    memory.rename(sid,session_id,title)
    return {'success':True}

@router.delete('/{student_id}/chat/sessions/{session_id}')
def delete_session(student_id: str, session_id: UUID, sid: str = Depends(require_owner)):
    memory.delete(sid,session_id)
    return {'success':True}

@router.delete('/{student_id}/chat/history')
def clear_history(student_id: str, sid: str = Depends(require_owner)):
    memory.delete(sid)
    return {'success':True}

@router.post('/{student_id}/chat')
def chat_with_advisor(student_id: str, request: ChatRequest, sid: str = Depends(require_owner)):
    message = request.message.strip()
    if not message or len(message)>4000: raise HTTPException(400,'Enter a message of 1–4000 characters.')
    context = {}
    try:
        context = get_student_context(sid) or {}
    except Exception as exc:
        logging.getLogger(__name__).warning('Academic context unavailable: %s',type(exc).__name__)
    logging.getLogger(__name__).warning('Chat memory v2.1.1 request: existing_session=%s', request.session_id is not None)
    session = request.session_id or memory.create(sid)['id']
    try:
        response = memory.respond(sid,session,message,context,generate_ai_response)
    except HTTPException: raise
    except Exception as exc:
        logging.getLogger(__name__).warning('Chat generation failed: %s',type(exc).__name__)
        raise HTTPException(502,'AI service unavailable. Please try again.') from None
    return {'student_id':sid,'session_id':session,'message':message,'response':response}
