import unittest
from backend.services.chat_learning_context import compact_learning_context

class ContextTests(unittest.TestCase):
    def test_mentioned_subject_and_bound(self):
        subjects=[dict(subject=f'Subject {i}',course_code=f'C{i}',study_priority=100-i,marks=70) for i in range(12)]
        result=compact_learning_context({'subjects':subjects},'Help with C11')
        self.assertEqual(result['subjects'][0]['course_code'],'C11')
        self.assertEqual(len(result['subjects']),8)
        self.assertEqual(result['subject_count'],12)
    def test_missing_and_private_fields(self):
        result=compact_learning_context({'student_id':'private','subjects':[{'subject':'Math','student_id':'private','study_priority':20}]},'Math')
        self.assertNotIn('private',str(result))
        self.assertIsNone(result['subjects'][0]['recent_quiz_accuracy'])
    def test_empty(self):
        self.assertEqual(compact_learning_context({},'Hello')['subjects'],[])
