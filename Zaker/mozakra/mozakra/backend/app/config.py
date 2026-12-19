"""Settings read from environment variables (see .env.example)."""
import os

from dotenv import load_dotenv

load_dotenv()


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "sqlite:///./dev.db")
    # Neon / Render hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver name.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = _database_url()
ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if o.strip()
]
# Optional regex, handy for Vercel preview URLs, e.g. https://.*\.vercel\.app
ALLOWED_ORIGIN_REGEX = os.getenv("ALLOWED_ORIGIN_REGEX") or None
AUTO_SEED = os.getenv("AUTO_SEED", "true").lower() == "true"

EXAM_QUESTIONS = 30          # "like the real exam": 30 questions ...
EXAM_SECONDS_PER_Q = 100     # ... in 50 minutes (30 * 100s)
SUBMIT_GRACE_SECONDS = 20    # network slack before a submission is flagged as late
