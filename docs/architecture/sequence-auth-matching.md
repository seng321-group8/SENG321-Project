# Sequence Diagrams: Registration, Login and Matching

| Item | Value |
|---|---|
| Project | Career Advisor Matching and Appointment System (SENG 321, Team 8) |
| Sprint | Sprint 2, updated to the implemented system in the final phase |
| Issues | #67, #171 |
| Owner | Yağız (DevOps and CI/CD Infrastructure Engineer) |
| Reviewers | Ebrar and Fatima |
| Consulted | Fatima for matching |
| Sources | `docs/srs.md`, `openapi.yaml`, D-14, D-19 and D-20; checked against `accounts/services.py`, `matching_service.py` and `management/commands/run_weekly_matching.py` in #171 |

These diagrams use the operation names and terms of the OpenAPI contract. Authentication and profile requests pass through the Django REST API; weekly matching is an internal batch and never runs as a side effect of saving a profile.

## 1. Student registration and e-mail verification

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant Web as React Web App
    participant API as Django REST API
    participant DB as PostgreSQL
    participant Mail as E-mail Service

    Student->>Web: Enter full name, s + 9-digit e-mail and password
    Web->>API: registerStudent(email, password, fullName)
    API->>API: Normalize e-mail, validate ^s[0-9]{9}@ankarabilim.edu.tr$, password and name
    API->>DB: Check normalized e-mail uniqueness

    alt Invalid address, weak password or duplicate e-mail
        API-->>Web: 400 VALIDATION_ERROR or 409 EMAIL_ALREADY_REGISTERED
        Web-->>Student: Show field-level error
    else Valid new student
        API->>DB: Create STUDENT user with hashed password and email_verified = false
        DB-->>API: Committed
        API->>Mail: After the commit, send link with a signed token (valid 24 hours)
        Mail-->>Student: Verification e-mail
        API-->>Web: 201 e-mail and verificationRequired
        Web-->>Student: Ask the student to verify e-mail

        Student->>Web: Open verification link (/verify-email?token=...)
        Web->>API: verifyEmail(token)
        API->>API: Check signature, token type and expiry
        API->>DB: Load the user named in the token

        alt Token invalid, expired or user unknown
            API-->>Web: 400 VERIFICATION_TOKEN_INVALID
            Web-->>Student: Show invalid/expired link message
        else E-mail already verified
            API-->>Web: 409 EMAIL_ALREADY_VERIFIED
            Web-->>Student: Continue to login
        else Token valid
            API->>DB: Set email_verified = true
            API-->>Web: 200 verified
            Web-->>Student: Continue to login
        end
    end
```

The verification token is a signed token (HS256) that is not stored in the database; an already verified account answers 409, so a used link never changes anything. `resendVerification` sends a new link, answers the same way whether or not the address exists, and allows 3 requests per hour per address (429 `TOO_MANY_REQUESTS`). The registration endpoint does not reveal or assign an advisor. Only addresses matching the institutional student pattern can self-register; advisor accounts are created by an administrator.

## 2. Login

```mermaid
sequenceDiagram
    autonumber
    actor User as Student / Advisor / Administrator
    participant Web as React Web App
    participant API as Django REST API
    participant DB as PostgreSQL

    User->>Web: Enter e-mail and password
    Web->>API: login(email, password)
    API->>DB: Load user by normalized e-mail
    DB-->>API: User, password hash, role and verified flag
    API->>API: Check the password and that the account is active

    alt Credentials invalid
        API-->>Web: 401 UNAUTHORIZED, the same message for an unknown e-mail or a wrong password
        Web-->>User: Show generic login error
    else E-mail not verified
        API-->>Web: 403 EMAIL_NOT_VERIFIED
        Web-->>User: Ask user to complete verification
    else Credentials valid and e-mail verified
        API->>API: Issue signed bearer token (HS256, 8 hours by default)
        API-->>Web: 200 token and user (id, email, fullName, role)
        Web->>Web: Keep the token in the browser (localStorage, frontend/src/auth/session.js)
        Web-->>User: Open the role-specific home page
    end
