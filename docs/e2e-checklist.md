# End-to-End Test Checklist (Sprint 3 MVP)

Issue: #99 · Scope: Sprint 3 MVP stories US-01 – US-20, US-25, US-26 (D-30) · Test IDs: [`test-scenario-matrix.md`](test-scenario-matrix.md)

The checklist is run by hand on the running system before each release. The main journeys are also automated with Playwright: see the [automated E2E test report](testing/e2e-report.md) for the tests and the checklist items they cover. Every item gets a result (**Pass** or **Fail**) and the date it was run. Every failed item gets an issue, linked in the last column.

## Setup

1. Start the system from the repository root: `docker-compose up --build`
2. Load the demo data: `docker-compose exec api python manage.py seed_demo` (24 advisors ADV-01 – ADV-24, 44 interests, 1 administrator, 6 waiting students; password `DemoPass123`)
3. Open <http://localhost:5173>
4. E-mails are printed to the API log in development: `docker-compose logs api` (verification link, appointment e-mails)

| Account | E-mail |
|---|---|
| Administrator | `admin.demo@ankarabilim.edu.tr` |
| Advisor (example) | `advisor.adv01@ankarabilim.edu.tr` |
| Student (example) | `s230000001@ankarabilim.edu.tr` |
| New student (registers in E2E-01) | `s230000099@ankarabilim.edu.tr` |

Run date: 2026-12-12 · Run by: Aybüke Balçık (API calls + browser run with the demo data) · Build: `develop` at `7a9b7d9` with the open PRs #153 (change requests), #97 (seed loader) and #132 (administrator screens) applied

Re-run on 2026-12-13 for E2E-25 – E2E-35 and E2E-40 after #90 was merged · Build: `develop` at `4a6f3c9` (PostgreSQL, browser run with the demo data)

Re-run on 2026-12-14 for E2E-25 – E2E-32 after #130 was merged · Build: `develop` at `af10c16` (PostgreSQL, browser run with the demo data)

## 1. Registration and login (US-01 – US-03)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-01 | Register with `s230000099@ankarabilim.edu.tr`, name, password of 8+ characters | "Check your e-mail" message; verification link in the API log | T-EV-01 | Pass | 2026-12-12 | |
| E2E-02 | Register with `s230000099@gmail.com` | Error: only ankarabilim.edu.tr addresses | T-EV-02 | Pass | 2026-12-12 | |
| E2E-03 | Register with 8 digits (`s23000009@…`) and 10 digits (`s2300000999@…`) | Error for both: s + 9 digits | T-EV-03 | Pass | 2026-12-12 | |
| E2E-04 | Register with `ayse.yilmaz@ankarabilim.edu.tr` | Error: advisor accounts are created by the administrator | T-EV-04 | Pass | 2026-12-12 | |
| E2E-05 | Register again with the address from E2E-01 | Error: already registered (409) | T-EV-05 | Pass | 2026-12-12 | |
| E2E-06 | Log in with the E2E-01 account before verifying | Error: verify your e-mail first (403) | T-EV-09 | Pass | 2026-12-12 | |
| E2E-07 | Open the verification link from the log, then log in | "Verified"; login opens the student pages | T-EV-06 | Pass | 2026-12-12 | |
| E2E-08 | Open the same verification link again | Error: link already used | T-EV-07 | Pass | 2026-12-12 | |
| E2E-09 | Log in with a wrong password | Error: invalid e-mail or password (401) | T-EV-10 | Pass | 2026-12-12 | |
| E2E-10 | As a student, open `/admin/matching` in the address bar | 403 page, no admin data | T-AA-06 | Pass | 2026-12-12 | |

## 2. Student profile (US-06)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-11 | E2E-01 student: year 3, Software Engineering, GPA 3.20, 2 interests → Save | Saved; My Advisor shows "Waiting for Advisor Match" with the next Sunday 22:00 | T-SP-01 | Pass | 2026-12-12 | |
| E2E-12 | GPA 0.00, then 4.00 → Save | Both saved | T-SP-02 | Pass | 2026-12-12 | |
| E2E-13 | GPA 4.01 | Error under GPA, not saved | T-SP-03 | Pass | 2026-12-12 | |
| E2E-14 | Try to add a 6th interest | "+ Add Interest" disappears after 5 | T-SP-05, T-SP-06 | Pass | 2026-12-12 | |
| E2E-15 | Remove all interests → Save | Error: at least 1 interest | T-SP-06 | Pass | 2026-12-12 | |

## 3. Matching (US-08 – US-13)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-16 | Administrator → Quotas & Matching | Waiting students listed (6 demo students + E2E-01) | T-AM-13 | Pass | 2026-12-12 | |
| E2E-17 | Click **Run Matching Now** | Run appears in Recent Runs as COMPLETED; waiting list is empty or shorter | T-AM-11 | Pass | 2026-12-12 | |
| E2E-18 | Log in as `s230000001` → My Advisor | Advisor card and "Why you were matched" (shared interests, department, year) | T-AM-12 | Pass | 2026-12-12 | |
| E2E-19 | Administrator: set an advisor's quota below its student count | Error: quota cannot be lower than the current students (409) | T-AA-05 | Pass | 2026-12-12 | |
| E2E-20 | Administrator: raise a quota by 1 → Save Quota | New value shown as students / quota | T-AA-05 | Pass | 2026-12-12 | |
| E2E-21 | Advisor of `s230000001` → Advisees | The student is listed with year, GPA and interests; other advisors' students are not | T-AP-14, T-PR-01 | Pass | 2026-12-12 | |

