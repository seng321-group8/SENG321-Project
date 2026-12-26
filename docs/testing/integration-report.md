# API Integration Test Report

Issue: #172 · Tests: [`backend/career_advising/tests/integration/`](../../backend/career_advising/tests/integration) · Workflow: [`.github/workflows/integration.yml`](../../.github/workflows/integration.yml)

The integration tests run complete user flows through the HTTP API (`/api/v1`), the Django services, a real PostgreSQL database and the e-mail backend. Unlike the unit tests, every request is committed like in the running system (`TransactionTestCase`), so work that runs after the commit really happens: e-mails with calendar files and the matching run. Each test starts from the demo data of `seed_demo`.

## How the tests run

**In CI** (every pull request and push to `develop` and `main`): the workflow starts a PostgreSQL 17 service container and runs the tests. The JUnit file and the HTML report are uploaded as the `integration-report` artifact of the run: [Integration workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/integration.yml).

**Locally** (with the database of `docker compose up`):

```
cd backend
POSTGRES_HOST=localhost pytest career_advising/tests/integration -v
```

Without `POSTGRES_HOST` the tests use SQLite; the parallel booking test is then skipped because SQLite does not allow parallel writers. The tests also run in the normal CI job (`ci.yml`) on SQLite.

## Test cases

| # | Test | Flow and checks | Requirements |
|---|---|---|---|
| IT-01 | `test_register_verify_and_log_in` | Register with the school e-mail (201) → login before verification is refused (403 `EMAIL_NOT_VERIFIED`) → the verification e-mail contains the link → verify (200) → the same link again (409) → login works; the new student has no advisor yet (404) | FR-01 – FR-05, FR-32 |
| IT-02 | `test_roles_are_enforced` | Administrator endpoint: no token 401, student 403, administrator 200 | FR-06 |
| IT-03 | `test_profile_matching_and_my_advisor` | Student saves year, department, GPA and interests → waits (404) → administrator runs matching (202, run COMPLETED, no waiting students) → the student sees the advisor and the match reasons → the advisor lists the student | FR-11, FR-14 – FR-18 |
| IT-04 | `test_request_confirm_calendar_and_cancel` | Request in the advisor's free slot (201 REQUESTED, e-mail to the advisor) → advisor confirms (CONFIRMED, e-mails to both) → `.ics` download → the slot is no longer free → cancel without a reason (400) → cancel with a reason (CANCELLED, e-mails) → the slot is free again | FR-24 – FR-28, FR-31 – FR-33 |
| IT-05 | `test_one_active_appointment_and_reject_with_reason` | A second request while one is active (409) → reject without a reason (400) → reject with a reason (REJECTED) → the student can request again | FR-26, FR-27 |
| IT-06 | `test_cancellation_locked_within_30_minutes` | Cancelling a confirmed appointment that starts in 20 minutes: 409 `CANCELLATION_WINDOW_CLOSED` | FR-29 |
| IT-07 | `test_parallel_requests_for_the_same_slot` | Two students send a request for the same slot at the same time (two threads, two database connections): one 201, one 409 `SLOT_ALREADY_BOOKED`; exactly one appointment is stored (PostgreSQL only) | FR-26 |
| IT-08 | `test_approved_change_cancels_future_appointments` | Student with a future appointment requests an advisor change (201) → a second request is refused (409) → administrator approves → the student has a different advisor and the appointment with the old advisor is CANCELLED | FR-37, FR-38, D-21 |

## Results

| Date | Build | Database | Result |
|---|---|---|---|
| 2026-12-16 | `develop` at `3e358c7` + this pull request | PostgreSQL 16 | **8 of 8 passed** (about 5 s), repeated three times with the same result |
| 2026-12-16 | `develop` at `3e358c7` + this pull request | SQLite | 7 passed, 1 skipped (IT-07 needs PostgreSQL) |

The whole backend suite (unit and integration tests) passes with 289 tests; coverage stays at 96%.

CI results of later runs: [Integration workflow runs](https://github.com/seng321-group8/SENG321-Project/actions/workflows/integration.yml) (artifact `integration-report`).

## Defects found

No defects were found by the integration tests.
