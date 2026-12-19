import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def test_full_flow():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        topics = c.get("/topics").json()
        assert len(topics) == 4 and sum(t["count"] for t in topics) == 100

        qs = c.get("/questions?limit=10").json()
        assert len(qs) == 10 and "answer" not in qs[0] and "explanation_ar" not in qs[0]
        chk = c.post("/check", json={"question_id": 3, "choice": "C"}).json()
        assert chk["correct"] is True and chk["explanation_ar"]

        exam = c.post("/exams", json={"count": 30}).json()
        assert len(exam["questions"]) == 30 and exam["duration_seconds"] == 3000
        assert not exam["submitted"] and "answer" not in exam["questions"][0]
        assert c.get(f"/exams/{exam['exam_id']}/result").status_code == 403   # nothing revealed early

        answers = [{"question_id": q["id"], "choice": "A"} for q in exam["questions"][:10]]
        res = c.post(f"/exams/{exam['exam_id']}/submit", json={"answers": answers})
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 30 and 0 <= body["score"] <= 10 and len(body["results"]) == 30
        assert sum(r["correct"] for r in body["results"]) == body["score"]
        assert body["results"][-1]["your_choice"] is None
        again = c.post(f"/exams/{exam['exam_id']}/submit", json={"answers": []}).json()
        assert again["score"] == body["score"]                                # idempotent
        assert c.get(f"/exams/{exam['exam_id']}/result").json()["score"] == body["score"]

        bad = c.post("/exams", json={"count": 5})
        assert bad.status_code == 422
        e2 = c.post("/exams", json={"count": 10}).json()
        r = c.post(f"/exams/{e2['exam_id']}/submit", json={"answers": [{"question_id": 9999, "choice": "A"}]})
        assert r.status_code == 400
