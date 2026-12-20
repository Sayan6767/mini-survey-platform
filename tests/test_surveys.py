from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Option, Question


def test_create_survey_with_nested_questions(client, survey):
    assert survey["status"] == "active"
    assert [q["position"] for q in survey["questions"]] == [1, 2, 3, 4]
    assert [o["text"] for o in survey["questions"][0]["options"]] == ["Yes", "No"]


def test_questions_keep_given_order(client, auth):
    s = client.post("/surveys", json={"title": "S"}, headers=auth).json()
    client.post(f"/surveys/{s['id']}/questions", json={"text": "A", "type": "text"}, headers=auth)
    client.post(f"/surveys/{s['id']}/questions", json={"text": "B", "type": "text"}, headers=auth)
    # вставка в начало сдвигает остальные
    client.post(f"/surveys/{s['id']}/questions", json={"text": "C", "type": "text", "position": 1}, headers=auth)
    got = client.get(f"/surveys/{s['id']}", headers=auth).json()
    assert [(q["text"], q["position"]) for q in got["questions"]] == [("C", 1), ("A", 2), ("B", 3)]


def test_move_question_and_delete_renumbers(client, auth):
    s = client.post(
        "/surveys",
        json={"title": "S", "questions": [{"text": t, "type": "text"} for t in "ABC"]},
        headers=auth,
    ).json()
    c_id = s["questions"][2]["id"]
    client.patch(f"/questions/{c_id}", json={"position": 1}, headers=auth)
    got = client.get(f"/surveys/{s['id']}", headers=auth).json()
    assert [q["text"] for q in got["questions"]] == ["C", "A", "B"]

    client.delete(f"/questions/{c_id}", headers=auth)
    got = client.get(f"/surveys/{s['id']}", headers=auth).json()
    assert [(q["text"], q["position"]) for q in got["questions"]] == [("A", 1), ("B", 2)]


def test_options_crud(client, auth):
    s = client.post(
        "/surveys",
        json={"title": "S", "questions": [{"text": "Q", "type": "single_choice"}]},
        headers=auth,
    ).json()
    qid = s["questions"][0]["id"]
    o1 = client.post(f"/questions/{qid}/options", json={"text": "One"}, headers=auth).json()
    client.post(f"/questions/{qid}/options", json={"text": "Two"}, headers=auth)
    assert client.patch(f"/options/{o1['id']}", json={"text": "Uno"}, headers=auth).json()["text"] == "Uno"
    assert client.delete(f"/options/{o1['id']}", headers=auth).status_code == 204
    got = client.get(f"/surveys/{s['id']}", headers=auth).json()
    assert [(o["text"], o["position"]) for o in got["questions"][0]["options"]] == [("Two", 1)]


def test_text_question_cannot_have_options(client, auth):
    r = client.post(
        "/surveys",
        json={"title": "S", "questions": [{"text": "Q", "type": "text", "options": [{"text": "x"}]}]},
        headers=auth,
    )
    assert r.status_code == 422


def test_cannot_activate_invalid_survey(client, auth):
    empty = client.post("/surveys", json={"title": "Empty"}, headers=auth).json()
    r = client.patch(f"/surveys/{empty['id']}", json={"status": "active"}, headers=auth)
    assert r.status_code == 422

    one_option = client.post(
        "/surveys",
        json={"title": "S", "questions": [{"text": "Q", "type": "single_choice", "options": [{"text": "only"}]}]},
        headers=auth,
    ).json()
    r = client.patch(f"/surveys/{one_option['id']}", json={"status": "active"}, headers=auth)
    assert r.status_code == 422


def test_update_survey_title_and_status(client, auth):
    s = client.post("/surveys", json={"title": "Old"}, headers=auth).json()
    r = client.patch(f"/surveys/{s['id']}", json={"title": "New"}, headers=auth)
    assert r.status_code == 200 and r.json()["title"] == "New"


def test_active_survey_structure_is_locked(client, auth, survey):
    r = client.post(
        f"/surveys/{survey['id']}/questions", json={"text": "More", "type": "text"}, headers=auth
    )
    assert r.status_code == 409


def test_cannot_return_to_draft_with_responses(client, auth, survey):
    from tests.conftest import submit

    assert submit(client, survey).status_code == 201
    r = client.patch(f"/surveys/{survey['id']}", json={"status": "draft"}, headers=auth)
    assert r.status_code == 409


def test_delete_survey_cascades(client, auth, survey):
    assert client.delete(f"/surveys/{survey['id']}", headers=auth).status_code == 204
    assert client.get(f"/surveys/{survey['id']}", headers=auth).status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Question.id))) == 0
        assert db.scalar(select(func.count(Option.id))) == 0
