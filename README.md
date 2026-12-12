# F1 Predictor

F1 Predictor shows the Formula 1 calendar, race results and championship standings from the 2026 regulation era onwards, with machine-learning [predictions](#predictions) for the next race and for the championship. The data refreshes itself after each session.

**Live site: <https://f1-predictor-vect000r.fly.dev>**

> This is an unofficial project and is not associated in any way with the Formula 1 companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks are trade marks of Formula One Licensing B.V.
>
> Non-commercial fan project.

## What is on the site

The frontend is designed as a printed race programme ("Paddock Programme"): serif type (Fraunces and Source Serif 4), ruled columns, square corners and a small, warm palette. It works on phones and desktops.

| Page | What it shows |
| --- | --- |
| Home | The next event, the top of both standings, a prediction summary and the latest podium |
| Schedule | The season calendar, with a page for each race |
| Standings | A points chart, then the driver and constructor tables |
| Drivers | The season's drivers, with a page for each one |
| Predictions | Race win, podium and points chances, the predicted qualifying order, teammate battles, title chances, and how accurate past predictions have been |
| About | How the predictions work, where the data comes from, and the limits |

## Data and licences

- Results, schedules and standings come from [Jolpica-F1](https://github.com/jolpica/jolpica-f1), licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- [OpenF1](https://openf1.org) is the fallback source, and supplies lap, tyre and weather data for model training. Its data is for non-commercial use. No OpenF1 code is included.
- Published model bundles are derived from Jolpica-F1 and OpenF1 data, and are under CC BY-NC-SA 4.0, for non-commercial use only.
- The code is released under the MIT licence ([LICENSE](LICENSE)).
- Data files, such as those in `server/tests/fixtures/`, are under CC BY-NC-SA 4.0 ([LICENSE-DATA](LICENSE-DATA)). That means **attribution** (credit the sources), **non-commercial** use only, and **ShareAlike** (data derived from them stays under the same licence).
- There are no driver photos.

## Architecture

One Docker container runs one Python process. It serves the API and the built web app from the same origin, and refreshes the data in the background.

```mermaid
flowchart LR
  Browser --> App
  subgraph App[FastAPI process]
    Web[Built React app]
    API[Read-only API]
    Sync[Background sync]
  end
  API --> DB[(SQLite)]
  API --> Model[(Model files)]
  Sync --> Model
  Sync --> Releases[GitHub releases]
  Train[Training workflow] -. publishes .-> Releases
  Sync --> DB
  Sync --> Jolpica[Jolpica-F1]
  Sync -. fallback .-> OpenF1
```

- **Server:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic, httpx.
- **Model:** LightGBM, NumPy, SciPy.
- **Web:** React, TypeScript, Vite, React Router, TanStack Query, Recharts, Tailwind CSS.
- **Database:** SQLite. It is a cache of public data and can be rebuilt at any time.
- **Hosting:** Fly.io.

```
server/            FastAPI app, sync job, model training, migrations and tests
web/               React app and its tests
docker/            container entrypoint
.github/workflows/ CI, deployment and model training
Dockerfile         production image
fly.toml           Fly.io settings
```

## Local development

You need Python 3.12 or newer, [uv](https://docs.astral.sh/uv/) and Node.js 26 or newer. LightGBM also needs the OpenMP runtime (`libgomp1` on Debian and Ubuntu).

### Server

```bash
cd server
uv sync
uv run alembic upgrade head
uv run python -m predictor sync
uv run uvicorn --factory predictor.main:create_app --reload
```

The API runs at `http://127.0.0.1:8000`. The first sync downloads the data and takes a little while because of the sources' rate limits.

### Web

In a second terminal:

```bash
cd web
npm ci
npm run dev
```

Open the address that Vite prints. It forwards `/api` and `/healthz` to the server on port 8000.

### Checks

```bash
cd server
uv run ruff check
uv run ruff format --check
uv run pytest
```

```bash
cd web
npm run lint
npm run test
npm run build
```

### Docker

```bash
docker build -t predictor .
docker run -p 8080:8080 -e SYNC_ENABLED=true -v predictor-data:/data predictor
```

The site is then at `http://localhost:8080`.

## Configuration

Settings are environment variables. The server also reads a `.env` file in the directory it is started from. Every variable is optional.

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./var/app.db` | Database location. The Docker image uses `sqlite:////data/app.db` |
| `STATIC_DIR` | unset | Folder with the built web app. The Docker image sets it |
| `MIN_SEASON` | `2026` | Oldest season that is fetched and shown |
| `SYNC_ENABLED` | `false` | Run the background sync inside the server |
| `SYNC_INTERVAL_MINUTES` | `60` | Time between sync cycles |
| `SYNC_STARTUP_DELAY_SECONDS` | `10` | Wait before the first cycle |
| `USER_AGENT` | `GridPredictor/1.0` | User agent sent to the data sources |
| `JOLPICA_BASE_URL` | `https://api.jolpi.ca/ergast/f1` | Jolpica-F1 API address |
| `OPENF1_BASE_URL` | `https://api.openf1.org/v1` | OpenF1 API address |
| `HTTP_TIMEOUT_SECONDS` | `10` | Timeout for each request to a source |
| `HTTP_MAX_ATTEMPTS` | `3` | Attempts for each request |
| `JOLPICA_MAX_PER_SECOND` | `3` | Jolpica rate limit per second |
| `JOLPICA_MAX_PER_HOUR` | `400` | Jolpica rate limit per hour |
| `OPENF1_MAX_PER_SECOND` | `2` | OpenF1 rate limit per second |
| `OPENF1_MAX_PER_MINUTE` | `25` | OpenF1 rate limit per minute |
| `QUALIFYING_DURATION_MINUTES` | `60` | Assumed length of qualifying, used to time the sync |
| `SPRINT_DURATION_MINUTES` | `60` | Assumed length of a sprint |
| `RACE_DURATION_MINUTES` | `120` | Assumed length of a race |
| `RACE_FORM_WINDOW` | `5` | Recent races used for the form-based prediction |
| `MODEL_DIR` | `./var/models` | Where the downloaded model is kept. The Docker image uses `/data/models` |
| `MODEL_RELEASE_REPO` | `vect000r/f1_predictor` | GitHub repository whose releases hold the model |
| `MODEL_REFRESH_HOURS` | `24` | Time between checks for a newer model |
| `MODEL_MAX_BYTES` | `60000000` | Largest model download that is accepted |
| `ML_SIMULATIONS` | `10000` | Simulations behind each probability |
| `ML_HISTORY_START` | `1996` | Training: oldest season used |
| `ML_ERA_START_YEARS` | `[1998,2009,2014,2017,2022,2026]` | Training: first year of each regulation era |
| `ML_FORM_HALF_LIFE_RACES` | `6` | Training: races after which a result counts half as much towards form |
| `JOLPICA_DUMP_URL` | `https://api.jolpi.ca/data/dumps/download/` | Training: where the Jolpica-F1 database dump is listed |
| `ML_DUMP_MAX_BYTES` | `100000000` | Training: largest dump that is accepted |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |

## API

Every endpoint is read-only. The full schema is at `/api/openapi.json`.

| Endpoint | Returns |
| --- | --- |
| `GET /healthz` | Health check |
| `GET /api/status` | Season phase, next event and last sync |
| `GET /api/seasons` | Stored seasons |
| `GET /api/seasons/{year}/schedule` | The season calendar |
| `GET /api/seasons/{year}/races/{round_number}` | One race with its sessions and results |
| `GET /api/seasons/{year}/drivers` | The season's drivers |
| `GET /api/seasons/{year}/drivers/{driver_id}` | One driver's season |
| `GET /api/seasons/{year}/standings/drivers` | Driver standings, latest or `?round=` |
| `GET /api/seasons/{year}/standings/constructors` | Constructor standings, latest or `?round=` |
| `GET /api/seasons/{year}/standings/drivers/history` | Driver points round by round |
| `GET /api/predictions/race` | Race prediction for the next race, or `?season=` and `&round=` |
| `GET /api/predictions/qualifying` | Qualifying prediction, same parameters as the race (needs a model) |
| `GET /api/predictions/teammates` | Chance of each driver beating their teammate, same parameters (needs a model) |
| `GET /api/predictions/championship` | Championship projection, optionally `?season=` |
| `GET /api/predictions/championship/history` | Title chances after each completed round, optionally `?season=` (needs a model) |

## Data refresh

When `SYNC_ENABLED` is true, the server runs a sync cycle every hour. Each cycle only fetches what is due:

- **After a session:** about one hour and three hours after it ends, and again the next morning. Missing results are retried hourly for three days.
- **Corrections:** the two most recent rounds are re-checked daily for a week, to pick up changes such as penalties.
- **Calendar:** daily during the season, weekly in the off-season. A new season appears once the source publishes its calendar.
- **Full re-sync:** the latest season with results is reloaded weekly.
- **Fallback:** if Jolpica-F1 fails or has no results yet, OpenF1 is used.
- **Model:** once a day it looks for a newer [model release](#releases-and-the-gate).

You can also run it by hand from `server/`:

```bash
uv run python -m predictor sync
uv run python -m predictor sync --full
uv run python -m predictor sync --full --season <year>
```

## Predictions

A machine-learning model makes the predictions. When no model is installed, two [simple baselines](#baselines) take over.

```mermaid
flowchart LR
  History[Past results] --> Features
  Features --> Ranker[LightGBM ranker]
  Features --> DNF[Retirement model]
  Ranker --> Sim[Plackett-Luce simulation]
  DNF --> Sim
  Sim --> Chances[Win, podium, points and title chances]
```

### The model

- **Inputs:** each driver's recent form and experience, the comparison with their teammate, their team's strength, their record at the circuit and their championship position. After qualifying, also the qualifying result and the starting grid. Every prediction uses only data from before the race (plus that qualifying).
- **Ranker:** [LightGBM](https://github.com/microsoft/LightGBM) learning-to-rank models give each driver a strength score. There are three: the race before qualifying, the race after qualifying, and qualifying itself.
- **Retirements:** a separate LightGBM model estimates each driver's chance of not finishing a race.
- **Probabilities:** each race is simulated 10,000 times with a Plackett-Luce model: the finishing order is drawn at random, with stronger drivers more likely to be ahead, and retired drivers go to the back. A "temperature" fitted on past races sets how much luck is involved. A driver's win chance is the share of simulations they win.
- **Championship:** every remaining race and sprint is simulated and the points are added to the current standings. A title chance is the share of simulations in which that driver or team finishes first.

### Training data

- Results from the Jolpica-F1 database dump, from 1996 onwards, topped up through its API with the races since the dump.
- Lap, tyre and weather summaries from OpenF1, from 2023 onwards. They are collected and shipped with the model, but the model does not use them as inputs yet.

### Training workflow

The [Train model](.github/workflows/train.yml) workflow runs every Monday, on demand, and when the training or model code changes on the `prediction_rework` branch. It:

1. builds the training history,
2. backtests the model against the baselines,
3. trains the final models,
4. packs them into a bundle with the history they need, and uploads it with the backtest report.

To run the same steps yourself, from `server/` (the first run downloads a lot of data and is slow because of rate limits):

```bash
uv run python -m predictor.ml pipeline --with-telemetry --work var/ml/work
```

The report is written to `var/ml/work/report/backtest.md`. The command exits with code 3 if the release gate fails.

### Releases and the gate

The backtest is "walk-forward": it replays the last three completed seasons and the current one, predicting each race with a model trained only on earlier races. A new model is released only if it beats the baselines on all of these:

| Prediction | Compared with | Must be better | Must be at least as good |
| --- | --- | --- | --- |
| Race, after qualifying | Qualifying order | Average position error, rank correlation | Winners picked, podium matched |
| Race, before qualifying | Recent form | Average position error, rank correlation | Winners picked, podium matched |
| Championship | Points projection | Average points error | |

If any check fails, nothing is released. If all pass and the workflow ran on `master`, the bundle is published as a GitHub release tagged `model-<date>-<run number>`. The app downloads the newest compatible release, verifies its checksums and switches to it without a restart. Until then it keeps the model it has, or the baselines.

### Baselines

- **Race:** once qualifying is done, the predicted finishing order is the qualifying order. Before that, drivers are ordered by their average finishing position over their most recent classified races. Ties go to the driver better placed in the championship. Drivers without a result come last.
- **Championship:** current points, plus remaining races times the driver's average race points, plus remaining sprints times their average sprint points.

The baselines give no percentages. Their past accuracy is shown instead; for the championship, only once a complete season of data exists.

## Deployment (Fly.io)

The app name and region are set in `fly.toml` (the `app` and `primary_region` lines).

1. Install [flyctl](https://fly.io/docs/flyctl/install/) and sign in with `fly auth login`.
2. Create the app and its volume:

   ```bash
   fly apps create <app-name>
   fly volumes create data --size 1 --region <region> --app <app-name>
   ```

3. Create a deploy token with `fly tokens create deploy --app <app-name>` and save it as the `FLY_API_TOKEN` secret in the GitHub repository (**Settings → Secrets and variables → Actions**).
4. Push to `master`. When CI passes, the Deploy workflow releases the app and checks `/healthz`. Without the secret it skips the deploy.
5. Check that `/api/status` shows a recent `last_sync_at`.

To run a full sync on the server:

```bash
fly ssh console --app <app-name> -C "python -m predictor sync --full"
```

**Keep one machine and one worker.** The sync runs inside the web process, so extra copies would sync twice and would not share the SQLite file.

**Backups:** the database only holds public data. If it is lost, a full sync rebuilds it.

## Contributing

Pull requests are welcome.

- No comments in code; use clear names and small functions.
- Add tests for every change in behaviour.
- Run the checks above before opening a pull request. [CI](.github/workflows/ci.yml) runs them again and builds the Docker image.

## Author

[vect000r on GitHub](https://github.com/vect000r)
