# Deployment View

| Item | Value |
|---|---|
| Project | Career Advisor Matching and Appointment System (SENG 321, Team 8) |
| Sprint | Sprint 2, updated to the implemented system in the final phase |
| Issues | #66, #171 |
| Owner | Yağız (DevOps and CI/CD Infrastructure Engineer) |
| Reviewer | Nil |
| Related decision | D-27 in `docs/decision.md` |
| Related architecture | `docs/architecture/c4.md` |

This document describes the deployment of the system as it is implemented in `docker-compose.yml` and `.github/workflows/`. It follows D-27: a React web client, a Django REST Framework API, PostgreSQL, Docker Compose, an external e-mail service and the Google Calendar API. The same container boundaries are used for local development and the course demonstration so that the team tests the topology it presents.

## 1. Deployment diagram

```mermaid
flowchart TB
    USER["Student, Advisor or Administrator<br/>Web browser"]
    GH["GitHub repository"]
    CI["GitHub Actions<br/>CI, Integration, E2E"]

    subgraph HOST["Docker host (docker compose)"]
        direction TB

        subgraph NET["Network app_private"]
            WEB["web container<br/>React, Vite server, port 5173"]
            API["api container<br/>Django REST Framework, port 8000"]
            DB[("db container<br/>PostgreSQL 17, no published port")]
        end

        CV[("cv_data volume<br/>mounted at /app/media")]
        PG[("postgres_data volume")]
    end

    CRON["cron on the host<br/>manage.py run_weekly_matching"]
    MAIL["E-mail service<br/>external (SMTP)"]
    GCAL["Google Calendar API<br/>external"]

    USER -->|"HTTP in development"| WEB
    WEB -->|"/api/v1 (Vite proxy)"| API
    API -->|"SQL"| DB
    API <-->|"CV read/write"| CV
    DB <-->|"database files"| PG
    CRON -->|"Sunday 22:00 Europe/Istanbul<br/>runs in the api image"| API
    API -->|"SMTP"| MAIL
    API <-->|"OAuth and HTTPS"| GCAL

    GH -->|"push or pull request"| CI
```

The database port is not published to the host. The web and API ports are published for the browser. The API is the only service that reads PostgreSQL and the CV files, so role and ownership checks cannot be bypassed from the browser. The compose file starts the Django development server and the Vite development server; a production setup would put a TLS entry point (HTTPS) in front of them. That entry point is not part of this repository.

## 2. Containers and runtime responsibilities

| Service | Technology | Responsibility | Exposed interface | Persistent data |
|---|---|---|---|---|
| `web` | React, JavaScript, HTML and CSS (Vite server) | Serves the responsive interface and forwards `/api/v1` to the API | Port 5173 | `frontend_node_modules` (dependencies only) |
| `api` | Python 3.12, Django REST Framework | Authentication, authorization, profiles, matching rules, appointments, CV access, notifications and integrations. Runs the migrations at start | Port 8000, `/api/v1`, health check at `/api/health/` | CV files through `cv_data` |
| `db` | PostgreSQL 17 | Stores users, profiles, interests, office hours, appointments, matching runs, change requests and Google connections | Private network only (port 5432 is not published) | `postgres_data` |

The weekly matching run is not a service of `docker-compose.yml`. The command `python manage.py run_weekly_matching` (Sunday 22:00 Europe/Istanbul) must be started by cron on the host, for example with `docker compose exec api python manage.py run_weekly_matching`. The administrator can also start a run from the web application (`runMatchingNow`).

External services are not placed in Docker Compose:

- the e-mail provider delivers verification and appointment messages (without `EMAIL_HOST` the API prints e-mails to its console);
- the Google Calendar API creates events and Meet links for advisors who connect it.

## 3. Docker Compose layout

`docker-compose.yml` contains three services, one private application network and three named volumes.

```text
docker-compose.yml
├── db
│   ├── mounts postgres_data
│   └── health check (pg_isready)
├── api
│   ├── depends on db health check
│   ├── runs migrate, then runserver on 0.0.0.0:8000
│   ├── mounts the source, docs/data (read only) and cv_data
│   └── health check on /api/health/
├── web
│   ├── depends on api health check
│   └── mounts the source and frontend_node_modules
├── networks
│   └── app_private
└── volumes
    ├── postgres_data
    ├── cv_data
    └── frontend_node_modules
```

The developer command is:

```bash
docker compose up --build
```

The stack is ready when the PostgreSQL health check succeeds, Django migrations have completed, the API health endpoint responds and the web application can reach `/api/v1`.

## 4. Configuration and secrets

Configuration is supplied through environment variables. `.env.example` documents the names without real credentials; `.env` and secret values are never committed.

| Variable group | Examples | Consumer |
|---|---|---|
| Django | `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `ALLOWED_HOSTS` | `api` |
| Database | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | `api`, `db` |
| Web/API | `VITE_API_BASE_URL`, `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL` | `web`, `api` |
| E-mail | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | `api` |
| Google Calendar | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` (a page of the web application), `GOOGLE_TOKEN_ENCRYPTION_KEY` | `api` |

Production traffic must use HTTPS. The database has no published port. CV downloads pass through authenticated API endpoints, and backups include both data volumes.

## 5. CI/CD pipeline

```mermaid
flowchart LR
    PR["Pull request to develop or main<br/>(also push to develop or main)"]

    subgraph CIW["Workflow CI"]
        BE["backend: ruff, pytest with coverage gate of 50%"]
        FE["frontend: npm lint and build"]
        COMP["compose: docker compose config"]
    end
    INT["Workflow Integration<br/>pytest against PostgreSQL 17"]
    E2E["Workflow E2E<br/>docker compose up, Playwright tests"]
    REVIEW["Required approval"]
    MERGE["Merge"]

    PR --> BE
    PR --> FE
    PR --> COMP
    PR --> INT
    PR --> E2E
    BE --> REVIEW
    FE --> REVIEW
    COMP --> REVIEW
    INT --> REVIEW
    E2E --> REVIEW
    REVIEW --> MERGE
```

Three GitHub Actions workflows run on every pull request to `develop` or `main` and on every push to them:

1. `ci.yml` (CI): three jobs. `backend` installs the dependencies, runs `ruff check .` and `pytest` with `--cov-fail-under=50` and uploads `coverage.xml`; `frontend` runs `npm ci`, `npm run lint` and `npm run build`; `compose` validates the compose file with `docker compose config`.
2. `integration.yml` (Integration): runs the tests in `career_advising/tests/integration` against a PostgreSQL 17 service container and uploads an HTML and a JUnit report (`docs/testing/integration-report.md`).
3. `e2e.yml` (E2E): starts the whole stack with `docker compose up -d --build --wait`, runs the Playwright tests and uploads the report (`docs/testing/e2e-report.md`).

No secrets are published; only test reports are kept as workflow artifacts. Merging stays manual and needs the approval required by the repository ruleset. Automatic deployment and release publishing are not part of the project.

## 6. Operational checks

| Check | Expected result |
|---|---|
| `docker compose config` | Configuration is valid (also run by the `compose` job) |
| Database health check | PostgreSQL accepts connections before Django starts |
| API health check | `/api/health/` responds after migrations |
| Web smoke check | The browser application loads and reaches the API (the E2E workflow) |
| Weekly run | One run starts at Sunday 22:00 Europe/Istanbul; an overlapping run is rejected (409 for the manual run, an error message for the command) |
| Persistence check | Restarting containers keeps PostgreSQL and CV data |
| Security check | The database port is not published, secrets are absent from Git, and protected data is served only through the API |
