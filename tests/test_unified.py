import unittest
from backend.services.adaptive_learning_service import build_profile
from backend.services.adaptive_study_planner import build_timetable
from backend.services.chat_learning_context import compact_learning_context
from backend.services.adaptive_recommendations import quiz_level,rank_courses
class Unified(unittest.TestCase):
    def test_all(self):
        subjects=[dict(course_code='CN',course_name='Networks',marks=70,attendance_percent=80)]
        q=dict(subject='Networks',topic='TCP',source='topic',score=3,total=5,duration_seconds=10)
        p=build_profile({},subjects,[q,dict(q,subject='Python',score=1),dict(q,subject='Python',score=1),dict(q,source='document',score=5)],[],[])
        self.assertEqual(p['quiz_intelligence']['overall']['accuracy'],50)
        self.assertEqual(p['subjects'][0]['mastery'],68.8)
        self.assertEqual(quiz_level(p,'Python'),'beginner')
        self.assertEqual(compact_learning_context(p,'quiz')['quiz_intelligence']['overall']['attempts'],4)
        plan,days,total=build_timetable(p,10)
        self.assertEqual(sum(x['weekly_minutes'] for x in plan),600)
        self.assertEqual(sum(x['minutes'] for x in days),600)
        self.assertEqual(plan[-1]['course_code'],'ENRICHMENT')
        c=dict(id='p',title='Python',topic='python',aliases=['python'],careers=[],level='Beginner')
        self.assertEqual(rank_courses(p,[],[c])[0]['id'],'p')
    def test_empty(self):
        p=build_profile({},[],[],[],[])
        self.assertIsNone(p['overall_learning']['score'])
        self.assertIsNone(p['quiz_intelligence']['overall']['accuracy'])
