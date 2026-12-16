# Automated End-to-End Test Report

Issue: #173 · Tool: [Playwright](https://playwright.dev/) (Chromium) · Tests: [`e2e/tests/`](../../e2e/tests) · Workflow: [`.github/workflows/e2e.yml`](../../.github/workflows/e2e.yml)

The automated tests run the main journeys of the [manual E2E checklist](../e2e-checklist.md) in a real browser against the running system (React web app, Django REST API, PostgreSQL) with the demo data of `seed_demo`.

## How the tests run

**In CI** (every pull request and push to `develop` and `main`): the workflow starts the system with `docker compose up -d --build --wait`, installs Playwright and runs the tests. The HTML report, the JUnit file and the traces of failed tests are uploaded as the `playwright-report` artifact of the run: [E2E workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/e2e.yml).

**Locally:**

```
docker compose up -d --build --wait
cd e2e
npm ci
npx playwright install chromium
npx playwright test          # npx playwright show-report opens the HTML report
```

Before the tests, [`global-setup.js`](../../e2e/global-setup.js) loads the demo data, removes appointments and change requests that an earlier run created for the test accounts, runs the matching once and adds three test students (`s230000096` – `s230000098`) with the same advisor as `s230000001`. Data that cannot be created through the user interface at a given time (an appointment that starts in 20 minutes, a meeting that has already ended) is created through the Django shell (`docker compose exec api python manage.py shell`). The tests share one database, so they run one after another.

## Test cases

| # | File | Test | Checklist items |
|---|---|---|---|
| 1 | `01-access.spec.js` | Student cannot open an administrator page (403 page) | E2E-10 |
| 2 | `01-access.spec.js` | Each role reaches its own start page after login | — |
| 3 | `02-student.spec.js` | Student saves the profile | E2E-11 |
| 4 | `02-student.spec.js` | Student sees the matched advisor and "Why you were matched" | E2E-18 |
| 5 | `02-student.spec.js` | Student requests an in-person appointment (REQUESTED); "Submit Request" is then locked with "You already have an active appointment." | E2E-25, E2E-26 |
| 6 | `02-student.spec.js` | Student cancels: empty reason shows an error; with a reason the appointment shows "Cancelled by student: …" | E2E-31, E2E-32 |
| 7 | `03-advisor.spec.js` | Advisor approves a request; the student sees CONFIRMED and downloads the `.ics` file | E2E-29 |
| 8 | `03-advisor.spec.js` | Advisor rejects: empty reason shows an error; with a reason the request shows "Rejected: …" | E2E-30 |
| 9 | `03-advisor.spec.js` | Advisor marks a meeting that has ended as Completed ("Marked as completed.") | E2E-35 |
| 10 | `03-advisor.spec.js` | Completed and No-Show are disabled before the meeting | E2E-34 |
| 11 | `04-admin.spec.js` | Administrator runs matching now; the run appears in Recent Runs | E2E-17 |
| 12 | `04-admin.spec.js` | Administrator raises an advisor quota; the new value is shown | E2E-20 |
| 13 | `04-admin.spec.js` | Administrator approves an advisor change request; the student gets a different advisor | E2E-40 |
| 14 | `05-rules.spec.js` | Two students request the same slot in parallel: one 201, one 409 `SLOT_ALREADY_BOOKED` | E2E-28 |
| 15 | `05-rules.spec.js` | Appointment starting in 20 minutes: "Cancel locked" is disabled for the student and the advisor; the API returns 409 `CANCELLATION_WINDOW_CLOSED` | E2E-33 |

The other checklist items (registration and e-mail verification, field validation, office hour rules, interests, advisor accounts, phone layout, e-mail contents) stay manual in [`e2e-checklist.md`](../e2e-checklist.md); most of them are also covered by the backend unit and API tests.

## Results

| Date | Build | Environment | Result |
|---|---|---|---|
| 2026-12-16 | `develop` at `3e358c7` + this pull request | PostgreSQL 16, Django development server, Vite, Chromium | **15 of 15 passed** (about 40 s); a second run on the same database also passed 15 of 15 |

CI results of later runs: [E2E workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/e2e.yml) (artifact `playwright-report`).

## Defects found

| Defect | Fix |
|---|---|
| Running `seed_demo` a second time failed with `ProtectedError` when appointments existed, because it deleted and recreated every office hour. | Fixed in this pull request: `seed_demo` keeps the office hours that appointments point to and only adds the missing ones (`test_running_again_keeps_office_hours_that_have_appointments`). |
