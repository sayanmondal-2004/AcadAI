"""Unified descriptive evidence; document labels alone do not establish mastery."""
import re
from collections import defaultdict

def norm(v):
    return ' '.join(re.findall(r'[a-z0-9]+',str(v or '').lower()))

def stats(rows):
    total=sum(q['total'] for q in rows)
    correct=sum(q['score'] for q in rows)
    return dict(attempts=len(rows), correct=correct, questions=total, accuracy=round(100*correct/total,1) if total else None)

def summarize_quizzes(attempts,names,latest):
    groups={k:[] for k in ('academic','independent','document')}
    topics=defaultdict(list); recent=[]; invalid=0
    for q in attempts:
        score,total=q.get('score'),q.get('total')
        if type(score) is not int or type(total) is not int or not 0<=score<=total or total<=0 or q.get('source') not in ('topic','document'):
            invalid+=1; continue
        key=norm(q.get('subject')); matches=bool(str(q.get('course_code') or '').strip())
        category='document' if q['source']=='document' else 'academic' if matches else 'independent'
        groups[category].append(q)
        if category!='academic' and key and key not in ('study material','document','uploaded pdf'):
            topics[(category,key)].append(q)
        if len(recent)<10:
            recent.append(dict(category=category,subject=str(q.get('subject') or '')[:120],topic=str(q.get('topic') or '')[:120],score=score,total=total,difficulty=str(q.get('difficulty') or '')[:30]))
    interests=[dict(category=c,subject=k,**stats(v)) for (c,k),v in topics.items()]
    interests.sort(key=lambda x:(-x['attempts'],x['subject']))
    return dict(overall=stats([q for v in groups.values() for q in v]),categories={k:stats(v) for k,v in groups.items()},interests=interests[:30],recent=recent,invalid_records=invalid,scope='Latest 1000 attempts within 90 days; Only explicitly linked topic quizzes are academic; legacy unlinked attempts are independent.')

def overall_learning(subjects,intelligence):
    marks=[s['marks'] for s in subjects if s.get('marks') is not None]
    parts=[(45,sum(marks)/len(marks),1)] if marks else []
    for k,w in [('academic',25),('independent',15),('document',15)]:
        x=intelligence['categories'][k]
        if x['attempts']: parts.append((w,x['accuracy'],min(1,x['attempts']/5)))
    denominator=sum(w*c for w,v,c in parts)
    return dict(score=round(sum(w*v*c for w,v,c in parts)/denominator,1) if denominator else None,confidence='provisional',notes='Descriptive heuristic; missing categories omitted and small quiz samples downweighted. Not learning speed.')
