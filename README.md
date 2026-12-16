# RaMa-Scene

RaMa-Scene analyses Environmentally Extended Input-Output (EEIO) tables. It answers three questions for a
chosen sector and year: the footprint of a sector in a region, the sectors that contribute to it, and the
direct impacts of the sector in each region. Scenario modelling (changing technology or final demand) is
planned. The data is EXIOBASE 3.11.2 (industry by industry, 2015 to 2024), in the RaMa-Scene dataset version v5.

Licence: GPL-3.0. See [LICENSE](LICENSE).

## How it works

- **Frontend:** a single-page app in `frontend/` (React, TypeScript, Vite).
- **API:** Django REST Framework under `/api/`.
  - `GET /api/catalog/` lists the years, products, countries and indicators with their ids.
  - `POST /api/jobs/` starts a calculation and returns a job id (HTTP 202).
  - `GET /api/jobs/<id>/` returns the job status and, when completed, the result.
  - Too many active jobs return HTTP 429.
- **Background work:** Celery workers run the calculations. Results are stored on the job.
- **Numerics:** `ramascene/analyze.py` (the four analysis routes), `ramascene/modelling.py` (scenario
  changes), and `ramascene/woodbury.py` (Sherman–Morrison–Woodbury updates of the Leontief inverse, so a
  scenario does not re-invert the full matrix).

The client polls the job endpoint until the status is `completed` or `failed`. There are no websockets.

## Repository layout

| Path | Contents |
|---|---|
| `ramascene/` | Django app: models, API, Celery tasks, numerical core, tests |
| `ramasceneMasterProject/` | Project settings (`config/`), Celery app, URL routing |
| `frontend/` | React + TypeScript frontend |
| `python_ini/data/` | Hierarchies and indicator tables loaded by `populateHierarchies` |
| `scripts/` | Development helpers (`dev-up.sh`) and `make_precalculated.py` |
| `docker/`, `.github/workflows/` | nginx config and container entrypoint; CI and manual deploy workflows |
| `docs/` | Sphinx documentation |
| `requirements.txt`, `requirements-dev.txt` | Python dependencies (runtime, and tests) |
| `docker-compose.yml`, `Dockerfile` | Container setup |

The data preparation scripts (turning raw EXIOBASE and geography sources into the CSVs above) live in a
separate repository, `ramascene-preprocessing`. They are not needed to run the app.

## Getting started

### Prerequisites
- Python 3.13
- Node.js 22 or newer
- RabbitMQ (the Celery broker)
- The EXIOBASE dataset, version v5, as binary matrices per year. The data is not in this repository.

### Python environment
```
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Configuration
Copy `.env.example` to `.env` and fill in the values. Settings are read from the environment:
- `DJANGO_SETTINGS_MODULE` selects the settings module, for example `ramasceneMasterProject.config.dev`.
- `DATASETS_DIR` is the folder containing the dataset, and `DATASETS_VERSION` is `v5`.
- `BROKER_URL` is the Celery broker.
- `RAMASCENE_MAX_ACTIVE_JOBS` caps the jobs queued or running at once.

Never commit `.env`.

### Database and hierarchies
```
python manage.py migrate
python manage.py populateHierarchies
```

### Run the backend
Start the Celery workers, one per queue, then the development server:
```
celery -A ramasceneMasterProject worker -l info --concurrency 1 --max-tasks-per-child 1 --queues calc_default -n worker1.%h
celery -A ramasceneMasterProject worker -l info --concurrency 1 --max-tasks-per-child 1 --queues modelling -n worker2.%h
python manage.py runserver
```

On macOS, set `export FORKED_BY_MULTIPROCESSING=1` in the terminal that runs the Celery workers. Without it every job fails with `not enough values to unpack (expected 3, got 0)`. `scripts/dev-up.sh` sets it for you.

### Run the frontend
```
cd frontend
npm install
npm run dev
```
The dev server proxies `/api` to the Django server on port 8000.

## Tests

```
pytest
```

- `test_api_jobs.py`, `test_api_catalog.py`, `test_woodbury.py`, `test_modelling.py`: unit tests. They run
  without the dataset, except where a test needs the database.
- `test_dataset_job.py` and `test_dataset_consistency.py`: check the converted dataset, and a job through the API
  against the matrices. They need the dataset (`DATASETS_DIR`, `DATASETS_VERSION`) and run Celery eagerly.
  `test_validation_analytical.py` is skipped: its EXIOBASE 3.3 reference values no longer apply.
- `test_celery_integration.py`: is skipped until its selections are updated for 163 industries (it starts a real
  Celery worker, so it needs RabbitMQ).

Frontend:
```
cd frontend
npm test
npm run build
```

Afterwards, repopulate the database with `python manage.py populateHierarchies` if a test has changed it.

## Licence and contributions

RaMa-Scene is released under the GNU General Public License v3.0. Contributions are welcome through pull
requests on the repository.

## Deployment

The stack in `docker-compose.yml` has five containers: `web` (nginx, serves the built frontend and proxies
`/api/`), `api` (gunicorn), two Celery workers (`calc_default` and `modelling` queues) and RabbitMQ. Only `web`
publishes a port, on `127.0.0.1:${RAMASCENE_PORT}` (default 8081); put TLS in front of it with a reverse proxy or
a tunnel. Deployments are approved by the project owner before they go live.

1. Copy `.env.example` to `.env` and fill it in. `DATASETS_DIR` is the folder on the server with the dataset
   (mounted read-only into the containers).
   The resource settings have low defaults, so the stack can share a host with other services:
   `WEB_CONCURRENCY` (gunicorn workers, 2), `API_MEM_LIMIT` (2g), `CALC_MEM_LIMIT` and `MODELLING_MEM_LIMIT`
   (6g each), `WORKER_CPUS` (2 per worker) and `OPENBLAS_NUM_THREADS` / `OMP_NUM_THREADS` (2 per worker).
2. `docker compose up -d --build`. The `api` container applies migrations and loads the hierarchies at start.
3. The precalculated landing analysis is `frontend/public/precalculated.json`; regenerate it with
   `python scripts/make_precalculated.py` whenever the dataset changes.

The `Deploy` GitHub workflow runs this on the server over SSH. It is manual and uses the `production`
environment, which should require an approval before it runs.

Known limits: the API and the workers share one SQLite file on a volume, which is fine for the expected load
but should move to PostgreSQL if concurrency grows.
