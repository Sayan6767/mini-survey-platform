import os

# ДО импорта приложения: тесты работают на in-memory SQLite
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
os.environ["BOT_API_KEY"] = "test-bot-key"
os.environ["ALLOW_REGISTRATION"] = "true"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

BOT = {"X-Bot-Key": "test-bot-key"}


@pytest.fixture(autouse=True)
def schema():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    creds = {"username": "admin", "password": "secret123"}
    client.post("/auth/register", json=creds)
    token = client.post("/auth/login", json=creds).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


SURVEY_PAYLOAD = {
    "title": "Customer survey",
    "description": "Test",
    "status": "active",
    "questions": [
        {
            "text": "Do you like it?",
            "type": "single_choice",
            "options": [{"text": "Yes"}, {"text": "No"}],
        },
        {
            "text": "Which features?",
            "type": "multi_choice",
            "options": [{"text": "Speed"}, {"text": "Price"}, {"text": "Design"}],
        },
        {"text": "Your comment", "type": "text"},
        {"text": "Your age", "type": "number"},
    ],
}


@pytest.fixture
def survey(client, auth):
    r = client.post("/surveys", json=SURVEY_PAYLOAD, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def make_answers(survey, single=0, multi=(0,), text="ok", number=25):
    """Собирает тело ответа по индексам вариантов."""
    q1, q2, q3, q4 = survey["questions"]
    return [
        {"question_id": q1["id"], "option_ids": [q1["options"][single]["id"]]},
        {"question_id": q2["id"], "option_ids": [q2["options"][i]["id"] for i in multi]},
        {"question_id": q3["id"], "text": text},
        {"question_id": q4["id"], "number": number},
    ]


def submit(client, survey, telegram_id=1, **kwargs):
    return client.post(
        f"/public/surveys/{survey['id']}/responses",
        json={"telegram_id": telegram_id, "username": f"user{telegram_id}", "answers": make_answers(survey, **kwargs)},
        headers=BOT,
    )
