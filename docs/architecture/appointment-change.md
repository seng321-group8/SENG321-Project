# Sequence: Appointment and Advisor Change

> Issues #68 and #171 · Reviewers: Nil, Fatima, Aybüke
> Paths, bodies and status codes follow `openapi.yaml` (#70). Updated in #171 to match `appointment_api/`, `change_requests/`, `notifications.py` and `google_calendar/`.

## 1. Appointment: request, confirm, e-mail with .ics

```mermaid
sequenceDiagram
    actor S as Student
    participant API as Backend API
    participant DB as Database
    participant Cal as Calendar Integration
    participant Mail as E-mail service
    actor A as Advisor

    S->>API: GET /advisors/{advisorId}/available-slots
    API-->>S: 200 free slots (officeHourId, startAt, endAt)

    S->>API: POST /appointments (officeHourId, startAt, meetingType, note)
    API->>DB: Check own advisor, 30-minute grid, 14-day window, slot free, no other active appointment
    alt not the student's own advisor
        API-->>S: 403 FORBIDDEN
    else startAt not a bookable time
        API-->>S: 400 INVALID_START_TIME
    else online not offered
        API-->>S: 400 ONLINE_NOT_OFFERED
    else slot taken or active appointment exists
        API-->>S: 409 SLOT_ALREADY_BOOKED / ACTIVE_APPOINTMENT_EXISTS
    else free
        API->>DB: INSERT appointment (status=REQUESTED)
        API->>Mail: After the commit, new request e-mail to the advisor
        API-->>S: 201 Created (REQUESTED)
    end

    A->>API: POST /appointments/{id}/confirm (meetingLink if needed)
    API->>DB: Lock the appointment, check it is still REQUESTED

    opt Online appointment
        alt The advisor connected Google Calendar
            API->>Cal: Create event with Meet link
            Cal-->>API: Meet link and event ID (or nothing if Google fails)
        end
        alt No Meet link was created
            API->>API: Use the https meetingLink sent by the advisor
            Note over API: Empty or invalid link: 400 MEETING_LINK_REQUIRED or VALIDATION_ERROR
        end
    end

    API->>DB: status=CONFIRMED, meeting link and its source (google_meet or manual)
    API->>Mail: After the commit, confirmation e-mail with .ics to the student and the advisor
    API-->>A: 200 OK

    opt The advisor rejects
        A->>API: POST /appointments/{id}/reject (reason)
        API->>DB: status=REJECTED, slot is free again
        API->>Mail: After the commit, rejection e-mail to the student
        API-->>A: 200 OK
    end
```

A request can only be booked inside the next 14 days (D-29) and only on the 30-minute grid of one of the advisor's office hours. Two requests for the same slot at the same moment are decided by the database: the unique partial indexes let one win and the other receives 409. For an in-person appointment the location of the office hour is copied and a `meetingLink` sent by mistake is ignored. After the start time the advisor marks a confirmed appointment as `COMPLETED` or `NO_SHOW` (`PATCH /appointments/{id}`); before the start time this is a 409.

## 2. Cancellation and the 30-minute lock

An appointment cannot be cancelled by either side within 30 minutes of its start. The other side always gets an e-mail; the person who cancels gets one too only when the appointment was already confirmed (the e-mail then carries the cancelling calendar file).

```mermaid
sequenceDiagram
    actor U as Student / Advisor
    participant API as Backend API
    participant DB as Database
    participant Cal as Calendar Integration
    participant Mail as E-mail service

    U->>API: POST /appointments/{id}/cancel (reason)
    API->>DB: Lock the appointment, check the user is the student or the advisor of it
    alt reason is missing
        API-->>U: 400 VALIDATION_ERROR
    else status is not REQUESTED or CONFIRMED
        API-->>U: 409 APPOINTMENT_STATE_CONFLICT
    else startAt - now <= 30 min
        API-->>U: 409 CANCELLATION_WINDOW_CLOSED
    else can be cancelled
        API->>DB: status=CANCELLED, cancelled_by, cancellation_reason, cancelled_at=now
        API->>Mail: After the commit, cancellation e-mail (.ics CANCEL if it was confirmed)
        opt Was CONFIRMED and has a Google event
            API->>Cal: After the commit, delete the event (a Google error is only logged)
        end
        API-->>U: 200 OK
    end
```

## 3. Advisor change request and re-matching

```mermaid
sequenceDiagram
    actor S as Student
    participant API as Backend API
    participant DB as Database
    participant M as Matching service
    actor AD as Administrator
    participant Mail as E-mail service

    S->>API: POST /advisor-change-requests (reason, explanation)
    API->>DB: Does the student have an advisor? Is there a PENDING request?
    alt no assigned advisor
        API-->>S: 400 VALIDATION_ERROR
    else a PENDING request exists
        API-->>S: 409 PENDING_REQUEST_EXISTS
    else none
        API->>DB: INSERT change_request (PENDING, current advisor)
        API-->>S: 201 Created
    end

    AD->>API: POST /admin/advisor-change-requests/{id}/decision (APPROVED, decisionNote)
    API->>DB: Lock the request
    alt already decided
        API-->>AD: 409 REQUEST_ALREADY_DECIDED
    else the student's advisor changed in the meantime
        API-->>AD: 409 ADVISOR_ASSIGNMENT_CHANGED
    else pending
        API->>M: Re-match this student without the current advisor
        M->>DB: INSERT matching_run (trigger=change_request, change_request_id) and matching_result, run=COMPLETED
        alt another advisor found
            M-->>API: New advisor
            API->>DB: status=APPROVED, outcome=reassigned, new_advisor_id set, students.advisor_id = new advisor
            API->>DB: Future REQUESTED/CONFIRMED appointments with the old advisor become CANCELLED
            API->>Mail: After the commit, cancellation e-mails for each cancelled appointment
            opt No appointment was cancelled
                API->>Mail: After the commit, e-mail to the old advisor
            end
        else no other advisor has free quota
            M-->>API: No advisor
            API->>DB: status=APPROVED, outcome=kept_current_advisor
            API->>Mail: After the commit, e-mail to the student (advisor and appointments stay)
        end
        API->>DB: decision_note, decided_by, decided_at
        API-->>AD: 200 OK
    end

    opt The administrator rejects
        AD->>API: POST /admin/advisor-change-requests/{id}/decision (REJECTED, decisionNote)
        API->>DB: status=REJECTED
        API-->>AD: 200 OK
    end
```

The decision, the re-match record, the new assignment and the appointment cancellations are saved in one database transaction; e-mails are sent only after it has committed. The student sees the result (`status`, `outcome`, `newAdvisorId`) in the web application; the code sends no e-mail when a request is created or rejected, and no e-mail to the new advisor.

## 4. Appointment state diagram

```mermaid
stateDiagram-v2
    [*] --> REQUESTED : student requests
    REQUESTED --> CONFIRMED : advisor confirms
    REQUESTED --> REJECTED : advisor rejects
    REQUESTED --> CANCELLED : cancel (not within 30 min of start)
    CONFIRMED --> CANCELLED : cancel (not within 30 min of start)
    CONFIRMED --> COMPLETED : advisor marks as held
    CONFIRMED --> NO_SHOW : advisor marks as no-show
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
    NO_SHOW --> [*]
```
