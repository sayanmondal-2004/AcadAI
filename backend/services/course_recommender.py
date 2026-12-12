import json
import math
import re
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def catalog():
    return json.loads(Path(__file__).with_name('free_courses.json').read_text(encoding='utf-8'))

def normalize(value):
    return ' '.join(re.findall(r'[a-z0-9]+', str(value).lower()))

def recommend_free_courses(profile, subjects, limit=24):
    career = normalize(profile.get('career_goal', ''))
    latest = {}
    for row in subjects:
        name = normalize(row.get('course_name', ''))
        try:
            marks = float(row['marks'])
            semester = int(row.get('semester', 0))
        except (ValueError, TypeError, KeyError):
            continue
        if not name or not math.isfinite(marks) or not 0 <= marks <= 100:
            continue
        if name not in latest or semester >= latest[name][0]:
            latest[name] = (semester, marks, str(row['course_name']))
    ranked = []
    for course in catalog():
        career_match = bool(career and career in {normalize(c) for c in course['careers']})
        matches = [v for name,v in latest.items() if any(' '+normalize(a)+' ' in ' '+name+' ' for a in course['aliases'])]
        weakest = min(matches, key=lambda v:v[1]) if matches else None
        marks = weakest[1] if weakest else None
        weak = marks is not None and marks < 60
        if not career_match and not weak:
            continue
        level = course['level']
        if level == 'Advanced' and (marks is None or marks < 75):
            continue
        if level == 'Intermediate' and marks is not None and marks < 40:
            continue
        suitable = 20 if (level == 'Beginner' and (marks is None or marks < 60)) or (level == 'Intermediate' and marks is not None and marks >= 60) or (level == 'Advanced' and marks is not None and marks >= 85) else 10
        score = (45 if career_match else 0) + (35*(100-marks)/100 if marks is not None else 0) + suitable
        reason = f"Strengthen {weakest[2]} ({marks:g}/100)." if weak else f"Build skills for {profile.get('career_goal')}."
        if weak and career_match:
            reason += ' Also relevant to your career goal.'
        ranked.append({**course,'score':round(score,1),'reason':reason,'weak_subject':weak,'career_match':career_match,'priority':'High' if weak else 'Career growth'})
    ranked.sort(key=lambda c:(-c['score'],c['title']))
    # Round-robin topics to avoid one subject dominating the first screen.
    selected=[]; counts={}
    for cap in (2,4,100):
        for c in ranked:
            if len(selected)>=limit: return selected
            if c in selected or counts.get(c['topic'],0)>=cap: continue
            selected.append(c); counts[c['topic']]=counts.get(c['topic'],0)+1
    return selected