```

All protected operations validate the bearer token and role. An unverified account gets 403 only after the password was correct, so the check does not reveal which addresses exist. A valid token with the wrong role produces 403; a missing, invalid or expired token produces 401.

## 3. Student profile completion

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant Web as React Web App
    participant API as Django REST API
    participant DB as PostgreSQL

    Student->>Web: Open profile form
    par Load reference data
        Web->>API: listDepartments()
        API->>DB: Read departments
        DB-->>API: Department list
        API-->>Web: 200 departments
    and
        Web->>API: listInterests()
        API->>DB: Read active interests
        DB-->>API: Interest list
        API-->>Web: 200 interests
    end

    Student->>Web: Enter year, department, GPA and 1-5 interests
    Web->>API: saveMyStudentProfile(profile)
    API->>API: Authenticate STUDENT and validate all fields

    alt Invalid year, GPA, department or interest selection
        API-->>Web: 400 VALIDATION_ERROR with field details
        Web-->>Student: Show field-level errors
    else Valid profile
        API->>DB: Upsert profile and mark waiting if no advisor is assigned
        DB-->>API: Saved profile and match status
        API-->>Web: 200 profile, waiting state and nextAssignmentAt
        Web-->>Student: Show saved profile and next weekly run
        Note over API,DB: Saving a profile does not run matching
    end
```

Changes to the profile take effect in a later matching run. GPA is stored for the student and assigned advisor but is never used in the matching score.

## 4. Weekly advisor matching

```mermaid
sequenceDiagram
    autonumber
    participant Clock as cron on the host (Sunday 22:00 Europe/Istanbul)
    participant Cmd as manage.py run_weekly_matching
    participant Svc as matching_service
    participant Engine as Matching engine (domain/matching_batch.py)
    participant DB as PostgreSQL

    Clock->>Cmd: Start the command
    Cmd->>Svc: start_run(trigger=scheduled)
    Svc->>DB: Mark RUNNING runs older than 30 minutes as FAILED
    Svc->>DB: Create RUNNING MatchingRun with a random seed

    alt Another run is RUNNING (unique constraint)
        DB-->>Svc: Constraint violation
        Svc-->>Cmd: MatchingRunInProgress
        Cmd-->>Clock: Error "A matching run is already in progress"
    else Run created
        Cmd->>Svc: execute_run(run id)
        Svc->>DB: Begin transaction, lock the run, the waiting students and the advisors
        DB-->>Svc: Profiles, interests, years, departments and current student counts
        Svc->>Svc: Skip students whose profile is incomplete (they stay waiting)
        Svc->>Engine: run_matching(students, advisors, excluded advisors, seed)
        Engine->>Engine: Order students by fewest candidates, then registration time

        loop Each waiting student
            Engine->>Engine: Round 1: served year + shared interest, highest score
            alt No Round 1 candidate
                Engine->>Engine: Round 2: shared interest, year requirement removed
            end
            alt Still no candidate
                Engine->>Engine: Round 3: most free quota, same department first
                Engine->>Engine: Break remaining tie with the seeded random choice
            end
            Engine->>Engine: Reduce the free quota of the chosen advisor for this run
        end

        Engine-->>Svc: One assignment per student (advisor or none), round, score, reasons
        Svc->>DB: Save a MatchingResult per student and the shared interests
        Svc->>DB: Set the advisor of every matched student
        Svc->>DB: Mark run COMPLETED with processed, assigned and waiting counts
        DB-->>Svc: Commit

        opt Any error in the batch
            Svc->>DB: Mark run FAILED (the transaction is rolled back)
        end
        Svc-->>Cmd: Run finished
        Cmd-->>Clock: Summary line, or an error if the run is FAILED
    end
```

An administrator can invoke `runMatchingNow`. It creates the same `RUNNING` row (409 if another run is active), answers 202 at once and runs the batch in a background thread with `trigger=manual`; the client polls `listMatchingRuns`. A change-request approval uses `trigger=change_request` for one student: it calls the same `start_run`, asks the engine for a single re-match that excludes the current advisor, and saves the result. All paths share the same one-run-at-a-time constraint, scoring rules and persisted run history. Saving a profile never starts a run.

## 5. Traceability

| Flow | SRS requirements | OpenAPI/internal operations | Decisions |
|---|---|---|---|
| Registration and verification | FR-01 to FR-04 | `registerStudent`, `verifyEmail`, `resendVerification` | D-14, D-19 |
| Login | FR-05, FR-06 | `login`, bearer authentication | D-14, D-26 |
| Profile completion | FR-09 to FR-13 | `listDepartments`, `listInterests`, `saveMyStudentProfile` | D-23, D-25, D-26 |
| Weekly matching | FR-14 to FR-22 | Internal matching engine, `runMatchingNow`, `listMatchingRuns`, `getMyAdvisor` | D-17, D-20, D-24 |

The names in this document depend on the OpenAPI alignment in #70 and the matching SRS terminology update in #57.
