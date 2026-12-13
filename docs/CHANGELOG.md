# Development history

Descriptive milestones; historical installation commands and release labels are intentionally omitted. Entries summarize supplied guides and later project updates, not a verified Git history.

## Academic assistance and persistent memory

- Added authenticated persistent chat sessions/messages, rename/delete/clear, history pagination and summaries. Context is character-bounded; summaries can omit facts. No cross-session semantic recall. Earlier implementation held a conversation row lock during generation; current contention behavior requires testing.
- Added document quizzes and PDF chat with page-aware retrieval; later fixed explicit page priority and PDF chat error handling.

## Adaptive learning and course engagement

- Added course engagement/progress, duplicate event handling and self-reported completion. Context-menu opens or failed network requests may not be recorded; legacy prerequisite links are not tracked.
- Added on-demand learning profiles: newest 1,000 attempts within 90 days; latest ten per subject for mastery; normalized exact name/code matching, ambiguous/document attempts excluded from academic mastery. Marks blended with quiz accuracy at 12 percentage points of weight per attempt up to 60%. Comparable groups of five permit descriptive improvement estimates, not validated learning speed; retention evidence unavailable.
- Added weekly study planner: default 10 hours, adjustable 1–60, rounded to minutes; Python controls durations and optional AI advice cannot change them. Preferences/plan history not persisted in the documented implementation.
- Added adaptive topic difficulty (prompt target, not calibrated), career/mastery recommendations excluding completed courses, and learning-aware chat with up to eight prioritized subjects. Context failures fall back to existing academic context.
- Unified learning profile with quiz intelligence and descriptive overall learning score; document results do not alter academic mastery.

## Performance and usability

- Cached static prerequisite catalog until restart; avoided unused graph construction; reused progress rows; bounded connection establishment to ten seconds; reused OpenRouter HTTP sessions per thread; released duplicate upload buffers; overlapped dashboard reads and coalesced identical profile GETs by URL/token. No persistent student cache or automatic write/AI retries added in that patch.
- Improved mobile chat layout, themes, cooldown countdown and stale rate-limit notification cleanup.
- Added Gemini chatbot routing with OpenRouter fallback and provider budget controls; retained OpenRouter for quiz/study planning in documented configuration.

## Security hardening and closeout

- Added owner authorization, exact-origin CORS, password minimum length, request caps, targeted escaping and protected account deletion.
- Added persistent PostgreSQL account/provider rate limits and Turnstile authentication protection.
- Serialized recovery issuance/verification/consumption, bounded auth inputs, suppressed email-provider error bodies and corrected Retry-After selection.
- Added keyed OTP hashing, session identifiers, server logout revocation, sessionStorage, account-owned academic records, isolated document processing and security events. Earlier localStorage and client-only logout guidance is superseded.
- Patched four Python dependencies after advisory scan; user reported zero remaining known findings.
- Prepared CSP/security headers, automated authorization checks and recovery count script. Production enforcement and full recovery verification remain pending.

## Validation history

An earlier reconstructed baseline ran 23 offline tests: 22 passed before a PDF page-priority fix and all 23 afterward. Full application startup was not tested in that environment because psycopg, resend and cloudinary were missing. Later security packages passed reported syntax checks and selected isolated extraction tests; these do not establish live security.
