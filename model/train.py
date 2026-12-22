#!/usr/bin/env python3
"""Train the attendance model and save it for the backend.

First trains on the years before the test year with early stopping and saves
that model for evaluate.py. Then trains a new model on every year, including
the test year, for the same number of epochs and saves it for the backend.

Usage: python train.py [--output PATH] [--holdout-output PATH] [--epochs N]
                       [--test-year YEAR --holdout-only]   (check on another year)
"""
import argparse
from pathlib import Path

import keras
import numpy as np
import tensorflow as tf
from matplotlib.figure import Figure

from data import ROOT, TARGET, TEST_YEAR, load_data, split, to_inputs
from model import build_model

DEFAULT_OUTPUT = ROOT / "backend" / "model.keras"
HERE = Path(__file__).resolve().parent
HOLDOUT_OUTPUT = HERE / "holdout.keras"  # generated, used by evaluate.py


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--holdout-output", type=Path, default=HOLDOUT_OUTPUT)
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-year", type=int, default=TEST_YEAR)
    parser.add_argument("--holdout-only", action="store_true",
                        help="skip the model for the backend")
    args = parser.parse_args()

    keras.utils.set_random_seed(args.seed)
    tf.config.experimental.enable_op_determinism()  # same seed, same model
    data = load_data()
    train_df, _ = split(data, args.test_year)
    # Validate on whole days, so no validation hour has its neighbours in training.
    days = train_df[["year", "month", "day"]].drop_duplicates()
    val_days = days.sample(frac=0.1, random_state=args.seed)
    is_val = train_df.merge(val_days, how="left", indicator=True)["_merge"].eq("both").to_numpy()
    fit_df, val_df = train_df[~is_val], train_df[is_val]

    model = build_model(fit_df["temperature"].to_numpy())
    model.summary()
    history = model.fit(
        to_inputs(fit_df),
        fit_df[TARGET].to_numpy(dtype="float32"),
        epochs=args.epochs,
        batch_size=256,
        shuffle=True,
        validation_data=(to_inputs(val_df), val_df[TARGET].to_numpy(dtype="float32")),
        callbacks=[
            keras.callbacks.ReduceLROnPlateau(factor=0.5, patience=4, min_lr=1e-5),
            keras.callbacks.EarlyStopping(patience=10, min_delta=0.01, restore_best_weights=True),
        ],
        verbose=2,
    )
    save(model, args.holdout_output)
    plot(history.history)
    if args.holdout_only:
        return

    # The model for the backend also learns from the test year.
    best_epochs = int(np.argmin(history.history["val_loss"])) + 1
    print(f"Training on every year for {best_epochs} epochs")
    keras.utils.set_random_seed(args.seed)
    final = build_model(data["temperature"].to_numpy())
    final.fit(
        to_inputs(data),
        data[TARGET].to_numpy(dtype="float32"),
        epochs=best_epochs,
        batch_size=256,
        shuffle=True,
        callbacks=[
            keras.callbacks.ReduceLROnPlateau(monitor="loss", factor=0.5, patience=4, min_lr=1e-5),
        ],
        verbose=2,
    )
    save(final, args.output)


def plot(history: dict[str, list[float]]) -> None:
    fig = Figure(figsize=(10, 4))
    loss_ax, mae_ax = fig.subplots(1, 2)
    for ax, metric, label in ((loss_ax, "loss", "Poisson loss"), (mae_ax, "mae", "MAE (visitors)")):
        ax.plot(history[metric], label="train")
        ax.plot(history[f"val_{metric}"], label="validation")
        ax.set_xlabel("Epoch")
        ax.set_ylabel(label)
        ax.legend()
    fig.tight_layout()
    fig.savefig(HERE / "training_history.png")


def save(model: keras.Model, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    model.save(path)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
