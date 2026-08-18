import pytest
from fastapi.testclient import TestClient

from backend import app as app_module
from backend.data_loader import TownSeries
from backend.registry import ModelRegistry


def make_series(town, count, county="Nassau"):
    times = [12.0 + i / 12 for i in range(count)]
    # Deterministic wobble around the trend. Without it the series is exactly
    # linear in log-space, residual_se is 0, and the prediction interval
    # collapses to zero width — which would make the bracketing assertion in
    # test_estimate_returns_documented_shape fail on equality.
    values = [500000 * (1.003**i) * (1 + 0.01 * ((i % 5) - 2)) for i in range(count)]
    return TownSeries(
        town=town,
        county=county,
        times=times,
        values=values,
        first_date="2012-01-31",
        last_date="2026-06-30",
    )


@pytest.fixture
def client(monkeypatch):
    registry = ModelRegistry(
        {
            "Garden City": make_series("Garden City", 174),
            "Huntington": make_series("Huntington", 32, county="Suffolk"),
        }
    )
    monkeypatch.setattr(app_module, "_registry", registry)
    return TestClient(app_module.app)


def test_towns_endpoint_lists_towns_with_modelable_flag(client):
    body = client.get("/api/towns").json()
    by_name = {t["town"]: t for t in body["towns"]}
    assert by_name["Garden City"]["modelable"] is True
    assert by_name["Huntington"]["modelable"] is False
    assert by_name["Huntington"]["county"] == "Suffolk"


def test_estimate_returns_documented_shape(client):
    body = client.get("/api/estimate", params={"town": "Garden City", "year": 2028}).json()
    for key in (
        "town",
        "county",
        "year",
        "estimate",
        "interval",
        "annual_appreciation",
        "r_squared",
        "observations",
        "data_range",
        "extrapolated",
        "model",
    ):
        assert key in body
    assert body["interval"]["confidence"] == 0.95
    assert body["interval"]["low"] < body["estimate"] < body["interval"]["high"]
    assert body["extrapolated"] is True


def test_thin_town_returns_409_not_a_number(client):
    response = client.get("/api/estimate", params={"town": "Huntington", "year": 2028})
    assert response.status_code == 409
    assert response.json()["error"] == "insufficient history"
    assert "estimate" not in response.json()


def test_unknown_town_returns_404_with_suggestions(client):
    response = client.get("/api/estimate", params={"town": "Garden Citty", "year": 2028})
    assert response.status_code == 404
    assert "Garden City" in response.json()["suggestions"]


def test_year_below_range_returns_400(client):
    response = client.get("/api/estimate", params={"town": "Garden City", "year": 2005})
    assert response.status_code == 400


def test_year_above_range_returns_400(client):
    response = client.get("/api/estimate", params={"town": "Garden City", "year": 2050})
    assert response.status_code == 400


def test_missing_town_param_returns_422(client):
    assert client.get("/api/estimate", params={"year": 2028}).status_code == 422


def test_history_returns_observed_points(client):
    body = client.get("/api/town/Garden City/history").json()
    assert body["town"] == "Garden City"
    assert len(body["points"]) == 174
    assert set(body["points"][0]) == {"t", "value"}


def test_history_for_unknown_town_returns_404(client):
    assert client.get("/api/town/Nowhere/history").status_code == 404


def test_health_reports_town_count(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["towns"] == 2
