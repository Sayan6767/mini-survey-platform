import csv
import io

from tests.conftest import submit


def _fill(client, survey):
    # single: Yes, Yes, No | multi: {0,1}, {0}, {1} | number: 10, 20, 30
    submit(client, survey, telegram_id=1, single=0, multi=(0, 1), text="a", number=10)
    submit(client, survey, telegram_id=2, single=0, multi=(0,), text="b", number=20)
    submit(client, survey, telegram_id=3, single=1, multi=(1,), text="c", number=30)


def test_results_counts_and_percents(client, auth, survey):
    _fill(client, survey)
    res = client.get(f"/surveys/{survey['id']}/results", headers=auth).json()
    assert res["total_responses"] == 3

    single = res["questions"][0]
    assert single["answers_count"] == 3
    yes, no = single["options"]
    assert (yes["count"], yes["percent"]) == (2, 66.67)
    assert (no["count"], no["percent"]) == (1, 33.33)

    multi = res["questions"][1]["options"]
    # проценты от числа ответивших (3), а не от суммы голосов: могут давать > 100% в сумме
    assert [(o["count"], o["percent"]) for o in multi] == [(2, 66.67), (2, 66.67), (0, 0.0)]


def test_results_number_stats(client, auth, survey):
    _fill(client, survey)
    res = client.get(f"/surveys/{survey['id']}/results", headers=auth).json()
    stats = res["questions"][3]["stats"]
    assert stats == {"count": 3, "avg": 20.0, "min": 10.0, "max": 30.0}


def test_results_without_responses(client, auth, survey):
    res = client.get(f"/surveys/{survey['id']}/results", headers=auth).json()
    assert res["total_responses"] == 0
    assert all(o["percent"] == 0.0 for o in res["questions"][0]["options"])
    assert res["questions"][3]["stats"]["avg"] is None


def test_results_require_auth(client, survey):
    assert client.get(f"/surveys/{survey['id']}/results").status_code == 401


def test_export_csv_one_row_per_response(client, auth, survey):
    _fill(client, survey)
    r = client.get(f"/surveys/{survey['id']}/export", headers=auth)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    header, body = rows[0], rows[1:]
    assert header[4:] == ["1. Do you like it?", "2. Which features?", "3. Your comment", "4. Your age"]
    assert len(body) == 3
    assert body[0][4:] == ["Yes", "Speed; Price", "a", "10"]
    assert body[2][4:] == ["No", "Price", "c", "30"]


def test_responses_pagination_and_filter(client, auth, survey):
    _fill(client, survey)
    page = client.get(f"/surveys/{survey['id']}/responses", params={"limit": 2}, headers=auth).json()
    assert page["total"] == 3 and len(page["items"]) == 2
    one = client.get(f"/surveys/{survey['id']}/responses", params={"telegram_id": 3}, headers=auth).json()
    assert one["total"] == 1 and one["items"][0]["telegram_id"] == 3
