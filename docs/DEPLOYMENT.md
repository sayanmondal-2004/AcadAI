# Deployment and maintenance

## Local setup

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

Configure `.env` before starting the backend. Local API: http://127.0.0.1:8000. Serve the frontend with its existing development configuration and ensure its API base URL and allowed origin match the backend.

## Environment configuration

Keep existing production values. The following names are documented in the supplied guides and project configuration history; confirm against current source before changing them.

| Variable | Purpose |
|---|---|
| DATABASE_URL | Neon PostgreSQL connection |
| JWT_SECRET | Stable private signing secret |
| FRONTEND_ORIGINS | Exact allowed frontend origins, comma-separated |
| AI_PROVIDER, CHATBOT_PROVIDER | AI routing |
| OPENROUTER_API_KEY, OPENROUTER_MODEL | OpenRouter credentials/model |
| GEMINI_API_KEY, GEMINI_MODEL | Gemini credentials/model |
| RESEND_API_KEY, RESEND_FROM_EMAIL | Email recovery and verified sender |
| ADMIN_NOTIFICATION_KEY | Administrative notification authorization |
| TURNSTILE_ENABLED | Enable bot verification |
| TURNSTILE_SITE_KEY | Public widget key |
| TURNSTILE_SECRET_KEY | Private verification key |
| TURNSTILE_HOSTNAMES | Comma-separated hostnames, no scheme/path |

Retain existing Cloudinary configuration. Generate a JWT secret only for a new installation (`python -c "import secrets; print(secrets.token_urlsafe(48))"`); replacing an existing secret invalidates sessions and keyed recovery credentials. Never commit `.env`, tokens or database dumps.

## Production deployment

1. Back up Neon and commit the working source before changes.
2. Run tests and dependency checks (see Testing).
3. Stage only intended files; review `git diff --cached --check` and `git diff --cached --stat`.
4. Push to GitHub; deploy Render backend before coordinated Vercel frontend changes. Verify both deployments and smoke-test.
5. Keep the exact Vercel origin in FRONTEND_ORIGINS. Keep Vercel firewall and bot protection active.

Startup initializes required tables, including `chat_sessions`, `chat_messages`, `api_rate_limits` and `revoked_sessions`. Do not rerun a legacy migration on a working database without reviewing its SQL. `scripts/neon_migration.sql` is a manual SQL script, not Python. If needed, use Neon SQL Editor or `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f scripts/neon_migration.sql` against a test database first.

## Turnstile and CSP

For a new setup, create a Managed Turnstile widget for the exact frontend hostname. Configure backend keys and hostnames, deploy compatible frontend/backend, then enable verification. Existing working setup needs no change. The public configuration endpoint exposes only enabled state and public key.

Merge CSP/security headers into `vercel.json` at the actual Vercel project root; preserve existing routing/build settings. Preview using `Content-Security-Policy-Report-Only` before enforcement. Inspect console violations across all pages, including Turnstile, Tailwind, markdown and avatars. Revert header changes if functionality breaks. See Security for limitations.

## Backup and recovery

Check Neon restore history and plan availability. Create a separate restore branch at a known timestamp; compare source and restored counts at comparable snapshot times using `scripts/recovery_counts.sql`, inspect synthetic records and test an isolated backend. Counts alone do not prove integrity. Never restore over production as a test. If restore history is unavailable, use a direct (not pooled) connection with compatible `pg_dump` custom-format and `pg_restore` tools into a separate empty database. Store backups privately and encrypted; never commit dumps. Delete temporary branches only after verification.

## Rollback

Revert the relevant Git commit and redeploy affected services. Review database compatibility before reverting schema-dependent code. Do not delete session or rate-limit tables to troubleshoot. Disabling Turnstile is an emergency rollback that reduces protection; rate limits remain. No live recovery test is claimed by these documents.
