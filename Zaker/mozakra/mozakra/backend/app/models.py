import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    topic: Mapped[str] = mapped_column(String(120), index=True)
    topic_ar: Mapped[str] = mapped_column(String(160))
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON)          # ["...", "...", "...", "..."] -> A, B, C, D
    answer: Mapped[str] = mapped_column(String(1))       # "A" | "B" | "C" | "D"
    explanation_en: Mapped[str] = mapped_column(Text)
    explanation_ar: Mapped[str] = mapped_column(Text)


class Exam(Base):
    """One 'exam simulation' attempt. Answers stay on the server until it is submitted."""

    __tablename__ = "exams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    question_ids: Mapped[list] = mapped_column(JSON)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    duration_seconds: Mapped[int] = mapped_column(Integer)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    answers: Mapped[dict | None] = mapped_column(JSON, nullable=True)   # {"question_id": "A" | null}
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total: Mapped[int] = mapped_column(Integer)
