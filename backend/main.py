"""API that serves hourly attendance predictions for Brno swimming pools.

Run with: fastapi dev main.py   (or: uvicorn main:app --reload)
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import keras
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logger = logging.getLogger(__name__)

MODEL_PATH = Path(os.environ.get("MODEL_PATH", Path(__file__).resolve().parent / "model.keras"))
TIMEZONE = ZoneInfo("Europe/Prague")
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
BRNO_LATITUDE, BRNO_LONGITUDE = 49.195, 16.608
WEATHER_CACHE_SECONDS = 3600
WEATHER_RETRY_SECONDS = 300  # after a failed forecast request
# Open-Meteo's forecast covers about 3 months back and 16 days ahead; other days
# use the monthly average without asking it.
FORECAST_PAST_DAYS, FORECAST_FUTURE_DAYS = 92, 15


@dataclass(frozen=True)
class Pool:
    id: int
    name: str
    # Hours with arrivals on at least a third of the days in the 2022-2024 data.
    opening_hours: tuple[int, ...]
    # Months the pool is open, None if open all year.
    season: frozenset[int] | None = None

    def is_open_on(self, day: dt.date) -> bool:
        return self.season is None or day.month in self.season


SUMMER = frozenset({6, 7, 8})

# IDs must match preprocess/preprocess.py and sapka/src/helpers/pools.ts;
# opening hours and seasons must match OPENING_HOURS there.
POOLS = {
    pool.id: pool
    for pool in (
        Pool(0, "Aquapark Kohoutovice", tuple(range(5, 21))),
        Pool(1, "Bazény Lužánky", tuple(range(5, 22))),
        Pool(2, "Bazén Ponávka", tuple(range(5, 22))),
        Pool(3, "Koupaliště Riviéra", tuple(range(8, 19)), SUMMER),
        Pool(4, "Koupaliště Zábrdovice", tuple(range(8, 19)), SUMMER),
    )
}

# Average daily maximum temperature per month in Brno (2016-2022, the training
# data), used when the forecast is unavailable.
MONTHLY_MAX_TEMPERATURE = {
    1: 2.2, 2: 6.2, 3: 10.7, 4: 15.8, 5: 20.2, 6: 26.1,
    7: 27.2, 8: 27.0, 9: 21.3, 10: 15.2, 11: 8.1, 12: 3.8,
}


class Prediction(BaseModel):
    id: int
    name: str
    date: dt.date
    open: bool
    opening_hours: list[int]
    data: list[int]  # predicted visitors arriving in each opening hour
    temperature: float | None  # daily maximum used for the prediction, °C
    temperature_source: str | None  # "request", "forecast" or "monthly average"


class PoolInfo(BaseModel):
    id: int
    name: str
    opening_hours: list[int]
    season: list[int] | None  # months the pool is open, None if all year


if not MODEL_PATH.exists():
    raise RuntimeError(f"Model {MODEL_PATH} not found, run model/train.py or set MODEL_PATH")
model = keras.models.load_model(MODEL_PATH)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """One HTTP client for all forecast requests, so connections are reused."""
    global _http
    async with httpx.AsyncClient(timeout=5) as client:
        _http = client
        yield


app = FastAPI(title="Pool attendance predictions", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()],
    allow_methods=["GET"],
    allow_headers=["*"],
)

_http: httpx.AsyncClient | None = None
# day -> (temperature or None, expiry on the time.monotonic() clock)
_forecast_cache: dict[dt.date, tuple[float | None, float]] = {}
# One lock per day, so concurrent requests for a day fetch its forecast once.
_forecast_locks: dict[dt.date, asyncio.Lock] = {}


async def forecast_max_temperature(day: dt.date) -> float | None:
    """Daily maximum temperature forecast for Brno, or None if unavailable."""
    today = dt.datetime.now(TIMEZONE).date()
    first_day = today - dt.timedelta(days=FORECAST_PAST_DAYS)
    if not first_day <= day <= today + dt.timedelta(days=FORECAST_FUTURE_DAYS):
        return None
    # Days that have left the forecast window are never asked for again.
    for old in [d for d in _forecast_locks if d < first_day]:
        _forecast_cache.pop(old, None)
        del _forecast_locks[old]

    async with _forecast_locks.setdefault(day, asyncio.Lock()):
        cached = _forecast_cache.get(day)
        if cached and time.monotonic() < cached[1]:
            return cached[0]
        value = await _fetch_forecast(day)
        ttl = WEATHER_CACHE_SECONDS if value is not None else WEATHER_RETRY_SECONDS
        _forecast_cache[day] = (value, time.monotonic() + ttl)
        return value


async def _fetch_forecast(day: dt.date) -> float | None:
    params = {
        "latitude": BRNO_LATITUDE,
        "longitude": BRNO_LONGITUDE,
        "daily": "temperature_2m_max",
        "timezone": "Europe/Prague",
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
    }
    if _http is None:
        raise RuntimeError("HTTP client not started, run the app through its lifespan")
    try:
        response = await _http.get(FORECAST_URL, params=params)
        response.raise_for_status()
        value = response.json()["daily"]["temperature_2m_max"][0]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
        logger.warning("Weather forecast for %s unavailable: %s", day, error)
        return None
    return None if value is None else float(value)


def predict_day(pool: Pool, day: dt.date, temperature: float) -> list[int]:
    hours = np.array(pool.opening_hours, dtype="int32").reshape(-1, 1)
    n = len(hours)
    inputs = {
        "pool": np.full((n, 1), pool.id, dtype="int32"),
        "hour": hours,
        "weekday": np.full((n, 1), day.weekday(), dtype="int32"),
        "month": np.full((n, 1), day.month, dtype="int32"),
        "temperature": np.full((n, 1), temperature, dtype="float32"),
    }
    # Calling the model directly is much faster than model.predict() for one day.
    visitors = keras.ops.convert_to_numpy(model(inputs, training=False)).reshape(-1)
    return [max(0, round(float(v))) for v in visitors]


@app.get("/pools", response_model=list[PoolInfo])
def list_pools() -> list[PoolInfo]:
    return [
        PoolInfo(id=p.id, name=p.name, opening_hours=list(p.opening_hours),
                 season=sorted(p.season) if p.season else None)
        for p in POOLS.values()
    ]


@app.get("/predictions/{pool_id}", response_model=Prediction)
async def predictions(
    pool_id: int,
    date: dt.date | None = Query(None, description="Day to predict, defaults to today in Brno"),
    temperature: float | None = Query(
        None, ge=-40, le=50, description="Daily maximum in °C, defaults to the forecast"
    ),
) -> Prediction:
    pool = POOLS.get(pool_id)
    if pool is None:
        raise HTTPException(status_code=404, detail=f"Unknown pool {pool_id}")
    day = date or dt.datetime.now(TIMEZONE).date()

    if not pool.is_open_on(day):
        return Prediction(
            id=pool.id, name=pool.name, date=day, open=False, opening_hours=[], data=[],
            temperature=None, temperature_source=None,
        )

    source = "request"
    if temperature is None:
        temperature = await forecast_max_temperature(day)
        source = "forecast"
    if temperature is None:
        temperature = MONTHLY_MAX_TEMPERATURE[day.month]
        source = "monthly average"

    data = await run_in_threadpool(predict_day, pool, day, temperature)
    return Prediction(
        id=pool.id, name=pool.name, date=day, open=True,
        opening_hours=list(pool.opening_hours), data=data,
        temperature=temperature, temperature_source=source,
    )
