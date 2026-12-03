from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

PASSWORD = "plum-orbit-candle-42"


def sign_up(client: TestClient, *, company: str = "Lumen Home", email: str | None = None,
            password: str = PASSWORD) -> dict:
    slug = f"t-{uuid.uuid4().hex[:10]}"
    email = email or f"owner-{uuid.uuid4().hex[:6]}@example.com"
    r = client.post("/api/v1/auth/signup", json={"company_name": company, "slug": slug, "name": "Elena Ruiz",
                                                 "email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"slug": slug, "email": email, "password": password}
