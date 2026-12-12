from backend.services.adaptive_learning_service import norm

def quiz_level(profile, subject):
    matches = [s for s in profile['subjects'] if norm(subject) in (norm(s['subject']), norm(s['course_code']))]
    if len(matches) != 1:
        evidence=[x for x in profile.get('quiz_intelligence',{}).get('interests',[]) if x['subject']==norm(subject) and x['category']=='independent']
        if len(evidence)==1 and evidence[0]['attempts']>=2 and evidence[0]['accuracy']<60: return 'beginner'
        return 'intermediate'
    s = matches[0]
    return {'supported':'beginner','accelerated':'advanced'}.get(s['study_mode'],'intermediate')

def rank_courses(profile, progress, catalog, limit=24):
    statuses = {p['course_id']:p['status'] for p in progress}
    career = norm(profile.get('career_goal'))
    ranked = []
    for c in catalog:
        if statuses.get(c['id']) == 'completed': continue
        matches = [s for s in profile['subjects'] if any(norm(a) and ' '+norm(a)+' ' in ' '+norm(s['subject'])+' ' for a in c['aliases'])]
        s = max(matches,key=lambda s:s['study_priority'],default=None)
        mastery = s['mastery'] if s else None
        weak = mastery is not None and mastery < 60
        relevant = bool(career and career in {norm(x) for x in c['careers']})
        interests=[x for x in profile.get("quiz_intelligence",{}).get("interests",[]) if x["subject"] in {norm(a) for a in c["aliases"]}]
        interest=bool(interests)
        if not (weak or relevant or interest): continue
        level = c['level'].lower()
        if level == 'advanced' and (not s or s['study_mode'] != 'accelerated'): continue
        if level == 'intermediate' and (mastery is None or mastery < 40): continue
        preferred = quiz_level(profile,s['subject']) if s else 'beginner'
        score = (35 if relevant else 15 if interest else 0) + (40*(100-mastery)/100 if mastery is not None else 0) + (20 if level==preferred else 10) + (5 if statuses.get(c['id'])=='in_progress' else 0)
        reason = ('Strengthen '+s['subject']+' based on recent learning evidence.') if weak else 'Build skills for your career goal.' if relevant else 'Explore a subject from your quiz history.'
        if statuses.get(c['id'])=='in_progress': reason += ' Continue your saved course.'
        ranked.append({**c,'score':round(score,1),'reason':reason,'weak_subject':weak,'career_match':relevant,'priority':'High' if weak else 'Career growth' if relevant else 'Quiz interest'})
    ranked.sort(key=lambda c:(-c['score'],c['title']))
    selected=[]; counts={}
    for cap in (2,4,100):
        for c in ranked:
            if len(selected)>=limit: return selected
            if c in selected or counts.get(c['topic'],0)>=cap: continue
            selected.append(c); counts[c['topic']]=counts.get(c['topic'],0)+1
    return selected
