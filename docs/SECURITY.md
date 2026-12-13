# Security and privacy

## Current protection and policy

Open signup is intentional; no institutional identity check or mandatory email verification. Incorrect or third-party email registration can cause recovery problems. Student IDs must not grant access to pre-existing third-party records. The consolidated update replaces legacy CSV record retrieval with account-owned PostgreSQL subjects; review any other CSV consumers before removing files.

- JWT signature, expiry, issuer, audience and ownership checks; password-derived invalidation on password change. Documented JWT lifetime: 12 hours.
- Unique JWT session identifiers and PostgreSQL `revoked_sessions` storage. Logout revokes the current token, not all devices; offline logout cannot guarantee server revocation.
- Browser sessionStorage reduces persistence but remains JavaScript-readable; new tabs may require login. HttpOnly cookies and CSRF architecture are not implemented.
- Salted PBKDF2 password hashing; new passwords at least 12 characters per earlier security guide. Keyed HMAC recovery hashing, transaction locks, one-time reset consumption and invalidation of older reset credentials.
- Turnstile server validation of hostname, action, expiry and single use for login, signup, name/password changes and forgot-password API. Password change followed by automatic login requires fresh challenges. OTP verification and final reset retain separate controls.
- Exact-origin CORS, request limits, targeted output escaping, administrative key protection and security logging without credentials. No durable audit database or alerting is documented.

## Rate limits

Documented defaults; verify deployed overrides before relying on them.

| Environment variable / operation | Default |
|---|---|
| RATE_CHAT | 5/min/account |
| RATE_PDF_CHAT | 3/min/account, also general chat budget |
| RATE_PDF_UPLOAD | 5/10 min/account |
| RATE_QUIZ | 3/min/account, shared topic/document |
| RATE_STUDY_PLAN | 2/min/account |
| RATE_LOGIN_ACCOUNT | 5/5 min/account, all attempts |
| RATE_SIGNUP_ACCOUNT | 3/hour |
| RATE_RESET_ACCOUNT | 3/hour |
| Name/password changes combined | 5/5 min/account; 15/5 min/IP |
| OTP verification and reset completion | 10/15 min/email each |
| RATE_GEMINI_RPM / RATE_GEMINI_DAILY | 12/min / 450 per 24h |
| RATE_OPENROUTER_RPM / RATE_OPENROUTER_DAILY | 10/min / 45 per 24h |
| RATE_GEMINI_CONCURRENT / RATE_OPENROUTER_CONCURRENT | 2 each per process |
| General IP middleware | 120/min, process-local |

Account/provider counters persist in PostgreSQL; expired rows cleaned opportunistically. Database errors fail closed with 503. Provider windows are local fixed windows, not verified provider quotas or token limits. Retries, summaries and fallback attempts count; local quota rejection does not trigger fallback. Optional study advice may be omitted. IP trust depends on proxy configuration; shared networks and account-targeted throttling may affect legitimate users.

HTTP 429 uses Retry-After; frontend countdown disables relevant controls without automatic retry. Invalid headers produce generic errors; reload resets visible countdown, not server enforcement. PDF upload has a separate cooldown; normal and PDF chat share a conservative cooldown.

## Documents and AI

Latest project limits reported: 25 MB, 200 PDF pages and 500,000 extracted characters; older README limits are superseded. PDF/DOCX/TXT parsing uses a child process with a 25-second wall timeout, Linux 15-second CPU soft limit and 512 MiB address-space ceiling; one child per backend process. This is not a full sandbox; combined memory use needs production testing. Scanned PDFs without extractable text are unsupported. DOCX expansion is bounded. Document content and relevant context may reach AI providers; prompt-injection defenses and context minimization are best effort. Do not submit confidential information. Account deletion does not guarantee deletion from backups or third-party retention.

## CSP and dependencies

Final closeout supplies CSP and other security headers; enforcement remains unverified. Inline/eval permissions retained for Tailwind compatibility mean partial XSS mitigation only. Move inline scripts to external files and compile Tailwind before strict enforcement. Review external CDN versions, DOMPurify and marked; scan Git history for secrets and rotate exposed credentials.

User reported `pip check` passed and `pip-audit` found no known vulnerabilities after patching certifi, dnspython, urllib3 and pyasn1. This is a point-in-time result, not a guarantee; production dependency deployment and future scans require verification.

## Verification status

Render login/logout and Neon revocation record storage were observed in the project conversation. Full revoked-token rejection, cross-account and nested-resource authorization, CSP enforcement, recovery restoration, provider privacy, concurrency and live document regression tests remain unconfirmed. Static audits and syntax checks are not penetration testing. Vercel firewall does not protect direct Render requests. See Testing for acceptance procedures.
