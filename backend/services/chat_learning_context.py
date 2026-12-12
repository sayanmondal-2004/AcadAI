"""Bounded, read-only summary of the authenticated student's learning profile."""
import re


def compact_learning_context(profile, message):
    def norm(value):
        return ' '.join(re.findall(r'[a-z0-9]+', str(value or '').lower()))
    query = ' ' + norm(message) + ' '
    subjects = profile.get('subjects', [])
    def mentioned(s):
        return any(norm(s.get(k)) and ' ' + norm(s[k]) + ' ' in query for k in ('subject', 'course_code'))
    ordered = sorted(subjects, key=lambda s: (not mentioned(s), -s.get('study_priority', 0)))
    fields = ('marks', 'attendance', 'quiz_attempts', 'recent_quiz_accuracy', 'confidence', 'study_mode', 'career_related', 'course_visits', 'courses_completed')
    selected = []
    for s in ordered[:8]:
        selected.append({'subject': str(s.get('subject') or '')[:120], 'course_code': str(s.get('course_code') or '')[:40], **{k: s.get(k) for k in fields}})
    engagement = profile.get('engagement', {})
    return {'career_goal': str(profile.get('career_goal') or '')[:120], 'subjects': selected, 'subject_count': len(subjects), 'engagement': {k: engagement.get(k) for k in ('total_visits','unique_accessed','in_progress','completed_self_reported')}, 'quiz_intelligence': {k: profile.get('quiz_intelligence', {}).get(k) for k in ('overall','categories','recent','scope')}, 'overall_learning': profile.get('overall_learning'), 'notes': 'Subjects ordered by explicit mention then study priority. Quiz accuracy is aggregate recent matching topic quizzes; course completion is self-reported. No saved timetable or measured learning speed.'}
