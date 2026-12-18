"""Test helper: make a staff account and sign this test client in with it."""

from app import accounts

PASSWORD = "correct-horse-1"


def sign_in(client, pin="4821", username="dr.test", role="doctor", password=PASSWORD):
    """-> the account id. The browser is signed in afterwards."""
    uid = accounts.add(username, password, role, pin)
    r = client.post(
        "/login", data={"username": username, "password": password, "next": "/"}, follow_redirects=False
    )
    assert r.status_code == 303 and r.headers["location"] == "/", r.headers.get("location")
    return uid
