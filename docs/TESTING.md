# Testing and acceptance

Run from repository root in the configured virtual environment:

```bash
python -m unittest discover -s tests -v
python -m compileall -q backend
python -m pip check
# Prefer a separate audit environment:
python -m pip install pip-audit
pip-audit -r requirements.txt
```

Test counts vary with the repository. Invalid PDF warnings in malformed-document tests may be expected. Historical test results are not fresh results for the current checkout.

## Production acceptance checklist

Use disposable accounts and synthetic documents, not real student data. Do not load-test production or delete your primary account.

| Area | Expected result |
|---|---|
| Login/signup | Correct credentials accepted, incorrect rejected; Turnstile works; open registration |
| Authorization | Missing/expired JWT 401; own data 200; foreign student 403; foreign nested resource 403/404 |
| Logout | Replay revoked JWT returns 401; other account remains signed in |
| Password recovery | OTP works once; concurrent attempts cannot reuse reset token; old token rejected after password change |
| Turnstile | Missing, invalid, expired or reused token rejected; fresh challenges for name/password changes |
| Academic profile | Subject/semester/attendance updates persist; existing records remain |
| Quiz | Matched, unmatched and document attempts stored once; server score correct |
| Learning profile | Overall counts include categories; unrelated/document quizzes do not change subject mastery |
| Study plan | 7.25 hours yields 435 minutes; no negative durations; basic plan works if optional AI fails |
| Recommendations | Course visits tracked, completion self-reported; completed course excluded |
| Chat | Separate conversations, rename/delete/clear, history pagination, recall and summary after multiple turns |
| PDF | Synthetic two-page PDF prioritizes requested page; detach/delete clears active attachment |
| Documents | Valid PDF/DOCX/TXT accepted; malformed/oversized files rejected; timeout and memory behavior safe |
| UI | Mobile/desktop, both themes, cooldown and controls recover correctly |
| Notifications/feedback | Own-account operations work; admin routes protected |
| Account deletion | Disposable account only; associated data removed and old JWT rejected |
| CORS/CSP | Approved origin works, foreign origin rejected; preview console checked before CSP enforcement |
| Performance | Compare three warm dashboard reloads separately from cold starts |

## Automated security check

Run `python scripts/security_check.py` if installed from the closeout package. Use two disposable accounts in separate browser profiles. Copy access tokens from DevTools Application > Session Storage into hidden local prompts only. Never share tokens or screenshots containing them. Script checks read-only cross-account routes, logs out account A and replays its token; B remains signed in. Test nested chat/session/document IDs and unauthorized writes separately with synthetic data. A successful logout response or stored revocation row alone is not proof of rejection.

## Rate-limit tests

On staging, verify HTTP 429, Retry-After, recovery and persistence after restart. Temporarily lower provider budgets instead of exhausting real quotas; restore desired settings afterward. Check shared chat/PDF limits, separate upload, quiz, study plan and auth operations. Verify direct requests without Turnstile fail where required. Test rejected CORS origins and legacy CSV download denial.

## Neon read-only checks

```sql
SELECT COUNT(*) AS revoked_session_count FROM revoked_sessions;
SELECT COUNT(*) AS rate_limit_rows FROM api_rate_limits;
```

Use `scripts/recovery_counts.sql` on a separate restore branch as described in Deployment. Compare comparable snapshot times, sample synthetic records and test an isolated backend. Never restore over production for testing. Keep credentials private.

## Completion criteria

Confirm Render and Vercel deployed intended commits, patched dependencies installed, authorization and revocation tests passed, document and AI workflows functional, CSP tested/enforced as intended, and recovery verified. Record actual outcomes; do not mark pending checks as passed. No live tests were executed as part of this documentation merge.
