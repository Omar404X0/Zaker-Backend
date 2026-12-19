# Mozakra API (FastAPI + SQLAlchemy + PostgreSQL)

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # then put your Neon DATABASE_URL (or delete the line to use local SQLite)
uvicorn app.main:app --reload
```
Docs: http://localhost:8000/docs. Tables are created and the 100 questions are loaded automatically on startup
(re-running updates the questions in place, nothing is duplicated). Manual load: `python -m app.seed`.

Tests: `pip install -r requirements-dev.txt && pytest`

## Deploy
1. **Neon**: create a project, copy the connection string.
2. **GitHub**: push this folder as its own repo.
3. **Render**: New > Blueprint (reads `render.yaml`), or New > Web Service with
   build `pip install -r requirements.txt` and start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
   Set `DATABASE_URL` (Neon) and `ALLOWED_ORIGINS` (your Vercel URL, no trailing slash).
4. Check `https://YOUR-API.onrender.com/health`.

Render's free plan sleeps after ~15 minutes idle, so the first request can take about 50 seconds.

## Endpoints
| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness check (does not touch the DB) |
| GET | `/topics` | Topics with question counts |
| GET | `/questions?limit=N` | N random questions, no answers |
| POST | `/check` | Practice mode: right answer + explanation for one question |
| POST | `/exams` | Start an exam simulation (default 30 questions, 50 minutes, random from all topics) |
| GET | `/exams/{id}` | Resume an exam (never contains answers) |
| POST | `/exams/{id}/submit` | Grade it. Answers and explanations are returned only now |
| GET | `/exams/{id}/result` | Result of a submitted exam (403 before submission) |

The timer is enforced from the server's `started_at`; a submission after the deadline plus 20 seconds
is flagged `late: true`.

## Editing questions
Edit `data/questions.json` (fields: id, topic, topic_ar, question, options[4], answer A-D,
explanation_en, explanation_ar) and redeploy.
