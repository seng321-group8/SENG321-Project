# Career Advisor Matching and Appointment System

[![SonarCloud Quality Gate](https://sonarcloud.io/api/project_badges/measure?project=seng321-group8_SENG321-Project&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=seng321-group8_SENG321-Project)

SENG 321 Software Engineering Project, Group 8.

A web system that matches students with suitable career advisors and lets them book appointments in one place.

## Team and Roles

| Member | Role | Primary responsibility |
|---|---|---|
| Aybüke BALÇIK | Product Owner and Requirements Engineer | Requirements engineering and product vision: user stories, acceptance criteria, product backlog, prioritization |
| Şevval Nil UÇAR | Scrum Master and Agile Process Coach | Agile process management and communication: RACI matrix, stand-up and retrospective records, impediment tracking, project board |
| Fatima Zehra ÖKTEM | Lead Software Architect and Technical Lead | System and software architecture: C4 and UML diagrams, API-first decisions, code review leadership |
| Ebrar COMART | QA and Test Automation Engineer | Quality assurance: test plans, unit, integration and end-to-end tests, defect tracking, coverage monitoring |
| Yağız Efe DERE | DevOps and CI/CD Infrastructure Engineer | Infrastructure and deployment: GitHub Actions pipeline, Docker configuration, docker-compose |
| Emine BARAN | Implementation and Integration Engineer | Feature implementation, cross-component integration, API and UI coordination, integration defect resolution |

Detailed responsibilities per activity: [RACI matrix](docs/raci.md).

## Documentation

- [Team roles and RACI](docs/raci.md)
- [Decision log](docs/decision.md)
- [Project proposal](docs/proposal.md)
- [System vision and boundary](docs/vision-boundary.md)
- [Git-Flow policy](docs/git-flow.md)
- [Product backlog](docs/backlog.md)
- [OpenAPI contract](openapi.yaml)
- [Software requirements specification](docs/srs.md)
- [Use cases](docs/use-cases.md)
- [Requirements traceability and consistency review](docs/traceability.md)
- [Non-functional and security requirements](docs/nfr.md)
- [Quality measures](docs/quality-measures.md)
- UX: [user flows](docs/ux/user-flows.md), [student screens](docs/ux/student-screens.md), [advisor and admin screens](docs/ux/advisor-admin-screens.md)
- Architecture: [C4 model](docs/architecture/c4.md), [deployment view](docs/architecture/deployment.md), [sequence diagrams: registration and matching](docs/architecture/sequence-auth-matching.md), [sequence diagrams: appointment and advisor change](docs/architecture/appointment-change.md), [class diagram](docs/architecture/class-diagram.md)
- [Interest list](docs/interest-list.md) and [advisor seed data](docs/data/advisor-seed-data.md)
- [Stand-up records](docs/standups.md)
- [Retrospectives](docs/retrospective.md)

## Repository workflow

- `main`: assessed and released versions only, tagged per sprint.
- `develop`: integrated work for the next release (default branch).
- `feature/<issue>-<short-name>`: one branch per issue.
- No direct pushes to `main` or `develop`. Every change goes through a pull request linked to an issue and reviewed by at least one teammate.

## Run locally and demo

Docker Desktop (or a running Docker Engine with Compose) is required. From a clean clone, run this command in the repository root:

```bash
docker compose up --build
```

The first run builds the API and web images, starts PostgreSQL, applies Django migrations, and starts the API and web app. No `.env` file is required for the local defaults. If your Docker installation uses the standalone Compose command, use `docker-compose up --build` instead. Wait until all three services are healthy, then open the web app at <http://localhost:5173/login>. The API health check is <http://localhost:8000/api/health/>; API routes start at `/api/v1/`. All three services have health checks and restart automatically after an unexpected stop.

For custom local settings, copy `.env.example` to `.env` before starting the stack and replace its development secret and passwords. Do not use the default secrets or demo credentials in a deployed environment. `.env` is ignored by Git.

### Load the demo data

Set `SEED_DEMO=true` before starting Compose to load the demo data during startup. From a clean clone, use one of these commands:

```powershell
# Windows PowerShell
$env:SEED_DEMO='true'; docker compose up --build
```

```bash
# macOS or Linux shell
SEED_DEMO=true docker compose up --build
```

The API waits for migrations and seeding to finish before it becomes healthy; the web app starts after that. For an already running stack, load the data manually from the repository root:

```bash
docker compose exec api python manage.py seed_demo
```

This loads 5 departments, 44 interests, 24 placeholder advisors, one administrator and six students waiting for matching. Automatic seeding runs only when the demo administrator is absent, so restarting the stack does not overwrite existing demo data. The manual command is safe to run again but resets seed account passwords and advisor details. Use `docker-compose exec api python manage.py seed_demo` if your installation uses standalone Compose. All demo accounts have the password `DemoPass123` by default:

| Role | Demo login |
|---|---|
| Administrator | `admin.demo@ankarabilim.edu.tr` |
| Advisor | `advisor.adv01@ankarabilim.edu.tr` (through `advisor.adv24@ankarabilim.edu.tr`) |
| Student | `s230000001@ankarabilim.edu.tr` (through `s230000006@ankarabilim.edu.tr`) |

### Suggested demo

1. Log in as the administrator and open **Quotas & Matching**. Show the seeded advisors and six waiting students, then select **Run Matching Now**.
2. Log out and log in as `s230000001@ankarabilim.edu.tr`. Open **My Advisor** to show the resulting match and **Profile** to show the seeded interests.
3. Log out and log in as `advisor.adv01@ankarabilim.edu.tr`. Open **Profile** to show the advisor's seeded details and office hours.

The seed students start unmatched, so the administrator must run matching before **My Advisor** shows an assignment. Matching may select an advisor other than ADV-01 for the example student; the advisor login above is for showing a seeded advisor profile.

### Back up and restore the database

PostgreSQL and uploaded CV files use named volumes. The `backups/` folder is mounted into the database container and ignored by Git. With the default database name and user, create a PostgreSQL custom-format backup:

```bash
docker compose exec -T db pg_dump -U career_advising -d career_advising -Fc -f /backups/career_advising.dump
```

The file appears at `backups/career_advising.dump` on the host. With custom `POSTGRES_USER` or `POSTGRES_DB`, substitute those values in both commands. To restore, stop the app connections first:

```bash
docker compose stop api web
docker compose exec -T db pg_restore -U career_advising -d career_advising --clean --if-exists --no-owner --single-transaction --exit-on-error /backups/career_advising.dump
docker compose start api web
```

This replaces the database contents with the backup; the CV volume is separate and is not included. Keep a separate copy of `backups/` outside the project before deleting the project directory. Stop the stack with `docker compose down` (or `docker-compose down`). Add `-v` only when intentionally deleting local database and CV data.

The clean-clone startup, automatic demo seed, health endpoints, and backup/restore were tested on Windows with Docker Desktop and on macOS (Apple Silicon) with Docker Desktop on December 24, 2026 ([#190](https://github.com/seng321-group8/SENG321-Project/pull/190)). On macOS, clone the repository outside the Desktop and Documents folders (for example in your home folder): macOS privacy settings can block Docker from reading those folders and Compose then stops with `open ..: operation not permitted`.

For host-side backend development, install `backend/requirements-dev.txt`, run commands from `backend/`, and leave `POSTGRES_HOST` unset to use the local SQLite fallback. Frontend commands run from `frontend/` with `npm install`, `npm run lint` and `npm run build`.

## Tests and coverage

Backend unit tests live in `backend/career_advising/tests/` and run on every push and pull request in the [CI workflow](https://github.com/seng321-group8/SENG321-Project/actions/workflows/ci.yml). The build fails when total coverage is below 50 percent.

- Run locally from `backend/`: `pytest -q --cov=career_advising --cov-report=term-missing`
- Coverage report: open the latest [CI run on `develop`](https://github.com/seng321-group8/SENG321-Project/actions/workflows/ci.yml?query=branch%3Adevelop) and download the `backend-coverage` artifact (`coverage.xml`). The coverage percentage is also printed in the "Run tests with coverage gate" step.
- Test plan and scenario IDs: [`docs/test-scenario-matrix.md`](docs/test-scenario-matrix.md)
- SonarCloud analysis: [workflow](.github/workflows/sonar.yml), [scanner settings](sonar-project.properties), [project dashboard](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project), and [quality report](docs/quality/sonarqube-report.md). The project is imported on the Free plan and `SONAR_TOKEN` is configured as a GitHub Actions repository secret. The CI scanner waits for the quality gate result.

## License

Licensed under the Apache License 2.0. See [LICENSE](LICENSE).

## Sprint 1 Submission

Team: Group 8
Project: Career Advisor Matching and Appointment System
Repository: https://github.com/seng321-group8/SENG321-Project
Release tag: [sprint-1](https://github.com/seng321-group8/SENG321-Project/releases/tag/sprint-1)

### Team members
| Name | Role | GitHub |
|---|---|---|
| Aybüke BALÇIK | Product Owner and Requirements Engineer | [@aybuke9](https://github.com/aybuke9) |
| Şevval Nil UÇAR | Scrum Master and Agile Process Coach | [@niluccr](https://github.com/niluccr) |
| Fatima Zehra ÖKTEM | Lead Software Architect and Technical Lead | [@fatimazhroktem](https://github.com/fatimazhroktem) |
| Ebrar COMART | QA and Test Automation Engineer | [@ebrarcomart](https://github.com/ebrarcomart) |
| Yağız Efe DERE | DevOps and CI/CD Infrastructure Engineer | [@yagizder](https://github.com/yagizder) |
| Emine BARAN | Implementation and Integration Engineer | [@Eminebaran](https://github.com/Eminebaran) |

### Deliverables
| Deliverable | File | Issue | Pull requests |
|---|---|---|---|
| Project proposal | docs/proposal.md | #14 | #39 |
| System vision and boundary | docs/vision-boundary.md | #15 | #31, #48, #51 |
| OpenAPI draft | openapi.yaml | #16 | #32, #33, #43, #49 |
| Roles and RACI matrix | docs/raci.md | #9 | #10, #11, #21 |
| Git-Flow workflow and README | docs/git-flow.md | #18 | #12, #20, #22, #23, #24, #26, #27, #30, #44 |
| Product backlog | docs/backlog.md | #17 | #32, #41 |
| Decision log | docs/decision.md | #13 | #19, #25, #35 |
| Acceptance criteria and test matrix | docs/acceptance-criteria-draft.md, docs/test-scenario-matrix.md | #17 | #34, #38, #40, #42, #46 |
| Stand-up records and retrospective | docs/standups.md, docs/retrospective.md | #13 | #28, #29, #45, #47, #52 |

### Evidence
- Release tag: `sprint-1`
- Project board: [GitHub Project](https://github.com/orgs/seng321-group8/projects/4)
- Issues: [GitHub Issues](https://github.com/seng321-group8/SENG321-Project/issues)
- Pull requests: [GitHub Pull Requests](https://github.com/seng321-group8/SENG321-Project/pulls?q=is%3Apr)
- Commits: [GitHub Commits](https://github.com/seng321-group8/SENG321-Project/commits/develop/)

---

## Sprint 2 Submission

Team: Group 8
Project: Career Advisor Matching and Appointment System
Repository: https://github.com/seng321-group8/SENG321-Project
Release tag: [sprint-2](https://github.com/seng321-group8/SENG321-Project/releases/tag/sprint-2)

### Team members
| Name | Role | GitHub | Sprint 2 work | Issues | Pull requests |
|---|---|---|---|---|---|
| Aybüke BALÇIK | Product Owner and Requirements Engineer | [@aybuke9](https://github.com/aybuke9) | SRS, use cases, refined backlog, interest list, decision log | [#57](https://github.com/seng321-group8/SENG321-Project/issues/57), [#58](https://github.com/seng321-group8/SENG321-Project/issues/58), [#59](https://github.com/seng321-group8/SENG321-Project/issues/59), [#72](https://github.com/seng321-group8/SENG321-Project/issues/72) | [#74](https://github.com/seng321-group8/SENG321-Project/pull/74), [#75](https://github.com/seng321-group8/SENG321-Project/pull/75), [#76](https://github.com/seng321-group8/SENG321-Project/pull/76), [#83](https://github.com/seng321-group8/SENG321-Project/pull/83), [#105](https://github.com/seng321-group8/SENG321-Project/pull/105), [#113](https://github.com/seng321-group8/SENG321-Project/pull/113), [#114](https://github.com/seng321-group8/SENG321-Project/pull/114), [#124](https://github.com/seng321-group8/SENG321-Project/pull/124) |
| Şevval Nil UÇAR | Scrum Master and Agile Process Coach | [@niluccr](https://github.com/niluccr) | User flows, student screens, advisor seed data, submission and release | [#62](https://github.com/seng321-group8/SENG321-Project/issues/62), [#63](https://github.com/seng321-group8/SENG321-Project/issues/63), [#71](https://github.com/seng321-group8/SENG321-Project/issues/71), [#72](https://github.com/seng321-group8/SENG321-Project/issues/72) | [#73](https://github.com/seng321-group8/SENG321-Project/pull/73), [#77](https://github.com/seng321-group8/SENG321-Project/pull/77), [#82](https://github.com/seng321-group8/SENG321-Project/pull/82), [#111](https://github.com/seng321-group8/SENG321-Project/pull/111), [#115](https://github.com/seng321-group8/SENG321-Project/pull/115)–[#119](https://github.com/seng321-group8/SENG321-Project/pull/119), [#121](https://github.com/seng321-group8/SENG321-Project/pull/121)–[#123](https://github.com/seng321-group8/SENG321-Project/pull/123), [#125](https://github.com/seng321-group8/SENG321-Project/pull/125) |
| Fatima Zehra ÖKTEM | Lead Software Architect and Technical Lead | [@fatimazhroktem](https://github.com/fatimazhroktem) | C4 model, OpenAPI contract, SRS–API alignment | [#65](https://github.com/seng321-group8/SENG321-Project/issues/65), [#70](https://github.com/seng321-group8/SENG321-Project/issues/70) | [#78](https://github.com/seng321-group8/SENG321-Project/pull/78), [#101](https://github.com/seng321-group8/SENG321-Project/pull/101), [#104](https://github.com/seng321-group8/SENG321-Project/pull/104), [#112](https://github.com/seng321-group8/SENG321-Project/pull/112) |
| Ebrar COMART | QA and Test Automation Engineer | [@ebrarcomart](https://github.com/ebrarcomart) | Quality measures, advisor and admin screens | [#61](https://github.com/seng321-group8/SENG321-Project/issues/61), [#64](https://github.com/seng321-group8/SENG321-Project/issues/64) | [#80](https://github.com/seng321-group8/SENG321-Project/pull/80), [#81](https://github.com/seng321-group8/SENG321-Project/pull/81), [#120](https://github.com/seng321-group8/SENG321-Project/pull/120), [#126](https://github.com/seng321-group8/SENG321-Project/pull/126) |
| Yağız Efe DERE | DevOps and CI/CD Infrastructure Engineer | [@yagizder](https://github.com/yagizder) | NFR and security requirements, deployment view, sequence diagrams (registration, login, matching) | [#60](https://github.com/seng321-group8/SENG321-Project/issues/60), [#66](https://github.com/seng321-group8/SENG321-Project/issues/66), [#67](https://github.com/seng321-group8/SENG321-Project/issues/67) | [#106](https://github.com/seng321-group8/SENG321-Project/pull/106), [#107](https://github.com/seng321-group8/SENG321-Project/pull/107), [#108](https://github.com/seng321-group8/SENG321-Project/pull/108) |
| Emine BARAN | Implementation and Integration Engineer | [@Eminebaran](https://github.com/Eminebaran) | Class diagram and ER, sequence diagrams (appointment, advisor change) | [#68](https://github.com/seng321-group8/SENG321-Project/issues/68), [#69](https://github.com/seng321-group8/SENG321-Project/issues/69) | [#79](https://github.com/seng321-group8/SENG321-Project/pull/79), [#102](https://github.com/seng321-group8/SENG321-Project/pull/102), [#103](https://github.com/seng321-group8/SENG321-Project/pull/103) |

### Deliverables
| Deliverable | File | Issue | Pull requests |
|---|---|---|---|
| Software requirements specification | [`docs/srs.md`](docs/srs.md) | [#57](https://github.com/seng321-group8/SENG321-Project/issues/57) | [#74](https://github.com/seng321-group8/SENG321-Project/pull/74), [#104](https://github.com/seng321-group8/SENG321-Project/pull/104), [#114](https://github.com/seng321-group8/SENG321-Project/pull/114) |
| Use cases and coverage matrix | [`docs/use-cases.md`](docs/use-cases.md) | [#58](https://github.com/seng321-group8/SENG321-Project/issues/58) | [#75](https://github.com/seng321-group8/SENG321-Project/pull/75), [#105](https://github.com/seng321-group8/SENG321-Project/pull/105) |
| Requirements traceability and consistency review | [`docs/traceability.md`](docs/traceability.md) | [#57](https://github.com/seng321-group8/SENG321-Project/issues/57) | [#124](https://github.com/seng321-group8/SENG321-Project/pull/124) |
| Refined product backlog | [`docs/backlog.md`](docs/backlog.md) | [#59](https://github.com/seng321-group8/SENG321-Project/issues/59) | [#76](https://github.com/seng321-group8/SENG321-Project/pull/76) |
| Non-functional and security requirements | [`docs/nfr.md`](docs/nfr.md) | [#60](https://github.com/seng321-group8/SENG321-Project/issues/60) | [#107](https://github.com/seng321-group8/SENG321-Project/pull/107) |
| Quality measures | [`docs/quality-measures.md`](docs/quality-measures.md) | [#61](https://github.com/seng321-group8/SENG321-Project/issues/61) | [#80](https://github.com/seng321-group8/SENG321-Project/pull/80) |
| User flows | [`docs/ux/user-flows.md`](docs/ux/user-flows.md) | [#62](https://github.com/seng321-group8/SENG321-Project/issues/62) | [#73](https://github.com/seng321-group8/SENG321-Project/pull/73) |
| Student screens | [`docs/ux/student-screens.md`](docs/ux/student-screens.md) | [#63](https://github.com/seng321-group8/SENG321-Project/issues/63) | [#77](https://github.com/seng321-group8/SENG321-Project/pull/77) |
| Advisor and admin screens | [`docs/ux/advisor-admin-screens.md`](docs/ux/advisor-admin-screens.md) | [#64](https://github.com/seng321-group8/SENG321-Project/issues/64) | [#81](https://github.com/seng321-group8/SENG321-Project/pull/81), [#120](https://github.com/seng321-group8/SENG321-Project/pull/120), [#126](https://github.com/seng321-group8/SENG321-Project/pull/126) |
| C4 model | [`docs/architecture/c4.md`](docs/architecture/c4.md) | [#65](https://github.com/seng321-group8/SENG321-Project/issues/65) | [#78](https://github.com/seng321-group8/SENG321-Project/pull/78), [#112](https://github.com/seng321-group8/SENG321-Project/pull/112) |
| Deployment view | [`docs/architecture/deployment.md`](docs/architecture/deployment.md) | [#66](https://github.com/seng321-group8/SENG321-Project/issues/66) | [#106](https://github.com/seng321-group8/SENG321-Project/pull/106) |
| Sequence diagrams: registration, login, matching | [`docs/architecture/sequence-auth-matching.md`](docs/architecture/sequence-auth-matching.md) | [#67](https://github.com/seng321-group8/SENG321-Project/issues/67) | [#108](https://github.com/seng321-group8/SENG321-Project/pull/108) |
| Sequence diagrams: appointment, advisor change | [`docs/architecture/appointment-change.md`](docs/architecture/appointment-change.md) | [#68](https://github.com/seng321-group8/SENG321-Project/issues/68) | [#79](https://github.com/seng321-group8/SENG321-Project/pull/79), [#103](https://github.com/seng321-group8/SENG321-Project/pull/103) |
| Class diagram and database schema | [`docs/architecture/class-diagram.md`](docs/architecture/class-diagram.md) | [#69](https://github.com/seng321-group8/SENG321-Project/issues/69) | [#79](https://github.com/seng321-group8/SENG321-Project/pull/79), [#102](https://github.com/seng321-group8/SENG321-Project/pull/102) |
| OpenAPI contract | [`openapi.yaml`](openapi.yaml) | [#70](https://github.com/seng321-group8/SENG321-Project/issues/70) | [#101](https://github.com/seng321-group8/SENG321-Project/pull/101) |
| Advisor interest list and seed data | [`docs/interest-list.md`](docs/interest-list.md), [`docs/data/advisor-seed.json`](docs/data/advisor-seed.json), [`docs/data/advisor-seed-data.md`](docs/data/advisor-seed-data.md) | [#72](https://github.com/seng321-group8/SENG321-Project/issues/72) | [#82](https://github.com/seng321-group8/SENG321-Project/pull/82), [#83](https://github.com/seng321-group8/SENG321-Project/pull/83) |
| Decision log updates (D-21, D-25, D-28) | [`docs/decision.md`](docs/decision.md) | [#72](https://github.com/seng321-group8/SENG321-Project/issues/72) | [#83](https://github.com/seng321-group8/SENG321-Project/pull/83), [#113](https://github.com/seng321-group8/SENG321-Project/pull/113) |
| Submission, stand-ups, retrospective | [`README.md`](README.md), [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md), [`docs/standups.md`](docs/standups.md), [`docs/retrospective.md`](docs/retrospective.md) | [#71](https://github.com/seng321-group8/SENG321-Project/issues/71) | [#111](https://github.com/seng321-group8/SENG321-Project/pull/111), [#115](https://github.com/seng321-group8/SENG321-Project/pull/115)–[#119](https://github.com/seng321-group8/SENG321-Project/pull/119), [#121](https://github.com/seng321-group8/SENG321-Project/pull/121)–[#123](https://github.com/seng321-group8/SENG321-Project/pull/123), [#125](https://github.com/seng321-group8/SENG321-Project/pull/125) |

### Design files
- [User flows (FigJam)](https://www.figma.com/board/yCbRs4vPk9B99bneEDwANZ/Career-Advisor-Matching---User-Flows?node-id=0-1&t=vo9uhkk9qqeXH3nt-1)
- [Student screens (Figma)](https://www.figma.com/design/4EBRTQr6qI3nCYrgwtjXFN/Career-Advisor-Matching---Screens?node-id=0-1&t=FTJWB3RPnHpztpoo-1)
- [Advisor and admin screens (Figma)](https://www.figma.com/design/YWPkjTqH5NflMmNDhqw4uu/Advisor-and-Administrator-Screens?node-id=0-1&t=NmPhA2VEReo0FdlC-1)

### Evidence
- Release: [sprint-2](https://github.com/seng321-group8/SENG321-Project/releases/tag/sprint-2)
- Milestone: [Sprint 2](https://github.com/seng321-group8/SENG321-Project/milestone/1?closed=1)
- Individual contributions: [CONTRIBUTIONS.md](CONTRIBUTIONS.md)
- Project board: [GitHub Project](https://github.com/orgs/seng321-group8/projects/4) (view "Sprint 2")
- Issues: [GitHub Issues](https://github.com/seng321-group8/SENG321-Project/issues)
- Pull requests: [GitHub Pull Requests](https://github.com/seng321-group8/SENG321-Project/pulls?q=is%3Apr)
- Commits: [GitHub Commits](https://github.com/seng321-group8/SENG321-Project/commits/develop/)

## Sprint 3 Submission

Team: Group 8
Project: Career Advisor Matching and Appointment System
Repository: https://github.com/seng321-group8/SENG321-Project
Release tag: [sprint-3](https://github.com/seng321-group8/SENG321-Project/releases/tag/sprint-3)

Sprint 3 delivers the first working version of the MVP (D-30: US-01 – US-20, US-25, US-26), a GitHub Actions CI pipeline and backend unit tests with a 50 percent coverage gate. Google Calendar/Meet, the manual meeting link screen and CV upload are outside the MVP (D-30).

### Working system
The system starts with one command from a clean clone: `docker compose up --build`, then `docker compose exec api python manage.py seed_demo` for the demo data. See [Run locally and demo](#run-locally-and-demo) for the demo accounts and a short demo script. There is no hosted deployment in Sprint 3.

### Team members
| Name | Role | GitHub | Sprint 3 work | Issues | Pull requests |
|---|---|---|---|---|---|
| Aybüke BALÇIK | Product Owner and Requirements Engineer | [@aybuke9](https://github.com/aybuke9) | MVP scope, seed data loader, administrator screens, end-to-end checklist | [#97](https://github.com/seng321-group8/SENG321-Project/issues/97), [#98](https://github.com/seng321-group8/SENG321-Project/issues/98), [#99](https://github.com/seng321-group8/SENG321-Project/issues/99), [#132](https://github.com/seng321-group8/SENG321-Project/issues/132) | [#141](https://github.com/seng321-group8/SENG321-Project/pull/141), [#156](https://github.com/seng321-group8/SENG321-Project/pull/156), [#157](https://github.com/seng321-group8/SENG321-Project/pull/157), [#158](https://github.com/seng321-group8/SENG321-Project/pull/158), [#164](https://github.com/seng321-group8/SENG321-Project/pull/164), [#165](https://github.com/seng321-group8/SENG321-Project/pull/165) |
| Şevval Nil UÇAR | Scrum Master and Agile Process Coach | [@niluccr](https://github.com/niluccr) | React skeleton, login/register/profile screens, advisor screens, test fixes, seed anonymization, submission and release | [#92](https://github.com/seng321-group8/SENG321-Project/issues/92), [#93](https://github.com/seng321-group8/SENG321-Project/issues/93), [#94](https://github.com/seng321-group8/SENG321-Project/issues/94), [#96](https://github.com/seng321-group8/SENG321-Project/issues/96), [#100](https://github.com/seng321-group8/SENG321-Project/issues/100) | [#133](https://github.com/seng321-group8/SENG321-Project/pull/133), [#134](https://github.com/seng321-group8/SENG321-Project/pull/134), [#142](https://github.com/seng321-group8/SENG321-Project/pull/142), [#143](https://github.com/seng321-group8/SENG321-Project/pull/143), [#146](https://github.com/seng321-group8/SENG321-Project/pull/146)–[#148](https://github.com/seng321-group8/SENG321-Project/pull/148), [#150](https://github.com/seng321-group8/SENG321-Project/pull/150), [#151](https://github.com/seng321-group8/SENG321-Project/pull/151), [#159](https://github.com/seng321-group8/SENG321-Project/pull/159), [#162](https://github.com/seng321-group8/SENG321-Project/pull/162) |
| Fatima Zehra ÖKTEM | Lead Software Architect and Technical Lead | [@fatimazhroktem](https://github.com/fatimazhroktem) | Registration and login, matching engine, administrator API, booking window decision | [#87](https://github.com/seng321-group8/SENG321-Project/issues/87), [#89](https://github.com/seng321-group8/SENG321-Project/issues/89), [#129](https://github.com/seng321-group8/SENG321-Project/issues/129) | [#136](https://github.com/seng321-group8/SENG321-Project/pull/136), [#137](https://github.com/seng321-group8/SENG321-Project/pull/137), [#139](https://github.com/seng321-group8/SENG321-Project/pull/139), [#145](https://github.com/seng321-group8/SENG321-Project/pull/145), [#152](https://github.com/seng321-group8/SENG321-Project/pull/152) |
| Ebrar COMART | QA and Test Automation Engineer | [@ebrarcomart](https://github.com/ebrarcomart) | Backend unit tests, student advisor/appointments/advisor change screens | [#92](https://github.com/seng321-group8/SENG321-Project/issues/92), [#95](https://github.com/seng321-group8/SENG321-Project/issues/95) | [#135](https://github.com/seng321-group8/SENG321-Project/pull/135), [#140](https://github.com/seng321-group8/SENG321-Project/pull/140), [#144](https://github.com/seng321-group8/SENG321-Project/pull/144) |
| Yağız Efe DERE | DevOps and CI/CD Infrastructure Engineer | [@yagizder](https://github.com/yagizder) | Project skeleton, CI pipeline, student profile API, advisor change API, appointment e-mails, run and demo guide | [#84](https://github.com/seng321-group8/SENG321-Project/issues/84), [#85](https://github.com/seng321-group8/SENG321-Project/issues/85), [#88](https://github.com/seng321-group8/SENG321-Project/issues/88), [#91](https://github.com/seng321-group8/SENG321-Project/issues/91), [#130](https://github.com/seng321-group8/SENG321-Project/issues/130), [#131](https://github.com/seng321-group8/SENG321-Project/issues/131) | [#109](https://github.com/seng321-group8/SENG321-Project/pull/109), [#110](https://github.com/seng321-group8/SENG321-Project/pull/110), [#149](https://github.com/seng321-group8/SENG321-Project/pull/149), [#153](https://github.com/seng321-group8/SENG321-Project/pull/153), [#161](https://github.com/seng321-group8/SENG321-Project/pull/161), [#163](https://github.com/seng321-group8/SENG321-Project/pull/163) |
| Emine BARAN | Implementation and Integration Engineer | [@Eminebaran](https://github.com/Eminebaran) | Database models, advisor profile and office hours API, appointment API | [#86](https://github.com/seng321-group8/SENG321-Project/issues/86), [#90](https://github.com/seng321-group8/SENG321-Project/issues/90), [#128](https://github.com/seng321-group8/SENG321-Project/issues/128) | [#138](https://github.com/seng321-group8/SENG321-Project/pull/138), [#155](https://github.com/seng321-group8/SENG321-Project/pull/155), [#160](https://github.com/seng321-group8/SENG321-Project/pull/160) |

### Deliverables
| Deliverable | Where | Issues | Pull requests |
|---|---|---|---|
| Project skeleton: Django REST Framework, PostgreSQL, React, Docker Compose | [`backend/`](backend), [`frontend/`](frontend), [`docker-compose.yml`](docker-compose.yml) | [#84](https://github.com/seng321-group8/SENG321-Project/issues/84) | [#109](https://github.com/seng321-group8/SENG321-Project/pull/109) |
| GitHub Actions CI: backend tests and lint with a 50% coverage gate, frontend lint and build, Docker Compose check | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | [#85](https://github.com/seng321-group8/SENG321-Project/issues/85) | [#110](https://github.com/seng321-group8/SENG321-Project/pull/110), [#143](https://github.com/seng321-group8/SENG321-Project/pull/143) |
| MVP scope (D-30) and stories mapped to issues | [`docs/backlog.md`](docs/backlog.md), [`docs/decision.md`](docs/decision.md) | [#98](https://github.com/seng321-group8/SENG321-Project/issues/98) | [#139](https://github.com/seng321-group8/SENG321-Project/pull/139), [#141](https://github.com/seng321-group8/SENG321-Project/pull/141) |
| Database models and migrations | [`backend/career_advising/models.py`](backend/career_advising/models.py) | [#86](https://github.com/seng321-group8/SENG321-Project/issues/86) | [#138](https://github.com/seng321-group8/SENG321-Project/pull/138) |
| Registration, e-mail verification, login and roles | [`backend/career_advising/accounts/`](backend/career_advising/accounts) | [#87](https://github.com/seng321-group8/SENG321-Project/issues/87) | [#136](https://github.com/seng321-group8/SENG321-Project/pull/136) |
| Student profile and interest API | [`backend/career_advising/profile_api.py`](backend/career_advising/profile_api.py), [`backend/career_advising/student_api/`](backend/career_advising/student_api) | [#88](https://github.com/seng321-group8/SENG321-Project/issues/88) | [#149](https://github.com/seng321-group8/SENG321-Project/pull/149) |
| Weekly matching engine and match reasons | [`backend/career_advising/matching_service.py`](backend/career_advising/matching_service.py) | [#89](https://github.com/seng321-group8/SENG321-Project/issues/89) | [#137](https://github.com/seng321-group8/SENG321-Project/pull/137), [#152](https://github.com/seng321-group8/SENG321-Project/pull/152) |
| Administrator API (quotas, interests, advisor accounts, matching runs) | [`backend/career_advising/admin_api/`](backend/career_advising/admin_api) | [#129](https://github.com/seng321-group8/SENG321-Project/issues/129) | [#145](https://github.com/seng321-group8/SENG321-Project/pull/145) |
| Advisor profile, office hours and free slots API | [`backend/career_advising/advisor_api/`](backend/career_advising/advisor_api) | [#128](https://github.com/seng321-group8/SENG321-Project/issues/128) | [#155](https://github.com/seng321-group8/SENG321-Project/pull/155) |
| Appointment API (request, confirm, reject, cancel with the 30-minute lock, outcome, .ics) | [`backend/career_advising/appointment_api/`](backend/career_advising/appointment_api) | [#90](https://github.com/seng321-group8/SENG321-Project/issues/90) | [#160](https://github.com/seng321-group8/SENG321-Project/pull/160) |
| Advisor change request API | [`backend/career_advising/change_requests/`](backend/career_advising/change_requests) | [#91](https://github.com/seng321-group8/SENG321-Project/issues/91) | [#153](https://github.com/seng321-group8/SENG321-Project/pull/153) |
| Appointment e-mails with a calendar file | [`backend/career_advising/notifications.py`](backend/career_advising/notifications.py) | [#130](https://github.com/seng321-group8/SENG321-Project/issues/130) | [#163](https://github.com/seng321-group8/SENG321-Project/pull/163) |
| Backend unit tests (matching, validation, state transitions) | [`backend/career_advising/tests/`](backend/career_advising/tests) | [#92](https://github.com/seng321-group8/SENG321-Project/issues/92) | [#135](https://github.com/seng321-group8/SENG321-Project/pull/135), [#148](https://github.com/seng321-group8/SENG321-Project/pull/148) |
| React skeleton: routing, API client, layout | [`frontend/src/`](frontend/src) | [#93](https://github.com/seng321-group8/SENG321-Project/issues/93) | [#133](https://github.com/seng321-group8/SENG321-Project/pull/133), [#142](https://github.com/seng321-group8/SENG321-Project/pull/142), [#146](https://github.com/seng321-group8/SENG321-Project/pull/146) |
| Login, register and student profile screens | [`frontend/src/pages/`](frontend/src/pages) | [#94](https://github.com/seng321-group8/SENG321-Project/issues/94) | [#134](https://github.com/seng321-group8/SENG321-Project/pull/134), [#147](https://github.com/seng321-group8/SENG321-Project/pull/147) |
| My advisor, appointments and advisor change screens | [`frontend/src/pages/`](frontend/src/pages) | [#95](https://github.com/seng321-group8/SENG321-Project/issues/95) | [#140](https://github.com/seng321-group8/SENG321-Project/pull/140), [#144](https://github.com/seng321-group8/SENG321-Project/pull/144) |
| Advisor screens | [`frontend/src/pages/`](frontend/src/pages) | [#96](https://github.com/seng321-group8/SENG321-Project/issues/96) | [#150](https://github.com/seng321-group8/SENG321-Project/pull/150), [#151](https://github.com/seng321-group8/SENG321-Project/pull/151) |
| Administrator screens | [`frontend/src/pages/`](frontend/src/pages) | [#132](https://github.com/seng321-group8/SENG321-Project/issues/132) | [#157](https://github.com/seng321-group8/SENG321-Project/pull/157), [#165](https://github.com/seng321-group8/SENG321-Project/pull/165) |
| Seed data loader (24 advisors, demo accounts) and anonymized advisor introductions | [`seed_demo.py`](backend/career_advising/management/commands/seed_demo.py), [`docs/data/advisor-seed.json`](docs/data/advisor-seed.json) | [#97](https://github.com/seng321-group8/SENG321-Project/issues/97) | [#156](https://github.com/seng321-group8/SENG321-Project/pull/156), [#159](https://github.com/seng321-group8/SENG321-Project/pull/159), [#162](https://github.com/seng321-group8/SENG321-Project/pull/162) |
| Run and demo guide | [Run locally and demo](#run-locally-and-demo) | [#131](https://github.com/seng321-group8/SENG321-Project/issues/131) | [#161](https://github.com/seng321-group8/SENG321-Project/pull/161) |
| End-to-end test checklist and results (45 of 45 pass) | [`docs/e2e-checklist.md`](docs/e2e-checklist.md) | [#99](https://github.com/seng321-group8/SENG321-Project/issues/99) | [#158](https://github.com/seng321-group8/SENG321-Project/pull/158), [#164](https://github.com/seng321-group8/SENG321-Project/pull/164) |
| Submission, stand-ups, retrospective | [`README.md`](README.md), [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md), [`docs/standups.md`](docs/standups.md), [`docs/retrospective.md`](docs/retrospective.md) | [#100](https://github.com/seng321-group8/SENG321-Project/issues/100) | this pull request |

### Test and CI results
- CI pipeline: [GitHub Actions](https://github.com/seng321-group8/SENG321-Project/actions/workflows/ci.yml) — three checks on every pull request: backend tests and lint, frontend lint and build, Docker Compose configuration.
- Last run on `develop` before the release: [run 49168505120](https://github.com/seng321-group8/SENG321-Project/actions/runs/49168505120) — 282 backend tests pass, total coverage **96.30%** (gate: 50%).
- Coverage report: the `backend-coverage` artifact (`coverage.xml`) of every CI run (see the run page above).
- End-to-end test report: [`docs/e2e-checklist.md`](docs/e2e-checklist.md) — 45 of 45 items pass (run on December 12–14, 2026).

### Evidence
- Release: [sprint-3](https://github.com/seng321-group8/SENG321-Project/releases/tag/sprint-3)
- Milestone: [Sprint 3](https://github.com/seng321-group8/SENG321-Project/milestone/2?closed=1)
- Individual contributions: [CONTRIBUTIONS.md](CONTRIBUTIONS.md)
- Project board: [GitHub Project](https://github.com/orgs/seng321-group8/projects/4)
- Issues: [GitHub Issues](https://github.com/seng321-group8/SENG321-Project/issues)
- Pull requests: [GitHub Pull Requests](https://github.com/seng321-group8/SENG321-Project/pulls?q=is%3Apr)
- Commits: [GitHub Commits](https://github.com/seng321-group8/SENG321-Project/commits/develop/)

## Final Submission

Team: Group 8
Project: Career Advisor Matching and Appointment System
Repository: https://github.com/seng321-group8/SENG321-Project
Release tag: [v1.0.0](https://github.com/seng321-group8/SENG321-Project/releases/tag/v1.0.0)

The final release completes all 26 user stories (US-01 – US-26) and the 40 functional requirements, including the parts that were outside the Sprint 3 MVP: Google Calendar and Meet links (US-21), the manual meeting link (US-22) and CV upload and download (US-23, US-24). It adds the four items required for the final submission: a one-command Docker setup, automated integration and end-to-end test reports, a SonarCloud static analysis and technical debt report, and the material for the live demonstration and architectural defense.

### Run the product
From a clean clone, one command starts the database, the API and the web app with the demo data:

```bash
SEED_DEMO=true docker compose up --build
```

On Windows PowerShell use `$env:SEED_DEMO='true'; docker compose up --build`. Then open <http://localhost:5173/login> and log in as `admin.demo@ankarabilim.edu.tr` with the password `DemoPass123`. The demo accounts, a short demo script, backup and restore and troubleshooting are in [Run locally and demo](#run-locally-and-demo). The setup was tested on Windows and macOS. There is no hosted deployment; the product runs locally with Docker.

### Team members
| Name | Role | GitHub | Final work | Issues | Pull requests |
|---|---|---|---|---|---|
| Aybüke BALÇIK | Product Owner and Requirements Engineer | [@aybuke9](https://github.com/aybuke9) | Playwright end-to-end tests and report, final requirements, backlog and traceability, macOS test of the Docker setup | [#173](https://github.com/seng321-group8/SENG321-Project/issues/173), [#178](https://github.com/seng321-group8/SENG321-Project/issues/178) | [#181](https://github.com/seng321-group8/SENG321-Project/pull/181), [#187](https://github.com/seng321-group8/SENG321-Project/pull/187) |
| Şevval Nil UÇAR | Scrum Master and Agile Process Coach | [@niluccr](https://github.com/niluccr) | Final issue plan and milestone, final Figma screens, submission and v1.0.0 release | [#179](https://github.com/seng321-group8/SENG321-Project/issues/179), [#180](https://github.com/seng321-group8/SENG321-Project/issues/180) | [#183](https://github.com/seng321-group8/SENG321-Project/pull/183), this pull request |
| Fatima Zehra ÖKTEM | Lead Software Architect and Technical Lead | [@fatimazhroktem](https://github.com/fatimazhroktem) | Google Calendar connection and Meet links, architecture update | [#170](https://github.com/seng321-group8/SENG321-Project/issues/170), [#171](https://github.com/seng321-group8/SENG321-Project/issues/171) | [#184](https://github.com/seng321-group8/SENG321-Project/pull/184), [#188](https://github.com/seng321-group8/SENG321-Project/pull/188) |
| Ebrar COMART | QA and Test Automation Engineer | [@ebrarcomart](https://github.com/ebrarcomart) | API integration tests on PostgreSQL and report, SonarCloud findings resolved | [#172](https://github.com/seng321-group8/SENG321-Project/issues/172), [#175](https://github.com/seng321-group8/SENG321-Project/issues/175) | [#182](https://github.com/seng321-group8/SENG321-Project/pull/182), [#192](https://github.com/seng321-group8/SENG321-Project/pull/192) |
| Yağız Efe DERE | DevOps and CI/CD Infrastructure Engineer | [@yagizder](https://github.com/yagizder) | Final Docker setup, API gaps from the E2E notes, SonarCloud analysis and technical debt report | [#174](https://github.com/seng321-group8/SENG321-Project/issues/174), [#176](https://github.com/seng321-group8/SENG321-Project/issues/176), [#177](https://github.com/seng321-group8/SENG321-Project/issues/177) | [#189](https://github.com/seng321-group8/SENG321-Project/pull/189), [#190](https://github.com/seng321-group8/SENG321-Project/pull/190), [#191](https://github.com/seng321-group8/SENG321-Project/pull/191), [#193](https://github.com/seng321-group8/SENG321-Project/pull/193) |
| Emine BARAN | Implementation and Integration Engineer | [@Eminebaran](https://github.com/Eminebaran) | Manual meeting link, CV upload and download | [#168](https://github.com/seng321-group8/SENG321-Project/issues/168), [#169](https://github.com/seng321-group8/SENG321-Project/issues/169) | [#185](https://github.com/seng321-group8/SENG321-Project/pull/185), [#186](https://github.com/seng321-group8/SENG321-Project/pull/186) |

### Deliverables
| Deliverable | Where | Issues | Pull requests |
|---|---|---|---|
| One-command Docker setup with automatic demo data, health checks, backup and restore | [`docker-compose.yml`](docker-compose.yml), [Run locally and demo](#run-locally-and-demo) | [#176](https://github.com/seng321-group8/SENG321-Project/issues/176) | [#190](https://github.com/seng321-group8/SENG321-Project/pull/190) |
| Automated API integration tests on PostgreSQL and report | [`docs/testing/integration-report.md`](docs/testing/integration-report.md), [`.github/workflows/integration.yml`](.github/workflows/integration.yml) | [#172](https://github.com/seng321-group8/SENG321-Project/issues/172) | [#182](https://github.com/seng321-group8/SENG321-Project/pull/182) |
| Automated end-to-end tests with Playwright and report | [`docs/testing/e2e-report.md`](docs/testing/e2e-report.md), [`e2e/`](e2e), [`.github/workflows/e2e.yml`](.github/workflows/e2e.yml) | [#173](https://github.com/seng321-group8/SENG321-Project/issues/173) | [#181](https://github.com/seng321-group8/SENG321-Project/pull/181) |
| SonarCloud static analysis and technical debt report | [`docs/quality/sonarqube-report.md`](docs/quality/sonarqube-report.md), [`.github/workflows/sonar.yml`](.github/workflows/sonar.yml) | [#174](https://github.com/seng321-group8/SENG321-Project/issues/174), [#175](https://github.com/seng321-group8/SENG321-Project/issues/175) | [#191](https://github.com/seng321-group8/SENG321-Project/pull/191), [#192](https://github.com/seng321-group8/SENG321-Project/pull/192), [#193](https://github.com/seng321-group8/SENG321-Project/pull/193) |
| Google Calendar connection and Meet links (US-21) | [`backend/career_advising/google_calendar/`](backend/career_advising/google_calendar) | [#170](https://github.com/seng321-group8/SENG321-Project/issues/170) | [#184](https://github.com/seng321-group8/SENG321-Project/pull/184) |
| Manual meeting link (US-22) | [`backend/career_advising/appointment_api/`](backend/career_advising/appointment_api), [`AdvisorRequestsPage.jsx`](frontend/src/pages/AdvisorRequestsPage.jsx) | [#169](https://github.com/seng321-group8/SENG321-Project/issues/169) | [#185](https://github.com/seng321-group8/SENG321-Project/pull/185) |
| CV upload and download (US-23, US-24) | [`backend/career_advising/cv_api/`](backend/career_advising/cv_api) | [#168](https://github.com/seng321-group8/SENG321-Project/issues/168) | [#186](https://github.com/seng321-group8/SENG321-Project/pull/186) |
| API gaps from the E2E notes | [`openapi.yaml`](openapi.yaml) | [#177](https://github.com/seng321-group8/SENG321-Project/issues/177) | [#189](https://github.com/seng321-group8/SENG321-Project/pull/189) |
| Architecture updated to the implemented system | [`docs/architecture/`](docs/architecture) | [#171](https://github.com/seng321-group8/SENG321-Project/issues/171) | [#188](https://github.com/seng321-group8/SENG321-Project/pull/188) |
| Final requirements, backlog delivery status and traceability (all 40 FRs and 26 stories) | [`docs/traceability.md`](docs/traceability.md), [`docs/backlog.md`](docs/backlog.md), [`docs/proposal.md`](docs/proposal.md) | [#178](https://github.com/seng321-group8/SENG321-Project/issues/178) | [#187](https://github.com/seng321-group8/SENG321-Project/pull/187) |
| Final Figma screens with all states and R-5 identifiers | [`docs/ux/`](docs/ux) | [#179](https://github.com/seng321-group8/SENG321-Project/issues/179) | [#183](https://github.com/seng321-group8/SENG321-Project/pull/183) |
| Submission, contributions, stand-ups, retrospective and release | [`README.md`](README.md), [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md), [`docs/standups.md`](docs/standups.md), [`docs/retrospective.md`](docs/retrospective.md) | [#180](https://github.com/seng321-group8/SENG321-Project/issues/180) | this pull request |

### Test and quality results
- Every pull request runs seven checks: backend tests and lint, frontend lint and build, Docker Compose configuration, API integration tests on PostgreSQL, end-to-end tests with Playwright, and the SonarCloud analysis with its quality gate.
- Backend unit and API tests: 360 pass (1 skipped on SQLite), backend coverage **95.49%** (gate: 50%). See the [CI workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/ci.yml?query=branch%3Adevelop) and the `backend-coverage` artifact.
- Integration tests: 8 of 8 pass on PostgreSQL. [Report](docs/testing/integration-report.md) · [Integration workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/integration.yml?query=branch%3Adevelop) (artifact `integration-report`).
- End-to-end tests: 15 of 15 pass in Chromium. [Report](docs/testing/e2e-report.md) · [E2E workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/e2e.yml?query=branch%3Adevelop) (artifact `playwright-report`). The manual checklist is in [`docs/e2e-checklist.md`](docs/e2e-checklist.md).
- SonarCloud: quality gate passed; findings went from 20 to 0 and maintainability debt from 32 minutes to 0 after #175. [Report](docs/quality/sonarqube-report.md) · [Dashboard](https://sonarcloud.io/project/overview?id=seng321-group8_SENG321-Project).

### Architecture
- [C4 model](docs/architecture/c4.md), [deployment view](docs/architecture/deployment.md), [class diagram](docs/architecture/class-diagram.md)
- Sequence diagrams: [registration and matching](docs/architecture/sequence-auth-matching.md), [appointment and advisor change](docs/architecture/appointment-change.md)
- [OpenAPI contract](openapi.yaml) and [decision log](docs/decision.md)

### Evidence
- Release: [v1.0.0](https://github.com/seng321-group8/SENG321-Project/releases/tag/v1.0.0)
- Milestone: [Final](https://github.com/seng321-group8/SENG321-Project/milestone/3?closed=1)
- Individual contributions: [CONTRIBUTIONS.md](CONTRIBUTIONS.md)
- Project board: [GitHub Project](https://github.com/orgs/seng321-group8/projects/4)
- Issues: [GitHub Issues](https://github.com/seng321-group8/SENG321-Project/issues)
- Pull requests: [GitHub Pull Requests](https://github.com/seng321-group8/SENG321-Project/pulls?q=is%3Apr)
- Commits: [GitHub Commits](https://github.com/seng321-group8/SENG321-Project/commits/develop/)
