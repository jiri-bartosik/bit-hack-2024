# Pool attendance predictor for Brno

[![CI](https://github.com/jiri-bartosik/bit-hack-2024/actions/workflows/ci.yml/badge.svg)](https://github.com/jiri-bartosik/bit-hack-2024/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB)
![Vue 3](https://img.shields.io/badge/vue-3-42b883)

**Predicts how many visitors will arrive each hour at Brno's five public
swimming pools.** The prediction runs on a web app and, through a browser
extension, directly on the operator's website
[starez.cz](https://www.starez.cz/nase-sportoviste).

Built by team *Kachničky se zelím* at the Bit-Hack 2024 hackathon on VUT Brno, then reworked
into a tested end-to-end system: data cleaning, a neural network, a REST API, a
web app and a browser extension. Won second place in category.

<p align="center">
  <img src="assets/detail.png" alt="Pool page: current weather and today's predicted arrivals per hour; past hours solid, the rest of the day dashed" width="49%">
  <img src="assets/extension-modal.png" alt="The browser extension showing the prediction in a modal on starez.cz" width="49%">
</p>
<p align="center"><sub>Left: the web app's pool page. Right: the same prediction opened from starez.cz through the extension.</sub></p>

## Highlights

- **End to end:** about 143,000 raw rows from the operator's ticket-desk
  export → cleaning → model → FastAPI → Vue app and a Chrome extension
  (Manifest V3).
- **Data problems found and fixed:**
  - A third of the export was a duplicated block with empty totals that had
    been read as "0 visitors".
  - Pool IDs were mixed up between layers.
  - The export omits hours with no arrivals; 22,643 such hours are now filled
    in as zeros, which stops quiet hours from being over-predicted.
- **Honest evaluation:**
  - A time-based split (train on 2016–2021, test on 2022).
  - Two baselines, one of which also uses temperature, and a second test year
    (2019).
  - Results reported per pool, from deterministic, reproducible training.
- **Only inputs known in advance:** pool, hour, weekday, month and the day's
  maximum temperature, taken from a live forecast with caching and a monthly
  fallback.
- **Engineering quality:**
  - Input validation, one shared HTTP client, and a per-day lock so concurrent
    requests fetch the forecast once.
  - 20 API tests, lint and a frontend type check in CI.
  - No known vulnerabilities in the frontend dependencies.

## How it works

```mermaid
flowchart LR
    A[Starez ticket-desk export<br/>hourly, 2016–2024] --> P[preprocess.py<br/>cleaning, zero hours]
    W[ČHMÚ daily maximum<br/>temperature] --> P
    P --> T[train.py<br/>Keras, Poisson loss]
    T --> M[(model.keras<br/>200 KB)]
    M --> B[FastAPI backend]
    O[Open-Meteo forecast] --> B
    B --> F[Vue 3 web app]
    F -. embedded in .-> E[Chrome extension<br/>on starez.cz]
```

The backend answers `GET /predictions/{pool}` with the predicted arrivals for
each opening hour of a day. The temperature comes from the request, else from
the Open-Meteo forecast, else from the month's average. The outdoor pools
(Riviéra, Zábrdovice) are open June–August only.

## Results

Mean absolute error in visitors per hour. The model was trained on 2016–2021
and tested on every opening hour of 2022.

| Pool | Average visitors/hour | Model | Baseline* | Temperature baseline** |
| --- | --- | --- | --- | --- |
| Kohoutovice | 51 | 14.8 | 14.3 | 15.0 |
| Lužánky | 38 | 11.4 | 11.8 | 11.8 |
| Ponávka | 5 | 3.2 | 3.2 | 3.6 |
| Riviéra (outdoor) | 175 | **88.6** | 177.1 | 99.0 |
| Zábrdovice (outdoor) | 33 | **16.6** | 34.8 | 18.6 |
| **All pools** | | **14.6** | 21.0 | 15.7 |

\* average of the same pool, month, weekday and hour in the training years.<br>
\*\* average of the same pool, weekday, hour and 3 °C band of the daily maximum.

What the numbers say:

- **Temperature is what matters.** The model halves the error at the outdoor
  pools; at the indoor pools it is level with the simple baseline.
- **A lookup table gets close.** An average by temperature band comes near the
  network. On a second test year (trained on 2016–2018, tested on 2019) the
  model scores 19.4, against 24.2 and 19.6 for the two baselines.

The model for the backend is then retrained on 2016–2022.

## Tech stack

| Part | Technologies |
| --- | --- |
| Data and model | Python, pandas, Keras / TensorFlow (embeddings + dense network, 10,852 parameters) |
| Backend | FastAPI, httpx, Pydantic, pytest, Poetry |
| Frontend | Vue 3, TypeScript, Vite, Bootstrap 5, Chart.js |
| Extension | Chrome Manifest V3 content script |
| Quality | GitHub Actions CI, ruff, vue-tsc, pre-commit, EditorConfig |

## Quick start

Backend (Python 3.12 or 3.13, [Poetry](https://python-poetry.org/)):

```sh
cd backend
poetry install
poetry run fastapi dev main.py        # http://127.0.0.1:8000, docs at /docs
```

Frontend (Node 18+, Yarn 1), in a second terminal:

```sh
cd sapka
yarn install
yarn dev                              # http://localhost:5173
```

Extension:
1. Open `chrome://extensions`, turn on Developer mode and click "Load
   unpacked".
2. Choose the `extension/` folder.
3. With the frontend running, open
   [starez.cz/nase-sportoviste](https://www.starez.cz/nase-sportoviste). Each
   pool card gets a "NÁVŠTĚVNOST" button.

Checks: `cd backend && poetry run pytest`, `poetry -C backend run ruff check .`
from the repository root, and `cd sapka && yarn build`. CI runs all three.

<details>
<summary><b>Configuration and deployment</b></summary>

- **Frontend:** `VITE_API_URL` (see `sapka/.env.example`) points the frontend
  to the backend; the default is `http://127.0.0.1:8000`.
- **Backend:** `CORS_ORIGINS` (comma-separated) and `MODEL_PATH` configure the
  backend; see `backend/README.md`.
- **Static hosting:** a static host for `sapka/dist` must serve `index.html`
  for unknown paths, because pool pages are `/0` … `/4`.
- **Extension address:** the extension opens the app at `APP_URL` in
  `extension/main.js`. For a deployed app this must be an https address,
  because starez.cz is served over https.

</details>

## Retraining the model

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r model/requirements.txt
python preprocess/preprocess.py       # writes preprocess/data_zpracovane.csv
python model/train.py                 # model/holdout.keras + backend/model.keras, ~2 min on a laptop CPU
python model/evaluate.py              # holdout model vs. both baselines on 2022
python model/predict_example.py --pool 3 --date 2025-07-19 --temperature 32
```

To test on another year:

```sh
python model/train.py --test-year 2019 --holdout-only --holdout-output /tmp/m.keras
python model/evaluate.py --test-year 2019 --model /tmp/m.keras
```

<details>
<summary><b>Data cleaning in detail</b></summary>

- **Duplicated block:** the second half of `data.csv` repeats every hour with
  only the subscriber count and an empty total. Those visitors are already in
  the first half, so the rows are dropped.
- **Riviéra:** its three points of sale (`RIV Koupaliště`, `RIV Automat`,
  `RIV Infostánek`) are summed into one pool. Refunds (negative counts) are
  summed in too, and an hour that stays negative is set to zero.
- **Hours with no arrivals:** the export only lists hours in which someone
  arrived. On days a pool was open, its other opening hours are added with zero
  visitors.
- **Out of season:** outdoor pools' rows outside June–August are dropped, since
  the app shows the pools closed then.
- **Outliers:** impossible hourly counts are removed: more than 3× the pool's
  99.9th percentile in the training years, for example 14,334 visitors in one
  hour at Zábrdovice.
- **Missing weather:** the weather series ends in 2022, so the 2023–2024 rows
  are kept in the table but not used for training.

</details>

## API

| Endpoint | Returns |
| --- | --- |
| `GET /predictions/{pool_id}?date=YYYY-MM-DD&temperature=°C` | Predicted arrivals for each opening hour. `date` defaults to today in Brno, `temperature` to the forecast. Outdoor pools return `"open": false` outside their season. |
| `GET /pools` | Pool IDs, names, opening hours and seasons |

Interactive documentation is at `http://127.0.0.1:8000/docs` while the backend
runs.

## Project structure

| Folder | Contents |
| --- | --- |
| `data-raw/` | Attendance export (`data.csv`) and ČHMÚ weather for Brno-Tuřany (`weather_data.xlsx`, daily maximum in `weather_data.csv`) |
| `preprocess/` | `preprocess.py`: cleaning into one hourly table |
| `model/` | Network definition, training, evaluation and an example prediction |
| `backend/` | FastAPI app, tests and the trained `model.keras` |
| `sapka/` | Vue 3 web app |
| `extension/` | Chrome extension for starez.cz |

## Limitations and next steps

- **No training data after 2022.** The weather series ends in 2022, so 17% of
  the attendance rows (2023–2024) are unused. Adding that weather is the
  cheapest accuracy gain.
- **Indoor pools.** The network barely beats a temperature lookup table there.
  Gradient-boosted trees or school-holiday features are the next things to try.
- **Fixed opening hours and seasons.** Each pool has one set of hours for every
  day, and closures (holidays, reconstructions) are not modelled.
- **Not deployed.** The app runs locally; a deployment needs an https host and
  the extension's `APP_URL` set to it.

## Licence and data sources

The code is licensed under the [MIT License](LICENSE). The licence does not
cover the data, logos and photos, which belong to their owners:

| What | Owner | Terms |
| --- | --- | --- |
| `data-raw/data.csv`, hourly arrivals per ticket point 2016–2024 | STAREZ – SPORT, a.s. | No public licence; Brno only publishes charts of this data ([data.Brno article](https://data.brno.cz/pages/33d41b7d59bd43928f837fbbc625d41d)). Ask STAREZ – SPORT before reusing it |
| `data-raw/weather_data.xlsx`, `weather_data.csv`, Brno-Tuřany daily maximum temperature | [ČHMÚ](https://www.chmi.cz/) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), source: ČHMÚ |
| Weather forecast and current weather in the app | [Open-Meteo.com](https://open-meteo.com/) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the free API is for non-commercial use only |
| STAREZ logo (`sapka/src/assets/starez.svg`), pool photos (linked from starez.cz) and the starez.cz page in `assets/extension-modal.png` | STAREZ – SPORT, a.s. | Not licensed here |
