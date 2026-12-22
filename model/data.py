"""Load the preprocessed table and split it for training and evaluation."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "preprocess" / "data_zpracovane.csv"

# Inputs the model sees. The backend builds exactly these from a date, an hour
# and a temperature forecast, so nothing here may depend on past attendance.
# "temperature" is the daily maximum in °C.
FEATURES = ["pool", "hour", "weekday", "month", "temperature"]
TARGET = "total"

# Hold out the last year that has weather data for an honest, time-based test.
TEST_YEAR = 2022


def load_data() -> pd.DataFrame:
    if not DATA_CSV.exists():
        raise SystemExit(f"{DATA_CSV} not found, run preprocess/preprocess.py first")
    df = pd.read_csv(DATA_CSV, sep=";")
    return df.dropna(subset=["temperature"])  # weather data ends in 2022


def split(df: pd.DataFrame, test_year: int = TEST_YEAR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on every year before test_year, test on test_year."""
    return df[df["year"] < test_year], df[df["year"] == test_year]


def to_inputs(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """Named model inputs, one (n, 1) array per feature."""
    inputs = {}
    for name in FEATURES:
        dtype = "float32" if name == "temperature" else "int32"
        inputs[name] = df[name].to_numpy(dtype=dtype).reshape(-1, 1)
    return inputs
