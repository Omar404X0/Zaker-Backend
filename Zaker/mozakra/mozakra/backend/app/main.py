"""Quiz API: FastAPI + SQLAlchemy + PostgreSQL (Neon).   Run: uvicorn app.main:app --reload"""
import math
import random
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .database import Base, engine, get_db
from .models import Exam, Question, utcnow
from .schemas import (
    CheckBody, CheckOut, ExamCreate, ExamOut, ExamResult, PublicQuestion,
    ReviewItem, SubmitBody, TopicOut,
)
from .seed import sync_questions


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if config.AUTO_SEED:
        from .database import SessionLocal
        with SessionLocal() as db:
            sync_questions(db)
    yield


app = FastAPI(title="Mozakra Quiz API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_origin_regex=config.ALLOWED_ORIGIN_REGEX,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ---------- helpers ----------
def aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; Postgres returns aware ones. Normalise to UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return aware(dt).isoformat()


def to_public(q: Question) -> PublicQuestion:
    return PublicQuestion(id=q.id, topic=q.topic, topic_ar=q.topic_ar, question=q.question, options=q.options)


def exam_questions(db: Session, exam: Exam) -> list[Question]:
    rows = {q.id: q for q in db.scalars(select(Question).where(Question.id.in_(exam.question_ids)))}
    return [rows[i] for i in exam.question_ids]          # keep the exam's own order


def exam_out(db: Session, exam: Exam) -> ExamOut:
    started = aware(exam.started_at)
    return ExamOut(
        exam_id=exam.id,
        duration_seconds=exam.duration_seconds,
        started_at=iso(started),
        expires_at=iso(started + timedelta(seconds=exam.duration_seconds)),
        server_time=iso(utcnow()),
        submitted=exam.submitted_at is not None,
        questions=[to_public(q) for q in exam_questions(db, exam)],
    )


def build_result(db: Session, exam: Exam) -> ExamResult:
    answers = exam.answers or {}
    items, score = [], 0
    for q in exam_questions(db, exam):
        choice = answers.get(str(q.id))
        ok = choice == q.answer
        score += ok
        items.append(ReviewItem(
            question_id=q.id, topic=q.topic, topic_ar=q.topic_ar, question=q.question, options=q.options,
            your_choice=choice, correct_answer=q.answer, correct=ok,
            explanation_ar=q.explanation_ar, explanation_en=q.explanation_en,
        ))
    started = aware(exam.started_at)
    used = int((aware(exam.submitted_at) - started).total_seconds())
    late = used > exam.duration_seconds + config.SUBMIT_GRACE_SECONDS
    return ExamResult(
        exam_id=exam.id, score=score, total=exam.total, percent=round(100 * score / exam.total, 1),
        seconds_used=used, late=late, results=items,
    )


def get_exam_or_404(db: Session, exam_id: str) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(404, "Exam not found")
    return exam


# ---------- general ----------
@app.get("/health")
def health():
    return {"status": "ok"}   # never touches the database, so uptime pings don't wake Neon


@app.get("/topics", response_model=list[TopicOut])
def topics(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Question.topic, Question.topic_ar, func.count().label("count"))
        .group_by(Question.topic, Question.topic_ar)
        .order_by(func.min(Question.id))
    ).all()
    return [TopicOut(topic=r.topic, topic_ar=r.topic_ar, count=r.count) for r in rows]


# ---------- practice mode: answer + explanation right after each question ----------
@app.get("/questions", response_model=list[PublicQuestion])
def questions(
    limit: int = Query(20, ge=1, le=100),
    topic: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(Question)
    if topic:
        stmt = stmt.where(Question.topic == topic)
    rows = db.scalars(stmt.order_by(func.random()).limit(limit)).all()
    return [to_public(q) for q in rows]


@app.post("/check", response_model=CheckOut)
def check(body: CheckBody, db: Session = Depends(get_db)):
    q = db.get(Question, body.question_id)
    if q is None:
        raise HTTPException(404, "Question not found")
    return CheckOut(
        correct=q.answer == body.choice, correct_answer=q.answer,
        explanation_ar=q.explanation_ar, explanation_en=q.explanation_en,
    )


# ---------- exam simulation: nothing is revealed until the exam is submitted ----------
@app.post("/exams", response_model=ExamOut, status_code=201)
def create_exam(body: ExamCreate = ExamCreate(), db: Session = Depends(get_db)):
    all_ids = list(db.scalars(select(Question.id)))
    count = min(body.count, len(all_ids))
    if count == 0:
        raise HTTPException(503, "Question bank is empty")
    ids = random.sample(all_ids, count)                 # random across every topic
    exam = Exam(
        question_ids=ids, total=count,
        duration_seconds=math.ceil(count * config.EXAM_SECONDS_PER_Q),
    )
    db.add(exam)
    db.commit()
    return exam_out(db, exam)


@app.get("/exams/{exam_id}", response_model=ExamOut)
def get_exam(exam_id: str, db: Session = Depends(get_db)):
    """Used to resume an exam after a refresh. Never contains answers."""
    return exam_out(db, get_exam_or_404(db, exam_id))


@app.post("/exams/{exam_id}/submit", response_model=ExamResult)
def submit_exam(exam_id: str, body: SubmitBody, db: Session = Depends(get_db)):
    exam = get_exam_or_404(db, exam_id)
    if exam.submitted_at is None:                       # already submitted -> just return the stored result
        allowed = set(exam.question_ids)
        chosen = {a.question_id: a.choice for a in body.answers}
        unknown = [i for i in chosen if i not in allowed]
        if unknown:
            raise HTTPException(400, f"Questions not in this exam: {unknown}")
        exam.answers = {str(i): chosen.get(i) for i in exam.question_ids}
        exam.submitted_at = utcnow()
        exam.score = None
        db.flush()
        exam.score = build_result(db, exam).score
        db.commit()
    return build_result(db, exam)


@app.get("/exams/{exam_id}/result", response_model=ExamResult)
def exam_result(exam_id: str, db: Session = Depends(get_db)):
    exam = get_exam_or_404(db, exam_id)
    if exam.submitted_at is None:
        raise HTTPException(403, "Exam not submitted yet")
    return build_result(db, exam)
