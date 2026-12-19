from typing import Literal, Optional

from pydantic import BaseModel, Field

Choice = Literal["A", "B", "C", "D"]


class PublicQuestion(BaseModel):
    """A question as the browser may see it: no answer, no explanation."""
    id: int
    topic: str
    topic_ar: str
    question: str
    options: list[str]


class TopicOut(BaseModel):
    topic: str
    topic_ar: str
    count: int


class CheckBody(BaseModel):
    question_id: int
    choice: Choice


class CheckOut(BaseModel):
    correct: bool
    correct_answer: Choice
    explanation_ar: str
    explanation_en: str


class ExamCreate(BaseModel):
    count: int = Field(default=30, ge=10, le=100)


class ExamOut(BaseModel):
    exam_id: str
    duration_seconds: int
    started_at: str
    expires_at: str
    server_time: str
    submitted: bool
    questions: list[PublicQuestion]


class SubmitAnswer(BaseModel):
    question_id: int
    choice: Optional[Choice] = None   # None = left unanswered


class SubmitBody(BaseModel):
    answers: list[SubmitAnswer] = Field(max_length=100)


class ReviewItem(BaseModel):
    question_id: int
    topic: str
    topic_ar: str
    question: str
    options: list[str]
    your_choice: Optional[Choice]
    correct_answer: Choice
    correct: bool
    explanation_ar: str
    explanation_en: str


class ExamResult(BaseModel):
    exam_id: str
    score: int
    total: int
    percent: float
    seconds_used: int
    late: bool
    results: list[ReviewItem]
