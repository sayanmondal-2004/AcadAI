# AcadAI — AI Academic Advisor

An independent, open-access academic assistance platform combining student-managed academic records with personalized AI guidance. It is not a university-managed grading system.

## Features

- Student dashboard, academic profiles, semester and subject records, attendance and performance analysis.
- Personalized study plans with adjustable weekly time budgets and optional AI guidance.
- Topic and document-based quizzes, instant scoring and stored attempt metrics.
- Adaptive learning profiles, course recommendations and self-reported course progress.
- AI academic advisor with persistent conversation history, academic context and PDF follow-ups.
- Notifications, feedback, profile pictures and email OTP password recovery.
- Responsive desktop/mobile interface with light and dark themes.

## Architecture

```text
Browser / HTML, Tailwind CSS, JavaScript (Vercel)
                 | HTTPS / REST / JWT
                 v
FastAPI + Uvicorn (Render)
  |-- PostgreSQL / Psycopg (Neon)
  |-- Gemini and OpenRouter (AI)
  |-- Resend (password recovery and email)
  |-- Cloudinary (profile pictures)
  +-- Cloudflare Turnstile (bot verification)
```

FastAPI provides OpenAPI documentation at `/docs` where enabled. PostgreSQL stores users, academic profiles, subjects, semesters, notifications, feedback, verification records, quiz attempts, course engagement/progress, chat sessions/messages, rate limits and revoked sessions.

## Getting started

See [Deployment](docs/DEPLOYMENT.md) for local setup, configuration and production deployment. See [Security](docs/SECURITY.md) for protection and privacy, [Testing](docs/TESTING.md) for acceptance checks, and [Changelog](docs/CHANGELOG.md) for development history.

## Academic integrity and privacy

Quizzes are self-assessment tools, not official grades. Attempt them independently. AI output may be incorrect; verify important information with authoritative sources. Relevant academic context, conversation history and extracted document text may be sent to AI providers. Avoid uploading confidential documents. Course completion is self-reported; adaptive scores are descriptive, not validated measures of learning speed.

Registration is open without institutional affiliation or mandatory email verification. Email OTP is used for password recovery.

## Author and license

Sayan Mondal — Computer Science / Engineering Student. GitHub: https://github.com/sayanmondal-2004

Educational and development project. See [LICENSE](LICENSE) if present in the repository.
