#!/usr/bin/env python3
"""Evaluate a trained model on the held-out year and compare it with two simple
baselines from the training years: the average of the same pool, month, weekday
and hour, and the average of the same pool, weekday, hour and temperature band.
The default model is the one train.py trained without the test year.

Usage: python evaluate.py [--model PATH] [--test-year YEAR]
"""
import argparse
from pathlib import Path

import keras
import numpy as np
import pandas as pd

from data import TARGET, TEST_YEAR, load_data, split, to_inputs

HOLDOUT_MODEL = Path(__file__).resolve().parent / "holdout.keras"  # written by train.py
POOL_NAMES = ["Kohoutovice", "Lužánky", "Ponávka", "Riviéra", "Zábrdovice"]


def with_band(df: pd.DataFrame) -> pd.DataFrame:
    """Add the daily maximum temperature in 3 °C bands."""
    return df.assign(band=(df["temperature"] // 3).astype(int))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=HOLDOUT_MODEL)
    parser.add_argument("--test-year", type=int, default=TEST_YEAR)
    args = parser.parse_args()

    train_df, test_df = split(load_data(), args.test_year)
    model = keras.models.load_model(args.model)
    prediction = model.predict(to_inputs(test_df), batch_size=4096, verbose=0).reshape(-1)

    keys = ["pool", "month", "weekday", "hour"]
    means = train_df.groupby(keys)[TARGET].mean().rename("baseline").reset_index()
    baseline = test_df[keys].merge(means, on=keys, how="left")["baseline"]
    baseline = baseline.fillna(train_df[TARGET].mean()).to_numpy()

    # Same, but with the temperature instead of the month.
    keys = ["pool", "weekday", "hour", "band"]
    means = with_band(train_df).groupby(keys)[TARGET].mean().rename("baseline").reset_index()
    temperature_baseline = with_band(test_df)[keys].merge(means, on=keys, how="left")["baseline"]
    temperature_baseline = np.where(
        temperature_baseline.isna(), baseline, temperature_baseline.to_numpy()
    )

    result = pd.DataFrame({
        "pool": test_df["pool"].to_numpy(),
        "actual": test_df[TARGET].to_numpy(),
        "model": prediction,
        "baseline": baseline,
        "temperature_baseline": temperature_baseline,
    })
    for name in ("model", "baseline", "temperature_baseline"):
        result[f"{name}_error"] = (result[name] - result["actual"]).abs()

    by_pool = result.groupby("pool").agg(
        rows=("actual", "size"),
        mean_visitors=("actual", "mean"),
        model_mae=("model_error", "mean"),
        baseline_mae=("baseline_error", "mean"),
        temp_baseline_mae=("temperature_baseline_error", "mean"),
    )
    by_pool.index = [POOL_NAMES[i] for i in by_pool.index]
    print(f"Mean absolute error per hour on {args.test_year} (visitors):")
    print(by_pool.round(1).to_string())
    print(
        f"\nAll pools: model MAE {result['model_error'].mean():.2f}, "
        f"baseline MAE {result['baseline_error'].mean():.2f}, "
        f"temperature baseline MAE {result['temperature_baseline_error'].mean():.2f}"
    )
    print(f"Correlation with actual: {np.corrcoef(result['model'], result['actual'])[0, 1]:.3f}")


if __name__ == "__main__":
    main()
