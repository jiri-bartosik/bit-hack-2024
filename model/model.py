"""Neural network that predicts the number of visitors entering a pool in one hour."""
import keras
import numpy as np
from keras import layers

N_POOLS = 5


def build_model(train_temperatures: np.ndarray) -> keras.Model:
    """Small feed-forward network over embedded calendar features and temperature.

    Inputs are named (see data.FEATURES), so the backend cannot pass them in the
    wrong order. Temperature normalisation is part of the saved model.
    """
    pool = keras.Input(shape=(1,), dtype="int32", name="pool")
    hour = keras.Input(shape=(1,), dtype="int32", name="hour")
    weekday = keras.Input(shape=(1,), dtype="int32", name="weekday")
    month = keras.Input(shape=(1,), dtype="int32", name="month")
    temperature = keras.Input(shape=(1,), dtype="float32", name="temperature")

    normalize = layers.Normalization(name="temperature_norm")
    normalize.adapt(train_temperatures.reshape(-1, 1))

    x = layers.Concatenate()([
        layers.Flatten()(layers.Embedding(N_POOLS, 4)(pool)),
        layers.Flatten()(layers.Embedding(24, 6)(hour)),
        layers.Flatten()(layers.Embedding(7, 3)(weekday)),
        layers.Flatten()(layers.Embedding(13, 3)(month)),  # months are 1-12
        normalize(temperature),
    ])
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dense(64, activation="relu")(x)
    # Visitor counts are non-negative and skewed, so predict the rate of a
    # Poisson distribution.
    output = layers.Dense(1, activation="softplus", name="visitors")(x)

    model = keras.Model(
        inputs=[pool, hour, weekday, month, temperature], outputs=output, name="pool_attendance"
    )
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=3e-3),
        loss="poisson",
        metrics=["mae"],
    )
    return model
