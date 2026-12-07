import pytest
from fastapi.testclient import TestClient

from riskgrid.api import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "positions.sqlite3")) as test:
        yield test


def test_default_analysis_uses_sql_snapshot(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert {book["id"] for book in client.get("/api/v1/portfolios").json()} == {
        "global-macro",
        "defensive",
    }
    positions = client.get("/api/v1/portfolios/global-macro/positions").json()
    response = client.post("/api/v1/analysis", json={})
    assert response.status_code == 200
    analysis = response.json()
    assert analysis["parameters"]["scenarios"] == 10_000
    assert analysis["portfolio"]["snapshot"] == positions["snapshot"]
    assert len(analysis["positions"]) == len(positions["positions"]) == 11
    assert analysis["timings"]["analysis_ms"] >= analysis["timings"]["valuation_ms"] >= 0


@pytest.mark.parametrize(
    "payload",
    [
        {"scenarios": 100_001},
        {"workers": 5},
        {"confidence": 100},
        {"portfolio_id": "over/there"},
        {"unexpected": 1},
    ],
)
def test_invalid_requests_are_rejected(client, payload):
    assert client.post("/api/v1/analysis", json=payload).status_code == 422


def test_unknown_portfolio_returns_404(client):
    assert client.get("/api/v1/portfolios/unknown/positions").status_code == 404
    assert client.post("/api/v1/analysis", json={"portfolio_id": "unknown"}).status_code == 404
