# Student Screens

Figma design file: [Career Advisor Matching – Student Screens](https://www.figma.com/design/4EBRTQr6qI3nCYrgwtjXFN/Career-Advisor-Matching---Screens?node-id=0-1&t=FTJWB3RPnHpztpoo-1)

Each screen is designed and verified across two viewport sizes:

| Device | Frame size |
|---|---|
| Desktop | 1440 x 1024 px |
| Phone (iPhone 14 & 15 Pro) | 393 x 852 px |

All screen states follow the student flow in [user-flows.md](user-flows.md). Each screen lists the requirements (SRS), stories (backlog) and API operations (`openapi.yaml`) it covers, as in the [advisor and administrator screens](advisor-admin-screens.md); the full matrix is in [`docs/traceability.md`](../traceability.md) Section 4.1 (revision item R-5). Each state below includes both the **Figma design** (`docs/ux/`) and the **implemented application screenshot** (`docs/ux/img/`). *(Sprint 2 baseline exports remain preserved in `docs/ux/` for historical reference.)*

---

## 1. Log in and register

### 1.1 Log in

| Requirements | Stories | API operations |
|---|---|---|
| FR-05, FR-06 | US-03 | `login` |

Students log in with their school email (`s` + 9 digits, for example `s123456789@ankarabilim.edu.tr`).

#### Empty state (`empty`)

* **Figma:**
  ![Log in empty, desktop](1-login-empty-desktop.png)
  ![Log in empty, mobile](1-login-empty-mobile.png)
* **Implemented:**
  ![Log in empty implemented, desktop](img/login-empty-desktop.png)
  ![Log in empty implemented, mobile](img/login-empty-mobile.png)

#### Validation – Empty fields (`validation-empty`)

* **Figma:**
  ![Log in validation empty, desktop](1-login-validation-empty-desktop.png)
  ![Log in validation empty, mobile](1-login-validation-empty-mobile.png)
* **Implemented:**
  ![Log in validation empty implemented, desktop](img/login-validation-empty-desktop.png)
  ![Log in validation empty implemented, mobile](img/login-validation-empty-mobile.png)

#### Loading (`loading`)

* **Figma:**
  ![Log in loading, desktop](1-login-loading-desktop.png)
  ![Log in loading, mobile](1-login-loading-mobile.png)
* **Implemented:**
  ![Log in loading implemented, desktop](img/login-loading-desktop.png)
  ![Log in loading implemented, mobile](img/login-loading-mobile.png)

#### Error 401 – Invalid credentials (`error-401`)

* **Figma:**
  ![Log in error 401, desktop](1-login-error-401-desktop.png)
  ![Log in error 401, mobile](1-login-error-401-mobile.png)
* **Implemented:**
  ![Log in error 401 implemented, desktop](img/login-error-401-desktop.png)
  ![Log in error 401 implemented, mobile](img/login-error-401-mobile.png)

#### Forbidden 403 – Page of another role (`forbidden-403`)

* **Figma:**
  ![Log in forbidden 403, desktop](1-login-forbidden-403-desktop.png)
  ![Log in forbidden 403, mobile](1-login-forbidden-403-mobile.png)
* **Implemented:**
  ![Log in forbidden 403 implemented, desktop](img/login-forbidden-403-desktop.png)
  ![Log in forbidden 403 implemented, mobile](img/login-forbidden-403-mobile.png)

### 1.2 Register

| Requirements | Stories | API operations |
|---|---|---|
| FR-01 – FR-04 | US-01, US-02 | `registerStudent`, `verifyEmail`, `resendVerification` |

New students switch to Register with name, school email and password (minimum 8 characters), and click the verification link sent to their inbox.

#### Empty state (`empty`)

* **Figma:**
  ![Register empty, desktop](1b-register-empty-desktop.png)
  ![Register empty, mobile](1b-register-empty-mobile.png)
* **Implemented:**
  ![Register empty implemented, desktop](img/register-empty-desktop.png)
  ![Register empty implemented, mobile](img/register-empty-mobile.png)

#### Validation – Empty fields (`validation-empty`)

* **Figma:**
  ![Register validation empty, desktop](1b-register-validation-empty-desktop.png)
  ![Register validation empty, mobile](1b-register-validation-empty-mobile.png)
* **Implemented:**
  ![Register validation empty implemented, desktop](img/register-validation-empty-desktop.png)
  ![Register validation empty implemented, mobile](img/register-validation-empty-mobile.png)

#### Validation – Invalid school email (`validation-email`)

* **Figma:**
  ![Register validation email, desktop](1b-register-validation-email-desktop.png)
  ![Register validation email, mobile](1b-register-validation-email-mobile.png)
* **Implemented:**
  ![Register validation email implemented, desktop](img/register-validation-email-desktop.png)
  ![Register validation email implemented, mobile](img/register-validation-email-mobile.png)

#### Validation – Weak password (`validation-password`)

* **Figma:**
  ![Register validation password, desktop](1b-register-validation-password-desktop.png)
  ![Register validation password, mobile](1b-register-validation-password-mobile.png)
* **Implemented:**
  ![Register validation password implemented, desktop](img/register-validation-password-desktop.png)
  ![Register validation password implemented, mobile](img/register-validation-password-mobile.png)

#### Loading (`loading`)

* **Figma:**
  ![Register loading, desktop](1b-register-loading-desktop.png)
  ![Register loading, mobile](1b-register-loading-mobile.png)
* **Implemented:**
  ![Register loading implemented, desktop](img/register-loading-desktop.png)
  ![Register loading implemented, mobile](img/register-loading-mobile.png)

#### Conflict 409 – Email already registered (`conflict-409`)

* **Figma:**
  ![Register conflict 409, desktop](1b-register-conflict-409-desktop.png)
  ![Register conflict 409, mobile](1b-register-conflict-409-mobile.png)
* **Implemented:**
  ![Register conflict 409 implemented, desktop](img/register-conflict-409-desktop.png)
  ![Register conflict 409 implemented, mobile](img/register-conflict-409-mobile.png)

#### Success – Verification link sent (`success`)

* **Figma:**
  ![Register success, desktop](1b-register-success-desktop.png)
  ![Register success, mobile](1b-register-success-mobile.png)
* **Implemented:**
  ![Register success implemented, desktop](img/register-success-desktop.png)
  ![Register success implemented, mobile](img/register-success-mobile.png)

---

## 2. Student profile

| Requirements | Stories | API operations |
|---|---|---|
| FR-10, FR-11, FR-36 | US-06, US-23 | `listDepartments`, `listInterests`, `getMyStudentProfile`, `saveMyStudentProfile`, `uploadMyCv` |

The student enters year, department, GPA and at least one interest, and can upload a CV (PDF, max 2 MB, optional). The profile is used for the weekly advisor matching.

#### Empty state (`empty`)

* **Figma:**
  ![Profile empty, desktop](2-profile-empty-desktop.png)
  ![Profile empty, mobile](2-profile-empty-mobile.png)
* **Implemented:**
  ![Profile empty implemented, desktop](img/profile-empty-desktop.png)
  ![Profile empty implemented, mobile](img/profile-empty-mobile.png)

#### Validation – Missing required fields (`validation-empty`)

* **Figma:**
  ![Profile validation empty, desktop](2-profile-validation-empty-desktop.png)
  ![Profile validation empty, mobile](2-profile-validation-empty-mobile.png)
* **Implemented:**
  ![Profile validation empty implemented, desktop](img/profile-validation-empty-desktop.png)
  ![Profile validation empty implemented, mobile](img/profile-validation-empty-mobile.png)

#### Validation – GPA out of range (`validation-gpa`)

* **Figma:**
  ![Profile validation GPA, desktop](2-profile-validation-gpa-desktop.png)
  ![Profile validation GPA, mobile](2-profile-validation-gpa-mobile.png)
* **Implemented:**
  ![Profile validation GPA implemented, desktop](img/profile-validation-gpa-desktop.png)
  ![Profile validation GPA implemented, mobile](img/profile-validation-gpa-mobile.png)

#### Validation – No interest selected (`validation-interests`)

* **Figma:**
  ![Profile validation interests, desktop](2-profile-validation-interests-desktop.png)
  ![Profile validation interests, mobile](2-profile-validation-interests-mobile.png)
* **Implemented:**
  ![Profile validation interests implemented, desktop](img/profile-validation-interests-desktop.png)
  ![Profile validation interests implemented, mobile](img/profile-validation-interests-mobile.png)

#### Filled (`filled`)

* **Figma:**
  ![Profile filled, desktop](2-profile-filled-desktop.png)
  ![Profile filled, mobile](2-profile-filled-mobile.png)
* **Implemented:**
  ![Profile filled implemented, desktop](img/profile-filled-desktop.png)
  ![Profile filled implemented, mobile](img/profile-filled-mobile.png)

#### Loading (`loading`)

* **Figma:**
  ![Profile loading, desktop](2-profile-loading-desktop.png)
  ![Profile loading, mobile](2-profile-loading-mobile.png)
* **Implemented:**
  ![Profile loading implemented, desktop](img/profile-loading-desktop.png)
  ![Profile loading implemented, mobile](img/profile-loading-mobile.png)

#### Success (`success`)

* **Figma:**
  ![Profile success, desktop](2-profile-success-desktop.png)
  ![Profile success, mobile](2-profile-success-mobile.png)
* **Implemented:**
  ![Profile success implemented, desktop](img/profile-success-desktop.png)
  ![Profile success implemented, mobile](img/profile-success-mobile.png)

---

## 3. My advisor

| Requirements | Stories | API operations |
|---|---|---|
| FR-19, FR-21 | US-10, US-12 | `getMyAdvisor` (200 with match reasons; 404 while waiting) |

The student sees the assigned advisor, the reason for the match and the weekly assignment time (Sunday 22:00). From this screen the student can request an appointment or an advisor change. Before the first matching run, the student sees a waiting message with the time of the next run.

#### Assigned (`assigned`)

* **Figma:**
  ![My advisor assigned, desktop](3-my-advisor-assigned-desktop.png)
  ![My advisor assigned, mobile](3-my-advisor-assigned-mobile.png)
* **Implemented:**
  ![My advisor assigned implemented, desktop](img/my-advisor-assigned-desktop.png)
  ![My advisor assigned implemented, mobile](img/my-advisor-assigned-mobile.png)

#### Waiting for a match (`waiting`)

* **Figma:**
  ![My advisor waiting, desktop](3-my-advisor-waiting-desktop.png)
  ![My advisor waiting, mobile](3-my-advisor-waiting-mobile.png)
* **Implemented:**
  ![My advisor waiting implemented, desktop](img/my-advisor-waiting-desktop.png)
  ![My advisor waiting implemented, mobile](img/my-advisor-waiting-mobile.png)

---

## 4. Appointments

| Requirements | Stories | API operations |
|---|---|---|
| FR-24 – FR-26, FR-28, FR-29, FR-31, FR-33 | US-15, US-17, US-18, US-20 | `listAvailableSlots`, `requestAppointment`, `listAppointments`, `cancelAppointment`, `downloadAppointmentCalendar` |

The student requests an appointment from the advisor's office hours and chooses online or in-person. Only one active appointment is allowed at a time (FR-26), so the request form is disabled while an active appointment exists. The list shows the active appointment alongside past appointments (`COMPLETED`, `CANCELLED`, `REJECTED`). Confirmed appointments include a calendar file (`.ics`), and cancellation is locked 30 minutes before the meeting.

#### Empty – Before advisor match (`empty`)

* **Figma:**
  ![Appointments empty, desktop](4-appointments-empty-desktop.png)
  ![Appointments empty, mobile](4-appointments-empty-mobile.png)
* **Implemented:**
  ![Appointments empty implemented, desktop](img/appointments-empty-desktop.png)
  ![Appointments empty implemented, mobile](img/appointments-empty-mobile.png)

#### Validation (`validation`)

* **Figma:**
  ![Appointments validation, desktop](4-appointments-validation-desktop.png)
  ![Appointments validation, mobile](4-appointments-validation-mobile.png)
* **Implemented:**
  ![Appointments validation implemented, desktop](img/appointments-validation-desktop.png)
  ![Appointments validation implemented, mobile](img/appointments-validation-mobile.png)

#### Filled (`filled`)

* **Figma:**
  ![Appointments filled, desktop](4-appointments-filled-desktop.png)
  ![Appointments filled, mobile](4-appointments-filled-mobile.png)
* **Implemented:**
  ![Appointments filled implemented, desktop](img/appointments-filled-desktop.png)
  ![Appointments filled implemented, mobile](img/appointments-filled-mobile.png)

#### Loading (`loading`)

* **Figma:**
  ![Appointments loading, desktop](4-appointments-loading-desktop.png)
  ![Appointments loading, mobile](4-appointments-loading-mobile.png)
* **Implemented:**
  ![Appointments loading implemented, desktop](img/appointments-loading-desktop.png)
  ![Appointments loading implemented, mobile](img/appointments-loading-mobile.png)

#### Submitted (`submitted`)

* **Figma:**
  ![Appointments submitted, desktop](4-appointments-submitted-desktop.png)
  ![Appointments submitted, mobile](4-appointments-submitted-mobile.png)
* **Implemented:**
  ![Appointments submitted implemented, desktop](img/appointments-submitted-desktop.png)
  ![Appointments submitted implemented, mobile](img/appointments-submitted-mobile.png)

#### Conflict 409 – Slot already booked (`conflict-409`)

* **Figma:**
  ![Appointments conflict 409, desktop](4-appointments-conflict-409-desktop.png)
  ![Appointments conflict 409, mobile](4-appointments-conflict-409-mobile.png)
* **Implemented:**
  ![Appointments conflict 409 implemented, desktop](img/appointments-conflict-409-desktop.png)
  ![Appointments conflict 409 implemented, mobile](img/appointments-conflict-409-mobile.png)

#### Booked – Active appointment (`booked`)

* **Figma:**
  ![Appointments booked, desktop](4-appointments-booked-desktop.png)
  ![Appointments booked, mobile](4-appointments-booked-mobile.png)
* **Implemented:**
  ![Appointments booked implemented, desktop](img/appointments-booked-desktop.png)
  ![Appointments booked implemented, mobile](img/appointments-booked-mobile.png)

#### Cancelled (`cancelled`)

* **Figma:**
  ![Appointments cancelled, desktop](4-appointments-cancelled-desktop.png)
  ![Appointments cancelled, mobile](4-appointments-cancelled-mobile.png)
* **Implemented:**
  ![Appointments cancelled implemented, desktop](img/appointments-cancelled-desktop.png)
  ![Appointments cancelled implemented, mobile](img/appointments-cancelled-mobile.png)

---

## 5. Advisor change request

| Requirements | Stories | API operations |
|---|---|---|
| FR-37 – FR-39 | US-25, US-26 | `createAdvisorChangeRequest`, `listAdvisorChangeRequests` |

The student selects a reason (`Time conflict`, `Field mismatch`, `Communication issue`, `Year change` or `Other`), writes an explanation of at least 20 characters and sends the request to the administrator. Only one pending request is allowed at a time. If the request is approved, the student is matched again and the previous advisor is excluded.

#### Empty – Before advisor match (`empty`)

* **Figma:**
  ![Advisor change empty, desktop](5-advisor-change-empty-desktop.png)
  ![Advisor change empty, mobile](5-advisor-change-empty-mobile.png)
* **Implemented:**
  ![Advisor change empty implemented, desktop](img/advisor-change-empty-desktop.png)
  ![Advisor change empty implemented, mobile](img/advisor-change-empty-mobile.png)

#### Form – Default (`form`)

* **Figma:**
  ![Advisor change form, desktop](5-advisor-change-form-desktop.png)
  ![Advisor change form, mobile](5-advisor-change-form-mobile.png)
* **Implemented:**
  ![Advisor change form implemented, desktop](img/advisor-change-form-desktop.png)
  ![Advisor change form implemented, mobile](img/advisor-change-form-mobile.png)

#### Validation – Under 20 characters (`validation`)

* **Figma:**
  ![Advisor change validation, desktop](5-advisor-change-validation-desktop.png)
  ![Advisor change validation, mobile](5-advisor-change-validation-mobile.png)
* **Implemented:**
  ![Advisor change validation implemented, desktop](img/advisor-change-validation-desktop.png)
  ![Advisor change validation implemented, mobile](img/advisor-change-validation-mobile.png)

#### Filled (`filled`)

* **Figma:**
  ![Advisor change filled, desktop](5-advisor-change-filled-desktop.png)
  ![Advisor change filled, mobile](5-advisor-change-filled-mobile.png)
* **Implemented:**
  ![Advisor change filled implemented, desktop](img/advisor-change-filled-desktop.png)
  ![Advisor change filled implemented, mobile](img/advisor-change-filled-mobile.png)

#### Loading (`loading`)

* **Figma:**
  ![Advisor change loading, desktop](5-advisor-change-loading-desktop.png)
  ![Advisor change loading, mobile](5-advisor-change-loading-mobile.png)
* **Implemented:**
  ![Advisor change loading implemented, desktop](img/advisor-change-loading-desktop.png)
  ![Advisor change loading implemented, mobile](img/advisor-change-loading-mobile.png)

#### Pending admin review (`pending`)

* **Figma:**
  ![Pending request, desktop](5-advisor-change-pending-desktop.png)
  ![Pending request, mobile](5-advisor-change-pending-mobile.png)
* **Implemented:**
  ![Pending request implemented, desktop](img/advisor-change-pending-desktop.png)
  ![Pending request implemented, mobile](img/advisor-change-pending-mobile.png)