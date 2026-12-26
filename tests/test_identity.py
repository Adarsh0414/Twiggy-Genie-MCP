from test_auth import BODY, client, head

def signup(client, email):
    return head(client.post("/api/auth/signup", json={"email": email, "password": "long-password"}).json()["token"])

def patch(client, h, **body):
    return client.patch("/api/me/profile", json=body, headers=h)

def test_names_are_cleaned_and_validated(client):
    h = signup(client, "names@example.com")
    r = patch(client, h, display_name="  आदर्श कुमार ", nickname="  ", greeting_name_preference="nickname")
    assert r.status_code == 200
    me = client.get("/api/me", headers=h).json()
    assert (me["display_name"], me["nickname"]) == ("आदर्श कुमार", None)
    for bad in ({"display_name": "   "}, {"display_name": "a" * 41}, {"display_name": "a\x00b"},
                {"nickname": "<b>x</b>"}, {"nickname": "n" * 25}, {"greeting_name_preference": "email"}):
        assert patch(client, h, **bad).status_code == 422, bad

def test_names_are_private_and_optional(client):
    a, b = signup(client, "a1@example.com"), signup(client, "b1@example.com")
    patch(client, a, display_name="Asha")
    assert client.get("/api/me", headers=b).json()["display_name"] == ""
    token = client.post("/api/eval/token", json=BODY)
    assert token.status_code == 200
    assert client.get("/api/me", headers=head(token.json()["token"])).json()["nickname"] is None
