CREDS = {"username": "alice", "password": "password1"}


def test_register_and_login(client):
    r = client.post("/auth/register", json=CREDS)
    assert r.status_code == 201
    assert r.json()["username"] == "alice"
    assert "password" not in r.text

    r = client.post("/auth/login", json=CREDS)
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    assert r.json()["access_token"]


def test_duplicate_registration_rejected(client):
    client.post("/auth/register", json=CREDS)
    assert client.post("/auth/register", json=CREDS).status_code == 409


def test_login_wrong_password(client):
    client.post("/auth/register", json=CREDS)
    r = client.post("/auth/login", json={**CREDS, "password": "wrong-pass"})
    assert r.status_code == 401


def test_survey_endpoints_require_token(client):
    assert client.get("/surveys").status_code == 401
    assert client.post("/surveys", json={"title": "x"}).status_code == 401
    assert client.get("/surveys", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_public_endpoints_require_bot_key(client, survey):
    assert client.get("/public/surveys").status_code == 401
    assert client.get("/public/surveys", headers={"X-Bot-Key": "nope"}).status_code == 401