## 4. Office hours and appointments (US-14 – US-16)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-22 | Advisor → Profile → add Tuesday 10:00–11:00 | Office hour listed | T-AP-01 | Pass | 2026-12-12 | |
| E2E-23 | Add Tuesday 10:15–11:00 | Error: times on the hour or half hour | T-AP-01 | Pass | 2026-12-12 | |
| E2E-24 | Add Tuesday 10:30–11:30 (overlaps E2E-22) | Error: overlapping office hour (409) | T-AP-01 | Pass | 2026-12-12 | |
| E2E-25 | Student → Appointments → choose a slot, In-person → Submit Request | Appointment REQUESTED; advisor e-mail in the log | T-AP-02 | Pass | 2026-12-14 | |
| E2E-26 | Same student, check the request form | "Submit Request" is grey and locked: "You already have an active appointment." | T-AP-05 | Pass | 2026-12-13 | |
| E2E-27 | Advisor that does not offer online: is "Online" selectable? | Online button disabled | T-AP-07 | Pass | 2026-12-13 | |
| E2E-28 | Two students request the same slot at the same time (two browsers) | One succeeds, the other gets "slot unavailable" (409) | T-AP-04 | Pass | 2026-12-13 | |
| E2E-29 | Advisor → Requests → **Approve** | CONFIRMED; student e-mail with `.ics`; student sees "Add to calendar (.ics)" | T-AP-08 | Pass | 2026-12-14 | |
| E2E-30 | Another request → **Reject** without a reason, then with a reason | First: error; second: REJECTED, student e-mailed, slot free again | T-AP-09 | Pass | 2026-12-14 | |

## 5. Cancellation and outcome (US-17, US-18)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-31 | Student cancels a CONFIRMED appointment that starts in 2+ hours, empty reason | Error: reason required | T-AP-12 | Pass | 2026-12-13 | |
| E2E-32 | Same, with a reason | CANCELLED, "Cancelled by student"; advisor e-mailed; slot free | T-AP-10 | Pass | 2026-12-14 | |
| E2E-33 | Appointment that starts in less than 30 minutes (student and advisor view) | "Cancel locked (< 30 mins)" button, disabled | T-AP-11 | Pass | 2026-12-13 | |
| E2E-34 | Advisor: Completed / No-Show before the meeting ends | Buttons grey and disabled | T-AP-13 | Pass | 2026-12-13 | |
| E2E-35 | Advisor: after the meeting ends → **Completed** | COMPLETED; moves to Past Appointments | T-AP-13 | Pass | 2026-12-13 | |

## 6. Advisor change (US-19, US-20, US-25, US-26)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-36 | Student → Advisor Change → reason, 19-character explanation | Error: at least 20 characters | T-CR-02 | Pass | 2026-12-12 | |
| E2E-37 | Reason "Field mismatch", 20+ characters → Submit | "Request pending" (grey) and "Pending Admin Review" box | T-CR-01 | Pass | 2026-12-12 | |
| E2E-38 | Try to send a second request | Form locked; only one pending request | T-CR-03 | Pass | 2026-12-12 | |
| E2E-39 | Administrator → Change Requests → **Reject** with an empty note | Error: a rejection needs a note | T-CR-06 | Pass | 2026-12-12 | |
| E2E-40 | Another request → **Approve** | Student has a new advisor (not the old one); future appointments with the old advisor are CANCELLED (D-21) | T-CR-04 | Pass | 2026-12-13 | |

## 7. Administrator lists (US-04, US-05)

| ID | Steps | Expected result | Test ID | Result | Date | Issue |
|---|---|---|---|---|---|---|
| E2E-41 | Interests → add "Test Interest", rename it, deactivate it | Each change shown; inactive interest not offered on the student profile | T-AA-01, T-AA-03 | Pass | 2026-12-12 | |
| E2E-42 | Add an interest that already exists (other letter case) | Error: name exists (409) | T-AA-02 | Pass | 2026-12-12 | |
| E2E-43 | Accounts → + Add Advisor with `mehmet.oz@ankarabilim.edu.tr` | Account created; verification e-mail in the log | T-AA-04 | Pass | 2026-12-12 | |
| E2E-44 | Same with `mehmet@gmail.com` | Error: first.last@ankarabilim.edu.tr | T-AA-04 | Pass | 2026-12-12 | |

## 8. Phone layout

| ID | Steps | Expected result | Result | Date | Issue |
|---|---|---|---|---|---|
| E2E-45 | Browser developer tools → iPhone 14 Pro size; open every page of each role | Menu (☰) works; no horizontal scrolling; forms usable | Pass | 2026-12-12 | |

## Summary

