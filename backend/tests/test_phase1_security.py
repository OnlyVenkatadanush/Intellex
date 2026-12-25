import os
import subprocess
import sys
import tempfile

import pytest
from sqlalchemy import create_engine, inspect

from backend.app.config import Settings, settings
from backend.app.infrastructure.llm.manager import LLMManager


def test_production_rejects_placeholder_secret():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="production", SECRET_KEY="supersecretkey_CHANGE_IN_PRODUCTION", _env_file=None)


def test_production_accepts_strong_secret():
    strong = "a" * 48
    cfg = Settings(ENVIRONMENT="production", SECRET_KEY=strong, _env_file=None)
    assert cfg.SECRET_KEY == strong


def test_register_forces_researcher_role(test_client):
    res = test_client.post(
        "/api/auth/register",
        json={"email": "escalate@intellex.dev", "password": "Password123!", "role": "Admin"},
    )
    assert res.status_code == 201
    assert res.json()["role"] == "Researcher"


def test_simulated_google_oauth_removed(test_client):
    res = test_client.post("/api/auth/oauth/google", json={"token": "fake-google-token-123"})
    assert res.status_code == 404


def test_cookie_auth_login_me_logout(test_client, registered_user):
    login_res = test_client.post(
        "/api/auth/login",
        json={"email": "test@intellex.dev", "password": "TestPassword123!"},
    )
    assert login_res.status_code == 200
    assert settings.COOKIE_NAME in login_res.cookies

    me_res = test_client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "test@intellex.dev"

    logout_res = test_client.post("/api/auth/logout")
    assert logout_res.status_code == 200
    test_client.cookies.clear()
    me_after = test_client.get("/api/auth/me")
    assert me_after.status_code == 401


def test_llm_manager_does_not_return_mock_provider(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError, match="No LLM provider configured"):
        LLMManager.get_provider("unknown_provider")


def test_rate_limit_enforced_on_login(test_client):
    for _ in range(10):
        res = test_client.post(
            "/api/auth/login",
            json={"email": "nobody@intellex.dev", "password": "WrongPassword123!"},
        )
        assert res.status_code == 401
    limited = test_client.post(
        "/api/auth/login",
        json={"email": "nobody@intellex.dev", "password": "WrongPassword123!"},
    )
    assert limited.status_code == 429


def test_alembic_upgrade_head_creates_notebook_schema():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "mig_test.db")
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["ENVIRONMENT"] = "test"
        proc = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

        engine = create_engine(f"sqlite:///{db_path}")
        try:
            tables = set(inspect(engine).get_table_names())
        finally:
            engine.dispose()
        expected = {
            "users",
            "notebooks",
            "idea_specs",
            "notebook_pdfs",
            "candidate_works",
            "work_passages",
            "work_comparisons",
            "research_gaps",
            "refined_topics",
            "chat_messages",
            "execution_events",
        }
        assert expected.issubset(tables)
