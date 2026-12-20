from tests.conftest import BOT, make_answers, submit


def test_bot_sees_only_active_surveys(client, auth, survey):
    client.post("/surveys", json={"title": "Draft one"}, headers=auth)
    r = client.get("/public/surveys", headers=BOT)
    assert [s["title"] for s in r.json()] == ["Customer survey"]


def test_submit_response_success(client, survey):
    r = submit(client, survey, telegram_id=111)
    assert r.status_code == 201
    assert r.json()["survey_id"] == survey["id"]


def test_user_cannot_complete_survey_twice(client, survey):
    assert submit(client, survey, telegram_id=7).status_code == 201
    again = submit(client, survey, telegram_id=7)
    assert again.status_code == 409
    # другой пользователь проходит без проблем
    assert submit(client, survey, telegram_id=8).status_code == 201


def test_completed_flag_in_list(client, survey):
    submit(client, survey, telegram_id=5)
    mine = client.get("/public/surveys", params={"telegram_id": 5}, headers=BOT).json()
    other = client.get("/public/surveys", params={"telegram_id": 6}, headers=BOT).json()
    assert mine[0]["completed"] is True
    assert other[0]["completed"] is False


def test_multi_choice_requires_at_least_one_option(client, survey):
    r = submit(client, survey, multi=())
    assert r.status_code == 422


def test_number_question_requires_number(client, survey):
    q = survey["questions"]
    answers = make_answers(survey)
    answers[3] = {"question_id": q[3]["id"], "text": "abc"}  # число не передано
    r = client.post(
        f"/public/surveys/{survey['id']}/responses",
        json={"telegram_id": 1, "answers": answers},
        headers=BOT,
    )
    assert r.status_code == 422


def test_foreign_option_rejected(client, survey):
    answers = make_answers(survey)
    q1, q2 = survey["questions"][0], survey["questions"][1]
    answers[0]["option_ids"] = [q2["options"][0]["id"]]  # вариант от другого вопроса
    r = client.post(
        f"/public/surveys/{survey['id']}/responses",
        json={"telegram_id": 1, "answers": answers},
        headers=BOT,
    )
    assert r.status_code == 422


def test_missing_answer_rejected(client, survey):
    answers = make_answers(survey)[:-1]
    r = client.post(
        f"/public/surveys/{survey['id']}/responses",
        json={"telegram_id": 1, "answers": answers},
        headers=BOT,
    )
    assert r.status_code == 422


def test_cannot_answer_draft_survey(client, auth):
    s = client.post(
        "/surveys", json={"title": "D", "questions": [{"text": "Q", "type": "text"}]}, headers=auth
    ).json()
    r = client.post(
        f"/public/surveys/{s['id']}/responses",
        json={"telegram_id": 1, "answers": [{"question_id": s["questions"][0]["id"], "text": "x"}]},
        headers=BOT,
    )
    assert r.status_code == 404
