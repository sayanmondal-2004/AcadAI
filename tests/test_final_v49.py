"""Offline regression tests. No live database, AI calls, or student records."""
import unittest
from unittest.mock import patch
from backend.services.adaptive_learning_service import build_profile
from backend.services.adaptive_study_planner import build_timetable
from backend.services.adaptive_recommendations import rank_courses, quiz_level
from backend.services.chat_learning_context import compact_learning_context
from backend.services.document_service import extract_document, retrieve_pdf
from backend.services.course_recommender import catalog
from backend.services.security_service import allowed_origins


def attempt(subject, source='topic', score=4):
    return dict(subject=subject, topic='Basics', source=source, difficulty='intermediate', score=score,total=5,duration_seconds=30)

def profile(attempts=(), progress=(), marks=50):
    return build_profile({'career_goal':'AI/ML Engineer'},[dict(course_code='CSE103',course_name='Computer Networks',marks=marks,attendance_percent=80)], attempts, progress, catalog())

class LearningTests(unittest.TestCase):
    def test_categories(self):
        p=profile([attempt('CSE103'),attempt('Python'),attempt('Computer Networks','document',5)])
        self.assertEqual([p['quiz_intelligence']['categories'][k]['attempts'] for k in ('academic','independent','document')],[1,1,1])
        self.assertEqual(p['quiz_intelligence']['overall']['accuracy'],86.7)
    def test_mastery_isolation(self):
        self.assertEqual(profile()['subjects'][0]['mastery'],profile([attempt('Python'),attempt('CSE103','document',5)])['subjects'][0]['mastery'])
    def test_matched_quiz_changes_mastery(self):
        self.assertGreater(profile([attempt('CSE103')])['subjects'][0]['mastery'],50)
    def test_missing_evidence(self):
        self.assertEqual(profile()['overall_learning']['score'],50)
        self.assertIsNone(profile(marks=None)['overall_learning']['score'])
    def test_invalid_scores(self):
        p=profile([attempt('CSE103',score=6)])
        self.assertEqual(p['quiz_intelligence']['invalid_records'],1)
        self.assertEqual(p['subjects'][0]['quiz_attempts'],0)
    def test_clicks_not_mastery(self):
        p=profile(progress=[dict(course_id=catalog()[0]['id'],click_count=20,status='completed')])
        self.assertEqual(p['subjects'][0]['mastery'],50)
        self.assertEqual(p['engagement']['total_visits'],20)
    def test_pace_not_inferred(self):
        self.assertEqual(profile([attempt('CSE103')])['subjects'][0]['pace_estimate'],'insufficient_evidence')
    def test_independent_difficulty(self):
        self.assertEqual(quiz_level(profile([attempt('Python',score=1)]*2),'Python'),'beginner')
    def test_chat_all_categories(self):
        c=compact_learning_context(profile([attempt('Python'),attempt('CSE103','document')]),'quiz results')
        self.assertEqual(c['quiz_intelligence']['overall']['attempts'],2)
        self.assertEqual(c['quiz_intelligence']['categories']['document']['attempts'],1)
    def test_timetable_budget(self):
        for hours in (1,2,7.25,10,60):
            with self.subTest(hours=hours):
                plan,days,total=build_timetable(profile([attempt('Python')]),hours)
                self.assertEqual(total,round(hours*60))
                self.assertEqual(sum(x['weekly_minutes'] for x in plan),total)
                self.assertEqual(sum(x['minutes'] for x in days),total)
                self.assertEqual(sum(s['minutes'] for d in days for s in d['sessions']),total)
                self.assertLessEqual(sum(x['weekly_minutes'] for x in plan if x['course_code']=='ENRICHMENT'),45)
    def test_timetable_invalid_hours(self):
        for hours in (0,61,float('nan')):
            with self.assertRaises(ValueError): build_timetable(profile(),hours)
    def test_completed_courses_excluded(self):
        p=profile([attempt('Python')]); courses=rank_courses(p,[],catalog())
        self.assertTrue(courses)
        cid=courses[0]['id']
        self.assertNotIn(cid,[c['id'] for c in rank_courses(p,[dict(course_id=cid,status='completed')],catalog())])
    def test_catalog_integrity(self):
        courses=catalog(); self.assertEqual(len({c['id'] for c in courses}),len(courses))
        self.assertTrue(all(c['url'].startswith('https://') for c in courses))

class DocumentTests(unittest.TestCase):
    def test_text(self):
        text='Network protocols and routing. '*10
        self.assertEqual(extract_document('notes.txt',text.encode()),text.strip())
    def test_invalid_documents(self):
        for name,body in [('notes.txt',b''),('notes.exe',b'x'*200),('notes.pdf',b'bad pdf')]:
            with self.subTest(name=name),self.assertRaises(ValueError): extract_document(name,body)
    def test_page_retrieval(self):
        result=retrieve_pdf(['Routing '*30,'Mutual exclusion '*30],'Explain page 2')
        self.assertTrue(result.startswith('[PDF page 2]'))
    def test_origin_allowlist(self):
        with patch.dict('os.environ',{'FRONTEND_ORIGINS':'https://example.com/, *, https://other.example'}):
            self.assertEqual(allowed_origins(),['https://example.com','https://other.example'])

if __name__=='__main__': unittest.main()
