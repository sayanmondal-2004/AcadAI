"""Read-only, explainable learning profiles; no inference of innate ability."""
import math
import re
from collections import defaultdict
from backend.services.quiz_intelligence import summarize_quizzes, overall_learning


def norm(value):
    return ' '.join(re.findall(r'[a-z0-9]+', str(value or '').lower()))


def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) and 0 <= v <= 100 else None
    except (TypeError, ValueError):
        return None


def build_profile(profile, subjects, attempts, progress, catalog):
    # Inputs ordered newest first by the database. Keep latest subject per code.
    latest = {}
    for row in subjects:
        key = str(row.get('course_code') or '').strip().upper()
        if key:
            latest.setdefault(key, row)
    names = defaultdict(set)
    for key, row in latest.items():
        for name in (key, norm(row.get('course_name'))):
            if name:
                names[name].add(key)
    quizzes = defaultdict(list)
    excluded = 0
    for q in attempts:
        code = str(q.get('course_code') or '').strip().upper()
        matches = {code} if code in latest and q.get('academic_subject_id') is not None and q.get('academic_subject_id') == latest[code].get('id') else set()
        if q.get('source') != 'topic' or len(matches) != 1:
            excluded += 1
            continue
        score, total = q.get('score'), q.get('total')
        if not isinstance(score, int) or not isinstance(total, int) or not 0 <= score <= total or total <= 0:
            excluded += 1
            continue
        quizzes[next(iter(matches))].append(q)
    intelligence = summarize_quizzes(attempts, names, latest)
    courses = {c['id']: c for c in catalog}
    career = norm(profile.get('career_goal'))
    result = []
    for key, row in latest.items():
        marks = number(row.get('marks'))
        attendance = number(row.get('attendance_percent'))
        qs = quizzes[key][:10]
        accuracy = 100 * sum(q['score'] for q in qs) / sum(q['total'] for q in qs) if qs else None
        # Small samples contribute less; unclassified quizzes remain provisional.
        weight = min(len(qs) / 5, 1) * .6 if qs else 0
        mastery = (marks * (1-weight) + accuracy * weight) if marks is not None and accuracy is not None else marks if marks is not None else accuracy
        comparable = defaultdict(list)
        for q in qs:
            difficulty = norm(q.get('difficulty'))
            if difficulty in ('beginner','intermediate','advanced','easy','medium','hard'):
                comparable[(norm(q.get('topic')), difficulty)].append(q)
        group = next((g for g in comparable.values() if len(g) >= 5), [])
        trend = None
        if group:
            def avg(items):
                return 100 * sum(q['score'] for q in items) / sum(q['total'] for q in items)
            trend = avg(group[:2]) - avg(group[-2:])
        name = norm(row.get('course_name'))
        related = {c['id'] for c in catalog if any(norm(a) and (' '+norm(a)+' ') in (' '+name+' ') for a in c.get('aliases', []))}
        activity = [p for p in progress if p['course_id'] in related]
        career_related = bool(career and any(career in {norm(x) for x in courses[c].get('careers', [])} for c in related))
        mode = 'supported' if mastery is not None and mastery < 60 else 'standard'
        if mastery is not None and mastery >= 80 and group and trend >= 0 and accuracy >= 80:
            mode = 'accelerated'
        priority = (100-mastery if mastery is not None else 50) + (10 if career_related else 0) + (10 if attendance is not None and attendance < 75 else 0)
        result.append(dict(course_code=row.get('course_code'), subject=row.get('course_name'), marks=marks,
            attendance=attendance, quiz_attempts=len(quizzes[key]), recent_quiz_accuracy=round(accuracy,1) if accuracy is not None else None,
            mastery=round(mastery,1) if mastery is not None else None, confidence='moderate' if group and marks is not None else 'provisional',
            study_mode=mode, pace_estimate='insufficient_evidence', improvement_points=round(trend,1) if trend is not None else None,
            average_elapsed_seconds=round(sum(q['duration_seconds'] for q in qs)/len(qs),1) if qs else None,
            career_related=career_related, study_priority=round(min(100,priority),1),
            course_visits=sum(p['click_count'] for p in activity), courses_completed=sum(p['status']=='completed' for p in activity)))
    result.sort(key=lambda r: (-r['study_priority'], str(r['subject'])))
    return dict(version='5.0.3', unified_version='4.6', quiz_intelligence=intelligence, overall_learning=overall_learning(result, intelligence), career_goal=profile.get('career_goal'), subjects=result,
        engagement=dict(total_visits=sum(p['click_count'] for p in progress), unique_accessed=sum(p['click_count']>0 for p in progress),
        in_progress=sum(p['status']=='in_progress' for p in progress), completed_self_reported=sum(p['status']=='completed' for p in progress)),
        quiz_records_considered=len(attempts), excluded_quiz_records=excluded,
        notes=['Mastery is a heuristic, not a validated ability score.', 'Document and unmatched quizzes are excluded from subject mastery.', 'Course activity does not increase mastery.', 'Elapsed time is descriptive only.'])
