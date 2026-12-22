# Backend

FastAPI server that predicts hourly pool attendance with `model.keras`
(trained by `../model/train.py`).

```sh
poetry install
poetry run fastapi dev main.py   # http://127.0.0.1:8000/docs
poetry run pytest
```

Environment variables:

- `MODEL_PATH` – model file, defaults to `model.keras` next to `main.py`
- `CORS_ORIGINS` – comma-separated allowed origins, defaults to `*`

See the main [README](../README.md) for the endpoints.
