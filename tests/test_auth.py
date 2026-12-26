import os, sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1] / "apps/api"))
from app.database import make_engine
from app.main import create_app
from app.models import Base
from app.seed import seed

BODY = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
NEW = {"email": "A@Example.com", "password": "long-password", "address_line": "12 MG Road",
       "diet": "veg", "city": "Pune"}

@pytest.fixture(scope="module")
def client(tmp_path_factory):
    engine = make_engine(os.getenv("TEST_APP_DATABASE_URL") or f"sqlite:///{tmp_path_factory.mktemp('db')}/a.db")
    Base.metadata.create_all(engine)
    seed(engine)
    return TestClient(create_app(engine))

def head(token):
    return {"Authorization": f"Bearer {token}"}

def test_eval_token_contract_and_fresh_users(client):
    a, b = (client.post("/api/eval/token", json=BODY) for _ in range(2))
    assert a.status_code == 200 and set(a.json()) == {"token"} and a.json() != b.json()
    client.patch("/api/me/profile", json={"diet": "jain"}, headers=head(a.json()["token"]))
    assert client.get("/api/me", headers=head(b.json()["token"])).json()["diet"] == "veg"

@pytest.mark.parametrize("change", [{"diet": "vegan"}, {"city": "Patna"}, {"budget": -1},
                                    {"allergens": ["sesame"]}, {"user_id": "x"}])
def test_eval_token_rejects_bad_input(client, change):
    assert client.post("/api/eval/token", json={**BODY, **change}).status_code == 422

def test_signup_login_logout(client):
    assert client.post("/api/auth/signup", json=NEW).status_code == 201
    assert client.post("/api/auth/signup", json=NEW).status_code == 409
    creds = {"email": "a@example.com", "password": "long-password"}
    token = client.post("/api/auth/login", json=creds).json()["token"]
    assert client.get("/api/me", headers=head(token)).json()["city"] == "Pune"
    assert client.post("/api/auth/logout", headers=head(token)).status_code == 204
    assert client.get("/api/me", headers=head(token)).status_code == 401
    assert client.post("/api/auth/login", json={**creds, "password": "wrong-password"}).status_code == 401

def test_no_token_and_no_password_echo(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=head("junk")).status_code == 401
    r = client.post("/api/auth/login", json={"email": "bad", "password": "hunter2"})
    assert r.status_code == 422 and "hunter2" not in r.text
