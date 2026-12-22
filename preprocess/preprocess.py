#!/usr/bin/env python3
"""Turn the raw Starez attendance export and the CHMI weather table into one
clean training table: one row per pool, day and hour.

Output: preprocess/data_zpracovane.csv (semicolon separated) with columns
pool, year, month, day, weekday, hour, temperature, total.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ATTENDANCE_CSV = ROOT / "data-raw" / "data.csv"
WEATHER_CSV = ROOT / "data-raw" / "weather_data.csv"
OUTPUT_CSV = Path(__file__).resolve().parent / "data_zpracovane.csv"

# Pool IDs shared by the model, the backend and the frontend (sapka/src/helpers/pools.ts).
# Keys are the prefixes of the place names in the raw export. Riviéra is split
# into several points of sale (RIV Koupaliště, RIV Automat, RIV Infostánek),
# which are summed into one pool.
POOL_IDS = {
    "AQP": 0,  # Aquapark Kohoutovice
    "MPS": 1,  # Bazény Lužánky
    "KPB": 2,  # Bazén Ponávka
    "RIV": 3,  # Koupaliště Riviéra
    "LK": 4,   # Koupaliště Zábrdovice
}

# Opening hours and seasons, the same as POOLS in backend/main.py. The export
# only has hours in which someone arrived, so the other opening hours of a day
# the pool was open are filled in with zero visitors.
OPENING_HOURS = {
    0: range(5, 21),
    1: range(5, 22),
    2: range(5, 22),
    3: range(8, 19),
    4: range(8, 19),
}
SUMMER = {6, 7, 8}
OUTDOOR_POOLS = {3, 4}  # open in SUMMER only; the backend treats other months as closed

# Hourly counts this far above a pool's 99.9th percentile are data-entry errors
# (e.g. 14 334 visitors in one hour at Zábrdovice).
OUTLIER_FACTOR = 3
# The year model/data.py holds out for testing; it does not set the outlier limit.
TEST_YEAR = 2022


def load_attendance() -> pd.DataFrame:
    df = pd.read_csv(ATTENDANCE_CSV, sep=";", encoding="utf-8-sig")
    df.columns = ["place", "year", "month", "day", "hour", "public", "subscribers", "total"]

    # The export contains a second block of rows that repeats every hour with only
    # the subscriber count (in the "public" column) and an empty total. Those
    # visitors are already counted in the first block, so the rows are dropped
    # instead of being read as hours with zero visitors.
    df = df.dropna(subset=["total"])
    if df.duplicated(["place", "year", "month", "day", "hour"]).any():
        raise ValueError("Unexpected duplicate hours in the attendance data")

    prefix = df["place"].str.split().str[0]
    unknown = sorted(set(prefix) - POOL_IDS.keys())
    if unknown:
        raise ValueError(f"Unknown places in the attendance data: {unknown}")
    df["pool"] = prefix.map(POOL_IDS)

    df = (
        df.groupby(["pool", "year", "month", "day", "hour"], as_index=False)["total"]
        .sum()
    )
    # Negative counts are refunds/corrections of the same hour at another point
    # of sale, so they are summed first and only a negative hour is set to zero.
    df["total"] = df["total"].clip(lower=0)

    off_season = df["pool"].isin(OUTDOOR_POOLS) & ~df["month"].isin(SUMMER)
    print(f"Dropping {off_season.sum()} rows outside the outdoor season")
    df = df[~off_season]

    limit = df[df["year"] < TEST_YEAR].groupby("pool")["total"].quantile(0.999) * OUTLIER_FACTOR
    outliers = df["total"] > df["pool"].map(limit)
    print(f"Dropping {outliers.sum()} outlier rows")
    df = df[~outliers]

    df = fill_empty_hours(df)
    df["total"] = df["total"].astype(int)
    df["weekday"] = pd.to_datetime(df[["year", "month", "day"]]).dt.day_of_week  # Monday = 0
    return df


def fill_empty_hours(df: pd.DataFrame) -> pd.DataFrame:
    """Add a zero row for every opening hour without arrivals on days the pool was open
    (had at least one arrival)."""
    days = df[df["total"] > 0][["pool", "year", "month", "day"]].drop_duplicates()
    hours = pd.DataFrame(
        [(pool, hour) for pool, pool_hours in OPENING_HOURS.items() for hour in pool_hours],
        columns=["pool", "hour"],
    )
    grid = days.merge(hours, on="pool")
    keys = ["pool", "year", "month", "day", "hour"]
    df = df.merge(grid, on=keys, how="outer")
    print(f"Adding {df['total'].isna().sum()} opening hours without arrivals as zero")
    return df.fillna({"total": 0})


def load_temperature() -> pd.DataFrame:
    """Daily maximum temperature (°C) at the Brno-Tuřany station, one row per day.

    weather_data.csv is the "teplota maximální" sheet of weather_data.xlsx (CHMI).
    """
    temp = pd.read_csv(WEATHER_CSV, sep=";")
    temp = temp.melt(id_vars=["year", "month"], var_name="day", value_name="temperature")
    temp["day"] = temp["day"].astype(int)
    return temp.dropna(subset=["temperature"])  # e.g. 30 February


def main() -> None:
    df = load_attendance()
    df = df.merge(load_temperature(), on=["year", "month", "day"], how="left")
    df = df[["pool", "year", "month", "day", "weekday", "hour", "temperature", "total"]]
    df = df.sort_values(["pool", "year", "month", "day", "hour"])

    missing = df["temperature"].isna().sum()
    print(f"{len(df)} rows, {missing} without temperature (weather data ends in 2022)")
    df.to_csv(OUTPUT_CSV, index=False, sep=";")
    print(f"Saved {OUTPUT_CSV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
