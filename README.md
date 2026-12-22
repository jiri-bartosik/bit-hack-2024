# bit-hack-2024 – Kachničky se zelím

Predicts how many visitors will arrive at Brno's Starez swimming pools in each
hour of the day, and shows it in a web app and directly on
[starez.cz](https://www.starez.cz/nase-sportoviste) through a browser extension.

Pools: Aquapark Kohoutovice, Bazény Lužánky, Bazén Ponávka, Koupaliště Riviéra
and Koupaliště Zábrdovice (the last two only in June–August).

## Repository layout

| Folder | What it is |
| --- | --- |
| `data-raw/` | Hourly attendance export from Starez (`data.csv`, 2016–2024) and CHMI weather for Brno-Tuřany (`weather_data.xlsx`; `weather_data.csv` is its daily maximum temperature sheet for 2016–2022) |
| `preprocess/` | `preprocess.py` cleans the data into `data_zpracovane.csv` (generated, not committed) |
| `model/` | Keras model: training, evaluation and an example prediction |
| `backend/` | FastAPI server that serves predictions from `backend/model.keras` |
| `sapka/` | Vue 3 + Vite web app |
| `extension/` | Browser extension that adds a "NÁVŠTĚVNOST" button to the pool cards on starez.cz |

## Running the app

Backend (Python 3.12 or 3.13, [Poetry](https://python-poetry.org/)):

```sh
cd backend
poetry install
poetry run fastapi dev main.py        # http://127.0.0.1:8000, docs at /docs
```

Frontend (Node 18+, Yarn 1):

```sh
cd sapka
yarn install
yarn dev                              # http://localhost:5173
```

The frontend calls the backend at `http://127.0.0.1:8000`; set `VITE_API_URL`
(see `sapka/.env.example`) to point it elsewhere. A static host for the built
app (`yarn build` → `sapka/dist`) must serve `index.html` for unknown paths,
because pool pages are `/0` … `/4`.

Extension: load the `extension/` folder as an unpacked extension (Chrome:
`chrome://extensions` → Developer mode → Load unpacked; Firefox:
`about:debugging` → Load Temporary Add-on → `manifest.json`), then open
starez.cz/nase-sportoviste with the frontend running. The extension opens the
app at `APP_URL` in `extension/main.js` (`http://localhost:5173`); for a
deployed app change it to an https address, or starez.cz blocks it.

## Retraining the model

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r model/requirements.txt
python preprocess/preprocess.py       # writes preprocess/data_zpracovane.csv
python model/train.py                 # writes model/holdout.keras and backend/model.keras (~2 min on a laptop CPU)
python model/evaluate.py              # error of model/holdout.keras on the held-out year vs. a simple baseline
python model/predict_example.py --pool 3 --date 2025-07-19 --temperature 32
```

### Data cleaning

- The second half of `data.csv` repeats every hour with only the subscriber
  count and an empty total. Those visitors are already in the first half, so
  the rows are dropped rather than counted as hours with zero visitors.
- Riviéra's points of sale (`RIV Koupaliště`, `RIV Automat`, `RIV Infostánek`)
  are summed into one pool. Negative counts (refunds) are summed in too, and an
  hour that stays negative is set to zero.
- The export only lists hours in which someone arrived. On days a pool was
  open, its other opening hours are added with zero visitors.
- Outdoor pools' rows outside June–August are dropped, as the app shows them
  closed then.
- A handful of impossible hourly counts (more than 3× the pool's 99.9th
  percentile in the training years, e.g. 14 334 at Zábrdovice) are removed.
- The weather series ends in 2022, so 2023–2024 rows are kept in the table but
  not used for training.

### Model

Inputs are only what is known in advance: pool, hour, weekday, month and the
day's maximum temperature. Categorical inputs are embedded and fed to a small
dense network trained with a Poisson loss. The backend takes the temperature
from the Open-Meteo forecast and falls back to the monthly average when the
forecast is unavailable.

Trained on 2016–2021 and tested on every opening hour of 2022, the mean
absolute error per hour is:

| Pool | Average visitors/hour | Model | Baseline* |
| --- | --- | --- | --- |
| Kohoutovice | 51 | 14.8 | 14.3 |
| Lužánky | 38 | 11.4 | 11.8 |
| Ponávka | 5 | 3.2 | 3.2 |
| Riviéra | 175 | 88.6 | 177.1 |
| Zábrdovice | 33 | 16.6 | 34.8 |
| **All** | | **14.6** | **21.0** |

\* average of the same pool, month, weekday and hour in the training years.
The model's advantage comes from temperature: it halves the error at the
outdoor pools, while at the indoor pools it is level with the baseline.
After the test, `train.py` trains the model for the backend again on
2016–2022 for the same number of epochs.

## API

- `GET /predictions/{pool_id}?date=YYYY-MM-DD&temperature=°C` – predicted
  arrivals for each opening hour. `date` defaults to today in Brno and
  `temperature` to the forecast. Outdoor pools return `"open": false` outside
  their season.
- `GET /pools` – pool IDs, names, opening hours and seasons.

Run the backend tests with `cd backend && poetry run pytest` and the Python
lint with `poetry -C backend run ruff check .` from the repository root. CI
(`.github/workflows/ci.yml`) runs both and builds the frontend.

