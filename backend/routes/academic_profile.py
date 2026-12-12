from backend.services.chat_auth import require_owner
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

from backend.database import get_connection


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/students",
    tags=["Academic Profile"]
)


# ============================================================
# SUBJECT MODEL
# ============================================================

class SubjectInput(BaseModel):

    course_code: str

    course_name: str

    marks: float = Field(
        ge=0,
        le=100
    )

    attendance_percent: float = Field(
        ge=0,
        le=100
    )

    status: str = "completed"


# ============================================================
# ACADEMIC PROFILE REQUEST
# ============================================================

class AcademicProfileRequest(BaseModel):

    # Overall/current CGPA
    cgpa: float = Field(
        ge=0,
        le=10
    )

    # Target CGPA
    target_cgpa: float = Field(
        ge=0,
        le=10
    )

    # Career goal
    career_goal: Optional[str] = ""

    # Semester being saved
    current_semester: int = Field(
        ge=1,
        le=12
    )

    # Semester being edited; independent of the current semester.
    selected_semester: int = Field(ge=1, le=12)

    # Academic year
    academic_year: str = "2025-2026"

    # CGPA for selected semester
    semester_cgpa: float = Field(
        ge=0,
        le=10
    )

    # Subjects belonging to selected semester
    subjects: List[SubjectInput]
    removed_course_codes: List[str] = Field(default_factory=list)


# ============================================================
# GET ACADEMIC PROFILE
#
# Example:
#
# GET
# /students/STU001/academic-profile
#
# Returns the student's current profile and subjects
# for the current semester.
#
# ============================================================

