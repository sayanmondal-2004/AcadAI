import unittest
from backend.services.adaptive_study_planner import build_timetable

class PlannerTests(unittest.TestCase):
    def profile(self):
        return {'subjects':[dict(course_code=str(i),subject='Python' if i==0 else f'Subject {i}',marks=40 if i==0 else 80,attendance=80,study_priority=80 if i==0 else 20,study_mode='supported' if i==0 else 'standard',quiz_attempts=1) for i in range(8)]}
    def test_budget(self):
        for hours in (1,1.5,10,60):
            plan,days,total=build_timetable(self.profile(),hours)
            self.assertEqual(sum(s['weekly_minutes'] for s in plan),total)
            self.assertEqual(sum(d['minutes'] for d in days),total)
            for s in plan:
                self.assertEqual(sum(a['minutes'] for a in s['activities']),s['weekly_minutes'])
                self.assertEqual(sum(a['minutes'] for d in days for a in d['sessions'] if a['course_code']==s['course_code']),s['weekly_minutes'])
            for d in days:
                self.assertEqual(sum(a['minutes'] for a in d['sessions']),d['minutes'])
                self.assertTrue(all(0<a['minutes']<=45 for a in d['sessions']))
            self.assertGreaterEqual(plan[0]['weekly_minutes'],plan[-1]['weekly_minutes'])
    def test_invalid(self):
        for hours in (0,61,float('nan')):
            with self.assertRaises(ValueError): build_timetable(self.profile(),hours)
    def test_resources(self):
        c=dict(id='p',title='Python',url='https://example.org',provider='Example',aliases=['python'],level='Beginner')
        self.assertEqual(build_timetable(self.profile(),10,[c])[0][0]['resource']['id'],'p')
        self.assertIsNone(build_timetable(self.profile(),10,[c],[dict(course_id='p',status='completed')])[0][0]['resource'])
