# AB DEV APP STORE

Professional Digital App Marketplace by AB DEV STUDIO.

This repository contains the starter implementation for the AB DEV APP STORE, including a FastAPI backend, web frontend, account authentication, app catalogue, admin publishing workflow, and local development setup.

## Stack
- Python 3.11+
- FastAPI
- SQLAlchemy
- SQLite for local fallback; PostgreSQL via Docker Compose
- HTML, CSS, and JavaScript frontend

## Quick start
1. Copy `.env.example` to `.env` and set your own secret values.
2. Install dependencies: `pip install -r requirements.txt`
3. Run the app: `uvicorn backend.app.main:app --reload`
4. Open `http://127.0.0.1:8000`

Or use `docker compose up --build` for the container setup.

## Important setup notes
- Configure SMTP before relying on email verification.
- Configure Google OAuth credentials before enabling Google sign-in.
- Configure persistent object storage before production deployment.
- Upload validation and optional antivirus integration are safeguards, not a guarantee that every file is safe.
- Review the security settings, rate limits, secrets, backups, and deployment configuration before making this public.

Never commit `.env`, passwords, API keys, OAuth secrets, or private signing keys.

## Status
Starter project; not yet production-certified. Test and harden it before handling real users or distributing uploaded applications.