@router.get("/{student_id}/academic-profile", dependencies=[Depends(require_owner)])
def get_academic_profile(
    student_id: str,
    semester: Optional[int] = Query(
        default=None,
        ge=1,
        le=12
    ),
    academic_year: Optional[str] = None
):

    student_id = (
        student_id
        .strip()
        .upper()
    )

    connection = get_connection()
    cursor = connection.cursor()

    try:

        # ====================================================
        # GET MAIN PROFILE
        # ====================================================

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


        # ====================================================
        # PROFILE DOES NOT EXIST
        # ====================================================

        if not profile:

            return {
                "student_id": student_id,
                "profile_exists": False,
                "subjects": []
            }


        # ====================================================
        # DETERMINE SEMESTER
        # ====================================================

        selected_semester = (
            semester
            if semester is not None
            else profile["current_semester"]
        )

        selected_year = (
            academic_year
            if academic_year
            else profile["academic_year"]
        )


        # ====================================================
        # GET SEMESTER CGPA
        # ====================================================

        semester_cgpa = None

        if selected_semester is not None:

            cursor.execute(
                """
                SELECT
                    semester_cgpa
                FROM academic_semesters
                WHERE student_id = ?
                  AND semester = ?
                  AND academic_year = ?
                """,
                (
                    student_id,
                    selected_semester,
                    selected_year
                )
            )

            semester_record = cursor.fetchone()

            if semester_record:

                semester_cgpa = (
                    semester_record["semester_cgpa"]
                )


        # ====================================================
        # GET SUBJECTS FOR SELECTED SEMESTER
        # ====================================================

        subjects = []

        if selected_semester is not None:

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
                  AND semester = ?
                  AND academic_year = ?
                ORDER BY id
                """,
                (
                    student_id,
                    selected_semester,
                    selected_year
                )
            )

            subjects = cursor.fetchall()


        # ====================================================
        # RETURN DATA
        # ====================================================

        return {
            "student_id": profile["student_id"],

            "profile_exists": True,

            "cgpa": profile["cgpa"],

            "target_cgpa": profile["target_cgpa"],

            "career_goal": profile["career_goal"],

            "current_semester": profile["current_semester"],

            "academic_year": profile["academic_year"],

            "selected_semester": selected_semester,

            "selected_academic_year": selected_year,

            "semester_cgpa": semester_cgpa,

            "subjects": [
                dict(subject)
                for subject in subjects
            ]
        }

    finally:

        connection.close()


# ============================================================
# GET COMPLETE ACADEMIC HISTORY
#
# This endpoint is for the AI chatbot / analysis module.
#
# It returns ALL semesters.
#
# Example:
#
# GET /students/STU001/academic-history
#
# ============================================================

@router.get("/{student_id}/academic-history", dependencies=[Depends(require_owner)])
def get_academic_history(
    student_id: str
):

    student_id = (
        student_id
        .strip()
        .upper()
    )

    connection = get_connection()
    cursor = connection.cursor()

    try:

        # ====================================================
        # CHECK PROFILE
        # ====================================================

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

            raise HTTPException(
                status_code=404,
                detail="Academic profile not found."
            )


        # ====================================================
        # GET ALL SEMESTER CGPAs
        # ====================================================

        cursor.execute(
            """
            SELECT
                semester,
                academic_year,
                semester_cgpa,
                updated_at
            FROM academic_semesters
            WHERE student_id = ?
            ORDER BY semester
            """,
            (student_id,)
        )

        semesters = cursor.fetchall()


        # ====================================================
        # GET ALL SUBJECTS
        # ====================================================

        cursor.execute(
            """
            SELECT
                semester,
                academic_year,
                course_code,
                course_name,
                marks,
                attendance_percent,
                status
            FROM academic_subjects
            WHERE student_id = ?
            ORDER BY semester, id
            """,
            (student_id,)
        )

        subjects = cursor.fetchall()


        # ====================================================
        # GROUP SUBJECTS BY SEMESTER
        # ====================================================

        semester_data = {}


        for semester in semesters:

            key = (
                semester["semester"],
                semester["academic_year"]
            )

            semester_data[key] = {

                "semester":
                    semester["semester"],

                "academic_year":
                    semester["academic_year"],

                "semester_cgpa":
                    semester["semester_cgpa"],

                "subjects": []
            }


        for subject in subjects:

            key = (
                subject["semester"],
                subject["academic_year"]
            )

            if key not in semester_data:

                semester_data[key] = {

                    "semester":
                        subject["semester"],

                    "academic_year":
                        subject["academic_year"],

                    "semester_cgpa":
                        None,

                    "subjects": []
                }


            semester_data[key]["subjects"].append(
                {
                    "course_code":
                        subject["course_code"],

                    "course_name":
                        subject["course_name"],

                    "marks":
                        subject["marks"],

                    "attendance_percent":
                        subject["attendance_percent"],

                    "status":
                        subject["status"]
                }
            )


        # ====================================================
        # RETURN COMPLETE HISTORY
        # ====================================================

        return {

            "student_id":
                profile["student_id"],

            "cgpa":
                profile["cgpa"],

            "target_cgpa":
                profile["target_cgpa"],

            "career_goal":
                profile["career_goal"],

            "current_semester":
                profile["current_semester"],

            "academic_year":
                profile["academic_year"],

            "semesters":
                list(
                    semester_data.values()
                )
        }

    finally:

        connection.close()


# ============================================================
# SAVE / UPDATE ACADEMIC PROFILE
#
# IMPORTANT:
# Only the selected semester's subjects are replaced.
#
# Semester 1 data will NOT be deleted when Semester 2
# is saved.
#
# ============================================================

@router.put("/{student_id}/academic-profile", dependencies=[Depends(require_owner)])
def save_academic_profile(
    student_id: str,
    request: AcademicProfileRequest
):

    student_id = (
        student_id
        .strip()
        .upper()
    )

    # Validate the entire replacement before opening a transaction.
    academic_year = request.academic_year.strip()
    if not academic_year:
        raise HTTPException(status_code=422, detail="Academic year is required.")
    if not request.subjects:
        raise HTTPException(status_code=422, detail="Add at least one subject.")
    seen = set()
    for subject in request.subjects:
        code = subject.course_code.strip().upper()
        if not code or not subject.course_name.strip():
            raise HTTPException(status_code=422, detail="Course code and subject name are required.")
        if code in seen:
            raise HTTPException(status_code=422, detail=f"Duplicate course code: {code}")
        seen.add(code)

    connection = get_connection()
    cursor = connection.cursor()

    try:

        # ====================================================
        # CHECK USER
        # ====================================================

        cursor.execute(
            """
            SELECT student_id
            FROM users
            WHERE student_id = ? FOR UPDATE
            """,
            (student_id,)
        )

        user = cursor.fetchone()


        if not user:

            raise HTTPException(
                status_code=404,
                detail="Student account not found."
            )


        # ====================================================
        # SAVE / UPDATE MAIN PROFILE
        # ====================================================

        cursor.execute(
            """
            INSERT INTO academic_profiles (
                student_id,
                cgpa,
                target_cgpa,
                career_goal,
                current_semester,
                academic_year,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(student_id)
            DO UPDATE SET

                cgpa =
                    excluded.cgpa,

                target_cgpa =
                    excluded.target_cgpa,

                career_goal =
                    excluded.career_goal,

                current_semester =
                    excluded.current_semester,

                academic_year =
                    CASE WHEN ? THEN excluded.academic_year
                         ELSE academic_profiles.academic_year END,

                updated_at =
                    excluded.updated_at
            """,
            (
                student_id,

                request.cgpa,

                request.target_cgpa,

                request.career_goal,

                request.current_semester,

                academic_year,

                datetime.now().isoformat(),
                request.selected_semester == request.current_semester
            )
        )


        # ====================================================
        # SAVE SEMESTER CGPA
        # ====================================================

        cursor.execute(
            """
            INSERT INTO academic_semesters (
                student_id,
                semester,
                academic_year,
                semester_cgpa,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(
                student_id,
                semester,
                academic_year
            )
            DO UPDATE SET

                semester_cgpa =
                    excluded.semester_cgpa,

                updated_at =
                    excluded.updated_at
            """,
            (
                student_id,

                request.selected_semester,

                academic_year,

                request.semester_cgpa,

                datetime.now().isoformat()
            )
        )


        # ====================================================
        # Reconcile by immutable normalized code; never rewrite an existing code.
        scope = (student_id, request.selected_semester, academic_year)
        cursor.execute("SELECT id, course_code FROM academic_subjects WHERE student_id=? AND semester=? AND academic_year=? FOR UPDATE", scope)
        existing = {}
        for row in cursor.fetchall():
            code = row['course_code'].strip().upper()
            if code in existing:
                raise HTTPException(409, "Duplicate stored course codes require manual correction.")
            existing[code] = row['id']
        removed = {c.strip().upper() for c in request.removed_course_codes}
        if removed != set(existing) - seen or removed & seen:
            raise HTTPException(409, "Course codes cannot be changed. Explicitly remove a saved subject or reload the semester.")
        for code in removed:

            cursor.execute("DELETE FROM academic_subjects WHERE id=?", (existing[code],))
        for subject in request.subjects:
            code = subject.course_code.strip().upper()
            values = (subject.course_name.strip(), subject.marks, subject.attendance_percent, subject.status)
            if code in existing:
                cursor.execute("UPDATE academic_subjects SET course_name=?, marks=?, attendance_percent=?, status=? WHERE id=?", (*values, existing[code]))
            else:
                cursor.execute("SELECT course_code FROM academic_subjects WHERE student_id=? AND UPPER(TRIM(course_code))=?", (student_id,code))
                if cursor.fetchone():
                    raise HTTPException(409, f"Course code {code} is already used by an active subject. Use a different official code.")
                cursor.execute("INSERT INTO academic_subjects (student_id,semester,academic_year,course_code,course_name,marks,attendance_percent,status) VALUES (?,?,?,?,?,?,?,?)", (*scope,code,*values))

        # ====================================================
        # COMMIT
        # ====================================================

        connection.commit()


        return {

            "success": True,

            "message":
                "Academic profile saved successfully.",

            "student_id":
                student_id,

            "semester":
                request.selected_semester,

            "academic_year":
                academic_year,

            "subjects_saved":
                len(request.subjects)
        }


    except HTTPException:

        connection.rollback()

        raise


    except Exception as error:

        connection.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to save academic profile. Please try again later."
        )


    finally:

        connection.close()

class SemesterDeleteRequest(BaseModel):
    semester: int = Field(ge=1, le=12)
    academic_year: str
    confirmation: str


@router.post("/{student_id}/academic-profile/delete-semester", dependencies=[Depends(require_owner)])
def delete_semester(student_id: str, request: SemesterDeleteRequest):
    student_id = student_id.strip().upper()
    year = request.academic_year.strip()
    if not year or request.confirmation != f"DELETE {request.semester} {year}":
        raise HTTPException(422, "Exact semester deletion confirmation required.")
    scope = (student_id, request.semester, year)
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT student_id FROM users WHERE student_id=? FOR UPDATE", (student_id,))
        if not cur.fetchone():
            raise HTTPException(404, "Student not found.")
        cur.execute("SELECT semester FROM academic_semesters WHERE student_id=? AND semester=? AND academic_year=?", scope)
        semester_exists = cur.fetchone() is not None
        cur.execute("SELECT course_code FROM academic_subjects WHERE student_id=? AND semester=? AND academic_year=?", scope)
        rows = cur.fetchall()
        if not rows and not semester_exists:
            raise HTTPException(404, "No saved semester to delete.")
        cur.execute("DELETE FROM academic_subjects WHERE student_id=? AND semester=? AND academic_year=?", scope)
        cur.execute("DELETE FROM academic_semesters WHERE student_id=? AND semester=? AND academic_year=?", scope)
        conn.commit()
        return {"success": True, "subjects_deleted": len(rows)}
    except HTTPException:
        conn.rollback()
        raise
    except Exception:
        conn.rollback()
        raise HTTPException(500, "Semester deletion failed; no changes saved.")
    finally:
        conn.close()
