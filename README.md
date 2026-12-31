# AI Interviewer

Resume-aware text and video interview practice application built with FastAPI, SQLite, Groq, and a browser-based interface.

## Features

- Candidate session registration
- PDF resume upload and validation
- Resume profile extraction with Groq and safe local fallback
- Text interviews with 6-8 personalized questions
- Video interview mode with a local camera preview, browser speech recognition, and avatar-provider fallback
- Rubric-based final evaluation
- Transcript, feedback, and downloadable PDF report
- Session deletion for privacy

## Setup

```powershell
cd ai_interviewer
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
copy .env.example .env
py -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

Configure `GROQ_API_KEY` and `GROQ_MODEL` in `.env` for AI-generated resume profiles, questions, and evaluations. If no API key is provided, the app uses clearly separated local fallback behavior so the workflow remains usable.

For avatar interviews, configure `BEYOND_PRESENCE_API_KEY` and `BEYOND_PRESENCE_AVATAR_ID`. Browser microphone access requires HTTPS or localhost and user consent. The app automatically falls back to text if the provider is unavailable.

## API

- `POST /api/v1/sessions`
- `GET /api/v1/sessions/{id}`
- `DELETE /api/v1/sessions/{id}`
- `POST /api/v1/sessions/{id}/resume`
- `GET /api/v1/sessions/{id}/resume-profile`
- `POST /api/v1/sessions/{id}/interview/start`
- `GET /api/v1/interviews/{id}/next-question`
- `POST /api/v1/interviews/{id}/answers`
- `POST /api/v1/interviews/{id}/complete`
- `GET /api/v1/interviews/{id}/transcript`
- `GET /api/v1/interviews/{id}/report`
- `GET /api/v1/interviews/{id}/report/pdf`

## Tests

```powershell
py -m pytest
```
