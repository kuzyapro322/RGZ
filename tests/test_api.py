from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.database import engine
from app.main import app

api = TestClient(app)
base = "/api/v1/purchase-requests"
data = dict(product_name="Монитор", quantity=2, unit_price="10.25", budget="20.50")


@pytest.fixture(autouse=True)
def clean():
    # Только выделенная тестовая база.
    assert engine.url.database == "purchase_test"
    with engine.begin() as db:
        db.execute(text("TRUNCATE purchase_history, purchase_requests"))


def headers(role):
    return {"X-Role": role, "X-Actor": "Tester"}


def create(**changes):
    response = api.post(base, headers=headers("initiator"), json=data | changes)
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["status"] == "DRAFT"
    return base + "/" + item["id"]


def act(url, name, role, code=200, **body):
    response = api.post(url + "/actions/" + name, headers=headers(role), json=body)
    assert response.status_code == code, response.text
    if code != 200:
        assert set(response.json()) == {"error", "detail"}
    return response.json()


def checking(**changes):
    url = create(**changes)
    assert act(url, "submit", "initiator")["status"] == "ON_REVIEW"
    assert act(url, "approve", "manager")["status"] == "CHECKING"
    return url


def finance(url):
    return act(url, "check_finance", "finance")


def purchase(url, result="PASS"):
    return act(url, "check_purchase", "procurement", purchase_result=result)


@pytest.mark.parametrize("reverse", [False, True])
def test_complete(reverse):
    url = checking()
    for check in [purchase, finance] if reverse else [finance, purchase]:
        assert check(url)["status"] == "CHECKING"
    assert act(url, "finalize_checks", "system")["status"] == "APPROVED"
    assert act(url, "complete", "procurement", comment="OK")["status"] == "COMPLETED"
    events = api.get(url + "/history").json()
    assert len(events) == 7 and events[0]["from_status"] is None
    assert events[3]["from_status"] == events[3]["to_status"] == "CHECKING"
    assert events[-1]["comment"] == "OK"
    act(url, "revise", "procurement", 409)


def test_concurrent():
    url = checking()
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(check, url) for check in (finance, purchase)]
        for job in jobs:
            job.result()
    assert act(url, "finalize_checks", "system")["status"] == "APPROVED"


@pytest.mark.parametrize("budget,result", [(20, "PASS"), (21, "FAIL"), (0, "FAIL")])
def test_failed_checks(budget, result):
    url = checking(budget=budget)
    finance(url)
    act(url, "finalize_checks", "system", 422)
    purchase(url, result)
    assert act(url, "finalize_checks", "system")["status"] == "REJECTED"


def test_repeated():
    url = checking()
    finance(url)
    act(url, "check_finance", "finance", 422)
    purchase(url)
    act(url, "check_purchase", "procurement", 422, purchase_result="FAIL")
    assert len(api.get(url + "/history").json()) == 5
    assert api.get(url).json()["purchase_result"] == "PASS"


@pytest.mark.parametrize("role", ["manager", "procurement"])
def test_revision(role):
    if role == "manager":
        url = create()
        act(url, "submit", "initiator")
    else:
        url = checking()
        purchase(url)
        finance(url)
        act(url, "finalize_checks", "system")
    draft = act(url, "revise", role)
    assert draft["status"] == "DRAFT"
    assert draft["finance_result"] == draft["purchase_result"] == "PENDING"
    assert act(url, "submit", "initiator", quantity=1)["total_amount"] == "10.25"


@pytest.mark.parametrize(
    "action,role,status",
    [("expire", "system", "EXPIRED"), ("reject", "manager", "REJECTED")],
)
def test_terminal(action, role, status):
    url = create()
    act(url, "submit", "initiator")
    assert act(url, action, role)["status"] == status
    assert api.get(url + "/actions", headers=headers(role)).json() == []
    act(url, "submit", "initiator", 409)


def test_errors():
    url = create()
    act(url, "complete", "procurement", 409)
    act(url, "submit", "manager", 403)
    assert len(api.get(url + "/history").json()) == 1
    assert api.get(base + "/" + str(uuid4())).status_code == 404


@pytest.mark.parametrize(
    "bad",
    [
        dict(quantity=0),
        dict(product_name=" "),
        dict(unit_price="0.001"),
        dict(budget=-1),
        dict(status="APPROVED"),
    ],
)
def test_validation(bad):
    response = api.post(base, json=data | bad, headers=headers("initiator"))
    assert response.status_code == 422
    assert set(response.json()) == {"error", "detail"}


def test_list():
    create()
    checking()
    create(product_name="Стол")
    page = api.get(
        base,
        params={"status": ["CHECKING", "DRAFT"], "limit": 1, "product_name": "Монитор"},
    ).json()
    assert page["total"] == 2 and page["items"][0]["status"] == "CHECKING"
    assert api.get(base + "?limit=101").status_code == 422


def test_health():
    assert api.get("/health").json() == {"status": "ok", "db": "ok"}


def test_health_http_code():
    assert api.get("/health").status_code == 200
