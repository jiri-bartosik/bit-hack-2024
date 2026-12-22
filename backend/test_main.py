import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)

SUMMER_SATURDAY = "2025-07-19"
WINTER_MONDAY = "2025-12-15"


@pytest.fixture(scope="module", autouse=True)
def app_running():
    """Run the app's lifespan (shared HTTP client) around the tests."""
    with client:
        yield


def mock_weather_api(monkeypatch, handler):
    monkeypatch.setattr(main, "_http", httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Fail forecast requests unless a test mocks the weather API itself."""
    main._forecast_cache.clear()

    def no_network(request):
        raise httpx.ConnectError("offline", request=request)

    mock_weather_api(monkeypatch, no_network)


def test_prediction_for_each_opening_hour():
    body = client.get(f"/predictions/0?date={WINTER_MONDAY}&temperature=5").json()
    assert body["open"] is True
    assert len(body["data"]) == len(body["opening_hours"]) > 0
    assert all(v >= 0 for v in body["data"])
    assert body["temperature_source"] == "request"


def test_repeated_requests_do_not_accumulate():
    url = f"/predictions/1?date={WINTER_MONDAY}&temperature=5"
    first = client.get(url).json()
    second = client.get(url).json()
    assert first == second


def test_outdoor_pool_closed_out_of_season():
    body = client.get(f"/predictions/3?date={WINTER_MONDAY}").json()
    assert body["open"] is False
    assert body["data"] == []


def test_hot_day_brings_more_visitors_to_outdoor_pool():
    cold = client.get(f"/predictions/3?date={SUMMER_SATURDAY}&temperature=18").json()
    hot = client.get(f"/predictions/3?date={SUMMER_SATURDAY}&temperature=32").json()
    assert sum(hot["data"]) > sum(cold["data"])


@pytest.mark.parametrize("pool_id", [-1, 5, 99])
def test_unknown_pool(pool_id):
    assert client.get(f"/predictions/{pool_id}").status_code == 404


def test_temperature_falls_back_to_monthly_average():
    body = client.get(f"/predictions/0?date={WINTER_MONDAY}").json()
    assert body["temperature_source"] == "monthly average"
    assert body["temperature"] == main.MONTHLY_MAX_TEMPERATURE[12]


def test_temperature_from_forecast(monkeypatch):
    def forecast(request):
        assert request.url.params["daily"] == "temperature_2m_max"
        return httpx.Response(200, json={"daily": {"temperature_2m_max": [12.5]}})

    mock_weather_api(monkeypatch, forecast)
    body = client.get("/predictions/0").json()
    assert body["temperature_source"] == "forecast"
    assert body["temperature"] == 12.5


def test_forecast_is_cached(monkeypatch):
    calls = []

    def forecast(request):
        calls.append(request)
        return httpx.Response(200, json={"daily": {"temperature_2m_max": [12.5]}})

    mock_weather_api(monkeypatch, forecast)
    client.get("/predictions/0")
    client.get("/predictions/1")
    assert len(calls) == 1


@pytest.mark.parametrize("response", [
    httpx.Response(500),
    httpx.Response(200, json={"daily": {"temperature_2m_max": [None]}}),
    httpx.Response(200, json={"error": True}),
])
def test_bad_forecast_falls_back_and_is_retried_later(monkeypatch, response):
    calls = []

    def forecast(request):
        calls.append(request)
        return response

    mock_weather_api(monkeypatch, forecast)
    assert client.get("/predictions/0").json()["temperature_source"] == "monthly average"
    client.get("/predictions/0")
    assert len(calls) == 1  # not asked again right away

    later = main.time.monotonic() + main.WEATHER_RETRY_SECONDS + 1
    monkeypatch.setattr(main.time, "monotonic", lambda: later)
    client.get("/predictions/0")
    assert len(calls) == 2


def test_no_forecast_request_for_distant_days(monkeypatch):
    def forecast(request):
        raise AssertionError("the forecast does not cover this day")

    mock_weather_api(monkeypatch, forecast)
    body = client.get("/predictions/0?date=2099-12-14").json()
    assert body["temperature_source"] == "monthly average"
    assert main._forecast_cache == {}


def test_defaults_to_today_in_brno():
    before = dt.datetime.now(main.TIMEZONE).date().isoformat()
    body = client.get("/predictions/0?temperature=10").json()
    after = dt.datetime.now(main.TIMEZONE).date().isoformat()
    assert body["date"] in (before, after)


def test_pools():
    pools = client.get("/pools").json()
    assert [p["id"] for p in pools] == [0, 1, 2, 3, 4]
    assert pools[3]["season"] == [6, 7, 8]


def test_cors_allows_the_frontend():
    response = client.get("/pools", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "*"


@pytest.mark.parametrize("query", ["temperature=60", "temperature=nan", "date=2025-02-30"])
def test_invalid_query(query):
    assert client.get(f"/predictions/0?{query}").status_code == 422
