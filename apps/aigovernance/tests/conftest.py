"""Shared TestClient fixture for AI Gov parity tests.

The aigov app authenticates every /api/* request via `aigov_auth_middleware`
against the shared auth store. The auth store seeds an admin on first startup
and writes the generated credentials to `data/auth_admin_credentials.txt`.
Tests log in with whatever credentials the store actually seeded.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _admin_credentials() -> tuple[str, str]:
    """Return (email, password) for the seeded admin account.

    Reads the credentials file written by `auth.store._seed_admin`. Failing
    that, falls back to operator-supplied env vars. The fixture deliberately
    does not hardcode a default password; an absent credentials file means the
    store will generate a random password during lifespan startup.
    """
    creds_file = DATA_DIR / "auth_admin_credentials.txt"
    email = os.environ.get("CMMC_ADMIN_EMAIL", "admin@example.com").strip()
    password = os.environ.get("CMMC_ADMIN_PASSWORD", "").strip()
    if creds_file.is_file():
        for line in creds_file.read_text().splitlines():
            if line.lower().startswith("email:"):
                email = line.split(":", 1)[1].strip()
            elif line.lower().startswith("password:"):
                password = line.split(":", 1)[1].strip()
    if not password:
        raise RuntimeError(
            "No admin password available. Set CMMC_ADMIN_PASSWORD or ensure "
            f"the app seeded the admin and wrote {creds_file}."
        )
    return email, password


@pytest.fixture
def client():
    # Use a deterministic admin email unless the operator overrides it. Do NOT
    # set a default password: that lets the auth store generate a strong random
    # password and write it to the credentials file during lifespan startup.
    os.environ.setdefault("CMMC_ADMIN_EMAIL", "admin@example.com")

    from server.main import app

    with TestClient(app) as test_client:
        email, password = _admin_credentials()
        resp = test_client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        resp.raise_for_status()
        token = resp.json()["token"]
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client
