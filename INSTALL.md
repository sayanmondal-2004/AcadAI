# AcadAI V2.1 — Chat memory

Back up Neon and commit your current working version first. Copy the included backend and frontend files into matching paths; do not replace whole directories. main.py is unchanged: initialize_database already runs at startup.

1. Generate a secret locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Set JWT_SECRET to that value in Render Environment and your local .env. Never commit it. Keep DATABASE_URL and AI provider variables unchanged. Set the secret before deploying this backend; login requires it.
2. `pip install -r requirements.txt`
3. `python -m uvicorn backend.main:app --reload` (with local environment and project dependencies configured). Startup creates chat_sessions and chat_messages and indexes; no manual SQL needed. Use a test database first.
4. `git add backend/database.py backend/routes/auth.py backend/routes/chatbot.py backend/services/chat_auth.py backend/services/memory_service.py backend/services/model_service.py backend/services/chatbot_service.py frontend/chatbot.html frontend/login.html frontend/js/auth.js requirements.txt`
5. `git commit -m "Add persistent authenticated chatbot memory"` then `git push origin main`. Ensure Render backend is live before using new frontend. Log out and sign in again. Existing browser sessions need new tokens.

## Acceptance tests
- Login and password-update automatic login; logout and re-login.
- Ask chatbot to remember a fictional subject; ask a follow-up; refresh, logout and sign in on another browser; reopen conversation.
- Create separate conversation, rename, delete, clear all; test older messages pagination (>100 messages).
- With two test accounts, verify missing/expired token returns 401, another student's URL returns 403, another student's session UUID returns 404. Test password change invalidates old token and account deletion cascades.
- Send 12+ turns; check summary and summary_through in Neon; original messages should remain. Test simultaneous sends and AI failure (no partial message pair saved).
- Regression-test quiz, study plan, profile and recommendations. Test both providers.

## Design and limitations
JWT HS256 expires in 12 hours; password change invalidates tokens. Browser localStorage retains token, so XSS is a risk; logout removes local token but does not revoke a copied token. Other legacy routes are not comprehensively secured. Account deletion now requires ownership and supports both existing URL variants. No cross-session semantic recall. Context is capped by characters (not exact model tokens); summaries may omit facts and failed summaries leave older content outside recent context. History UI uses a responsive selector rather than a dedicated sidebar. History is stored until deleted; relevant context is sent to the selected AI provider. No new rate limiter; add before public production. Per-conversation database row lock is held during generation to prevent interleaving; slow providers may cause timeouts or database contention. No live Neon/Render/provider/browser integration testing was performed. Python compilation and JavaScript syntax checks passed. Existing application routes not supplied are not included or modified.
