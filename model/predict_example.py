#!/usr/bin/env python3
"""Print an hourly prediction for one pool, day and temperature.

Usage: python predict_example.py [--pool 0] [--date 2024-07-15] [--temperature 26]
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

import keras
import numpy as np

from data import FEATURES, ROOT

sys.path.append(str(ROOT / "preprocess"))
from preprocess import OPENING_HOURS  # noqa: E402  (same hours as the backend)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "backend" / "model.keras")
    parser.add_argument("--pool", type=int, default=0, help="pool ID, 0-4")
    parser.add_argument("--date", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--temperature", type=float, default=20.0, help="daily maximum, °C")
    args = parser.parse_args()

    model = keras.models.load_model(args.model)
    hours = np.array(OPENING_HOURS[args.pool])
    n = len(hours)
    inputs = {
        "pool": np.full((n, 1), args.pool, dtype="int32"),
        "hour": hours.reshape(-1, 1).astype("int32"),
        "weekday": np.full((n, 1), args.date.weekday(), dtype="int32"),
        "month": np.full((n, 1), args.date.month, dtype="int32"),
        "temperature": np.full((n, 1), args.temperature, dtype="float32"),
    }
    assert set(inputs) == set(FEATURES)
    prediction = model.predict(inputs, verbose=0).reshape(-1)

    print(f"Pool {args.pool}, {args.date:%A %Y-%m-%d}, {args.temperature} °C")
    for hour, visitors in zip(hours, prediction):
        print(f"{hour:02d}:00  {visitors:6.1f}")


if __name__ == "__main__":
    main()