| Total | Pass | Fail | Issues opened |
|---|---|---|---|
| 45 | 45 | 0 | none |

## Notes from the 12, 13 and 14 December runs

- **12 December:** E2E-25 – E2E-35 failed because the appointment API (#90) was not implemented yet (`GET/POST /appointments` returned 404).
- **13 December (after #90 was merged):** the appointment flow works in the browser: request, one active appointment, in-person only advisors, double booking (409), approve, reject with a reason, cancel with a reason, the 30-minute cancel lock, Completed / No-Show, the `.ics` download, and cancelling old appointments when an advisor change is approved (E2E-40).
- **13 December:** E2E-25, E2E-29, E2E-30 and E2E-32 failed only because appointment e-mails were not sent yet (#130).
- **14 December (after #130 was merged):** all four pass. The API log shows the request e-mail to the advisor, the confirmation to both parties with a calendar invitation, the rejection to the student, and the cancellation to both parties with a calendar cancel file. All 45 items pass.
- **Change requests (admin screen):** the student's name shows as "Student" because `AdvisorChangeRequest` in `openapi.yaml` has no `studentName` field (only `studentId`). The request, decision and re-matching work.
- **Advisor accounts:** the "Active / Verification pending" status from Figma is not shown because the `Advisor` schema has no status field.
- **Results per item:**

| ID | Observed |
|---|---|
| E2E-01 | 201, link in log: True |
| E2E-02 | 400 EMAIL_DOMAIN_NOT_ALLOWED |
| E2E-03 | 400 STUDENT_EMAIL_FORMAT_INVALID / 400 |
| E2E-04 | 400 ADVISOR_SELF_REGISTRATION_NOT_ALLOWED |
| E2E-05 | 409 EMAIL_ALREADY_REGISTERED |
| E2E-06 | 403 EMAIL_NOT_VERIFIED |
| E2E-07 | verify 200, login 200 |
| E2E-08 | 409 EMAIL_ALREADY_VERIFIED |
| E2E-09 | 401 UNAUTHORIZED |
| E2E-10 | API 403; screen shows 'Access denied (403)' |
| E2E-11 | save 200, my advisor 404 NOT_MATCHED_YET |
| E2E-12 | 200/200 |
| E2E-13 | 400 VALIDATION_ERROR |
| E2E-14 | API rejects 6 interests (400); '+ Add Interest' hidden after 5 in the profile screen |
| E2E-15 | 400 VALIDATION_ERROR |
| E2E-16 | 7 waiting |
| E2E-17 | 202, run COMPLETED, waiting after 0 |
| E2E-18 | 200 reasons ok |
| E2E-19 | 409 QUOTA_BELOW_STUDENT_COUNT (advisor with 3 students, quota set to 2) |
| E2E-20 | 200 |
| E2E-21 | 1 students listed |
| E2E-22 | 201 |
| E2E-23 | 400 VALIDATION_ERROR |
| E2E-24 | 409 OFFICE_HOUR_OVERLAP |
| E2E-25 | Browser: REQUESTED shown in My Appointments; API log: "New appointment request" e-mail to the advisor |
| E2E-26 | "Submit Request" disabled; "You already have an active appointment." shown |
| E2E-27 | Advisor ADV-01 (offersOnline=false): Online button disabled; "Your advisor offers in-person meetings only." |
| E2E-28 | Two students, same slot, two parallel requests: 201 REQUESTED and 409 SLOT_ALREADY_BOOKED |
| E2E-29 | Approve → CONFIRMED; student sees "Add to calendar (.ics)" and the file downloads (BEGIN:VCALENDAR); API log: "Appointment confirmed" e-mail with a text/calendar attachment to the student and the advisor |
| E2E-30 | Empty reason: "Please write at least 5 characters."; with a reason: REJECTED, reason shown to the student, slot free again; API log: "Appointment request rejected" e-mail to the student |
| E2E-31 | Empty reason: "Please write at least 5 characters." |
| E2E-32 | CANCELLED, "Cancelled by student: …"; slot free again; API log: "Appointment cancelled" e-mail with a calendar cancel file to the advisor and the student |
| E2E-33 | Appointment starting in 20 minutes: "Cancel locked" disabled on the student and the advisor screen |
| E2E-34 | Future CONFIRMED appointment: Completed and No-Show disabled |
| E2E-35 | After the end time: Completed enabled → "Marked as completed.", moved to Past Appointments as COMPLETED |
| E2E-36 | 400 VALIDATION_ERROR |
| E2E-37 | 201 |
| E2E-38 | 409 PENDING_REQUEST_EXISTS |
| E2E-39 | 400 VALIDATION_ERROR |
| E2E-40 | Approved -> outcome reassigned, new advisor differs from the old one. 13 Dec: the student's REQUESTED appointment with the old advisor became CANCELLED |
| E2E-41 | 201/200/200, hidden from students True |
| E2E-42 | 409 INTEREST_ALREADY_EXISTS |
| E2E-43 | 201 |
| E2E-44 | 400 EMAIL_DOMAIN_NOT_ALLOWED |
| E2E-45 | 393 px wide: no horizontal scroll on 7 admin and student pages |
