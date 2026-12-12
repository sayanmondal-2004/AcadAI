"""Budget-constrained weekly planning; all durations are integer minutes."""
import math
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlparse
from backend.services.adaptive_learning_service import norm

DAYS = ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')
ACTIVITIES = {
    'supported': [('Foundation review',40),('Guided practice',25),('Revision and active recall',25),('Self-assessment',10)],
    'standard': [('Concept review',30),('Independent practice',40),('Revision and active recall',20),('Self-assessment',10)],
    'accelerated': [('Concept review',15),('Advanced practice',60),('Revision and active recall',15),('Self-assessment',10)],
}

def allocate(total, weights):
    if not weights: return []
    denominator = sum(weights)
    raw = [total*w/denominator for w in weights]
    result = [math.floor(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: (-(raw[i]-result[i]),i))[:total-sum(result)]:
        result[i] += 1
    return result

def build_timetable(profile, weekly_hours, courses=(), progress=()):
    if not math.isfinite(weekly_hours) or not 1 <= weekly_hours <= 60:
        raise ValueError('Weekly study hours must be between 1 and 60.')
    total = int((Decimal(str(weekly_hours))*60).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    subjects = sorted(profile['subjects'], key=lambda s: (-s['study_priority'],str(s['subject'])))
    if not subjects: raise ValueError('Add academic subjects before generating a plan.')
    # One optional enrichment block, kept distinct from academic mastery.
    interests=profile.get('quiz_intelligence',{}).get('interests',[])
    known={norm(s['subject']) for s in subjects}|{norm(s['course_code']) for s in subjects}
    extra=next((x for x in interests if x['subject'] not in known),None)
    if not extra and profile.get('quiz_intelligence',{}).get('categories',{}).get('document',{}).get('attempts',0):
        extra={'category':'document','subject':'recent study material'}
    enrichment=min(total//10,45) if extra and total>=120 else 0
    academic_total=total-enrichment
    # Give each subject a small baseline when the budget permits.
    baseline = min(10,academic_total//len(subjects))
    shares = allocate(academic_total-baseline*len(subjects), [max(5,s['study_priority']) for s in subjects])
    status = {r['course_id']:r['status'] for r in progress}
    plan=[]; tasks=[]
    for s,share in zip(subjects,shares):
        minutes=share+baseline
        mode=s['study_mode'] if s['study_mode'] in ACTIVITIES else 'standard'
        activities=[dict(activity=a,minutes=m) for (a,_),m in zip(ACTIVITIES[mode],allocate(minutes,[w for _,w in ACTIVITIES[mode]])) if m]
        name=norm(s['subject']); levels={'supported':('Beginner',),'standard':('Beginner','Intermediate'),'accelerated':('Intermediate','Advanced')}[mode]
        candidates=[c for c in courses if c.get('level') in levels and status.get(c['id'])!='completed' and urlparse(c.get('url','')).scheme=='https' and any(norm(a) and ' '+norm(a)+' ' in ' '+name+' ' for a in c.get('aliases',[]))]
        candidates.sort(key=lambda c:(status.get(c['id'])!='in_progress', norm(profile.get('career_goal')) not in {norm(x) for x in c.get('careers',[])},c['id']))
        resource={k:candidates[0][k] for k in ('id','title','url','provider')} if candidates else None
        reason='More foundation review and guided practice.' if mode=='supported' else 'More challenging practice with continued revision.' if mode=='accelerated' else 'Balanced concept review, practice and revision.'
        if s.get('quiz_attempts'): reason+=' Recent subject quiz results inform this allocation.'
        else: reason+=' Based on available academic records.'
        plan.append(dict(course_code=s['course_code'],course_name=s['subject'],marks=s['marks'],attendance=s['attendance'],priority=s['study_priority'],weekly_hours=round(minutes/60,4),weekly_minutes=minutes,activities=activities,reason=reason,resource=resource))
        for a in activities:
            left=a['minutes']
            while left:
                chunk=min(45,left); left-=chunk
                tasks.append(dict(course_code=s['course_code'],subject=s['subject'],activity=a['activity'],minutes=chunk))
    if enrichment:
        label='Independent learning: ' + extra['subject'] if extra['category']=='independent' else 'Document review: ' + extra['subject']
        activity='Review and self-assessment'
        plan.append(dict(course_code='ENRICHMENT',course_name=label,marks=None,attendance=None,priority=0,weekly_hours=round(enrichment/60,4),weekly_minutes=enrichment,activities=[dict(activity=activity,minutes=enrichment)],reason='Optional enrichment from recent quiz interests; not academic mastery.',resource=None))
        tasks.append(dict(course_code='ENRICHMENT',subject=label,activity=activity,minutes=enrichment))
    # Spread workload over seven days, with exact daily capacity and no lost minutes.
    days=[dict(day=d,minutes=0,sessions=[]) for d in DAYS]
    capacities=allocate(total,[1]*7)
    for task in tasks:
        left=task['minutes']
        while left:
            i=max(range(7),key=lambda i:(capacities[i]-days[i]['minutes'],-i))
            amount=min(left,capacities[i]-days[i]['minutes'])
            days[i]['sessions'].append({**task,'minutes':amount})
            days[i]['minutes']+=amount; left-=amount
    return plan,days,total
