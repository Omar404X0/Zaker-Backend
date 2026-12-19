"""Load / refresh the question bank from data/questions.json.

Run by hand:  python -m app.seed      (the API also does it on startup)
Safe to run any number of times: rows are updated in place, never duplicated.
"""
import json
from pathlib import Path

from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine
from .models import Question

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "questions.json"


def sync_questions(db: Session) -> int:
    items = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for item in items:
        db.merge(Question(**item))
    db.commit()
    return len(items)


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        print(f"Upserted {sync_questions(session)} questions")
