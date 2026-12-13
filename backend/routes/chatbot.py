from backend.services.rate_limit import user_limit
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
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
from backend.services.model_service import AIError


router = APIRouter(
    prefix="/students",
    tags=["AI Chatbot"]
)


from backend.services import chat_documents as documents
from backend.services.document_service import extract_pdf_pages, MAX_FILE_BYTES

class ChatRequest(BaseModel):
    message: str
    session_id: UUID | None = None
    use_document: bool = False
    attachment_id: str | None = None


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
    documents.remove(sid,session_id)
    return {'success':True}

@router.delete('/{student_id}/chat/history')
def clear_history(student_id: str, sid: str = Depends(require_owner)):
    memory.delete(sid)
    documents.remove(sid)
    return {'success':True}

@router.get('/{student_id}/chat/sessions/{session_id}/document')
def document_status(student_id: str, session_id: UUID, sid: str = Depends(require_owner)):
    with memory.transaction() as cur:
        memory.owned(cur,sid,session_id)
        doc = documents.metadata(documents.get(sid,session_id))
        if doc:
            cur.execute("SELECT id FROM chat_messages WHERE session_id = ? AND attachment->>'id' = ?", (session_id,doc['id']))
            doc['sent'] = bool(cur.fetchone())
    return {'document':doc}

@router.post('/{student_id}/chat/sessions/{session_id}/document')
def upload_document(student_id: str, session_id: UUID, file: UploadFile = File(...), sid: str = Depends(require_owner)):
    user_limit("pdf_upload", sid, 5, 600)
    with memory.transaction() as cur:
        memory.owned(cur,sid,session_id)
    try:
        name = (file.filename or '').replace(chr(92),'/').split('/')[-1][:200]
        if not name.lower().endswith('.pdf'):
            raise ValueError('Only PDF files are supported.')
        pages = extract_pdf_pages(file.file.read(MAX_FILE_BYTES+1))
        documents.save(sid,session_id,name,pages)
        return {'document':documents.metadata(documents.get(sid,session_id))}
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from None
    finally:
        file.file.close()

@router.delete('/{student_id}/chat/sessions/{session_id}/document')
def remove_document(student_id: str, session_id: UUID, sid: str = Depends(require_owner)):
    with memory.transaction() as cur:
        memory.owned(cur,sid,session_id,True)
        documents.remove(sid,session_id)
    return {'document':None}

@router.post('/{student_id}/chat')
def chat_with_advisor(student_id: str, request: ChatRequest, sid: str = Depends(require_owner)):
    user_limit("chat", sid, 5)
    if request.use_document:
        user_limit("pdf_chat", sid, 3)
    message = request.message.strip()
    if not message or len(message)>4000: raise HTTPException(400,'Enter a message of 1–4000 characters.')
    context = {}
    if not request.use_document:
        try:
            context = get_student_context(sid) or {}
        except Exception as exc:
            logging.getLogger(__name__).warning('Academic context unavailable: %s',type(exc).__name__)
        try:
            from backend.routes.learning import load_learning_profile
            from backend.services.chat_learning_context import compact_learning_context
            context = {**context, 'learning_summary': compact_learning_context(load_learning_profile(sid), message)}
        except Exception as exc:
            logging.getLogger(__name__).warning('Learning context unavailable: %s',type(exc).__name__)
    logging.getLogger(__name__).warning('Chat memory v2.1.1 request: existing_session=%s', request.session_id is not None)
    session = request.session_id or memory.create(sid)['id']
    try:
        doc = documents.get(sid,session) if request.use_document else None
        if request.use_document and not doc:
            raise HTTPException(409,'PDF expired or unavailable. Attach it again.')
        if doc and request.attachment_id and request.attachment_id != doc['id']:
            raise HTTPException(409,'PDF changed. Reopen the conversation or attach it again.')
        def answer(question, academic, history=None, summary=''):
            if doc:
                return generate_ai_response(question, {}, history=history, summary='', document=doc)
            return generate_ai_response(question, academic, history=history, summary=summary)
        result = memory.respond(sid,session,message,context,answer,attachment=documents.metadata(doc))
        response, attachment = result if doc else (result,None)
    except HTTPException: raise
    except AIError as exc:
        logging.getLogger(__name__).warning("Chat AI failure: %s", exc)
        raise HTTPException(503, "AI service unavailable. Please try again later.") from None
    except Exception as exc:
        logging.getLogger(__name__).error('Chat generation failed: %s', type(exc).__name__, exc_info=True)
        raise HTTPException(502,'AI service unavailable. Please try again.') from None
    return {'student_id':sid,'session_id':session,'message':message,'response':response,'attachment':attachment}
