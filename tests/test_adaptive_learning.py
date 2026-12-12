import unittest
from backend.services.adaptive_learning_service import build_profile

class LearningTests(unittest.TestCase):
    def test_profile(self):
        subjects=[dict(course_code='DS',course_name='Distributed Systems',marks=70,attendance_percent=80)]
        q=dict(subject='Distributed Systems',topic='Mutual exclusion',source='topic',difficulty='unclassified',score=3,total=5,duration_seconds=10)
        p=build_profile({},subjects,[q,dict(q,source='document')],[],[])
        r=p['subjects'][0]
        self.assertEqual(r['mastery'],68.8)
        self.assertEqual(r['study_mode'],'standard')
        self.assertEqual(r['pace_estimate'],'insufficient_evidence')
        self.assertEqual(p['excluded_quiz_records'],1)
        activity=[dict(course_id='x',click_count=99,status='completed')]
        self.assertEqual(build_profile({},subjects,[q],activity,[])['subjects'][0]['mastery'],r['mastery'])
    def test_empty(self):
        self.assertEqual(build_profile({},[],[],[],[])['subjects'],[])
    def test_ambiguous(self):
        rows=[dict(course_code=c,course_name='Math',marks=50) for c in ('A','B')]
        q=dict(subject='Math',source='topic',score=5,total=5)
        self.assertEqual(build_profile({},rows,[q],[],[])['excluded_quiz_records'],1)

if __name__=='__main__': unittest.main()
