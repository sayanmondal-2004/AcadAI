BEGIN READ ONLY;
SELECT 'users' AS relation, count(*) FROM users
UNION ALL SELECT 'academic_profiles', count(*) FROM academic_profiles
UNION ALL SELECT 'academic_subjects', count(*) FROM academic_subjects
UNION ALL SELECT 'chat_sessions', count(*) FROM chat_sessions
UNION ALL SELECT 'chat_messages', count(*) FROM chat_messages
UNION ALL SELECT 'quiz_attempts', count(*) FROM quiz_attempts;
ROLLBACK;
