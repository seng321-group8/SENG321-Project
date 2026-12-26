# Daily Stand-up Records

## Meeting 1 – October 27, 2026
Attendees: Aybüke BALÇIK, Şevval Nil UÇAR, Fatima Zehra ÖKTEM, Ebrar COMART, Yağız Efe DERE, Emine BARAN
Format: Online (Google Meet)

### Meeting Purpose
Project kick-off, role assignment, and initial product brainstorming.

### Decisions and Topics Discussed
- **Role Assignments:** The six team roles were distributed among the members. It was agreed that the Scrum Master will formalize these into a RACI matrix.
- **Project Topic:** "Career Advisor Matching and Appointment System".
- **Problem & Solution Brainstorming:** Discussed the core issue of students struggling to find the right career advisor. Proposed an automated, rule-based matching system based on department, year, and keywords (no AI).
- **System Actors:** Identified Students, Career Advisors (faculty members), and System Administrators as the primary users.
- **Matching & Business Rules:** Discussed the initial algorithm (scoring based on shared keywords and department) and constraints (e.g., maximum one active appointment per student, no overlapping office hours).
- **Open Decisions (To be resolved next meeting):** 
  1. Platform choice (web vs. mobile).
  2. Integration of video meeting links (Zoom/Meet/Teams).
  3. Feasibility of CV uploads (PDF only, max 2MB).
  4. Default student quota for advisors.

### Action Items & Next Steps
- **Nil (Scrum Master):** Set up the GitHub organization, repository, and project board. Create the initial Git-Flow rules and prepare the `docs/raci.md` file based on today's role distribution.
- **Aybüke (Product Owner):** Draft the Project Proposal (problem definition, intended outcome) based on today's brainstormed scope.
- **Fatima & Emine:** Review the proposed matching flow to start thinking about the system boundary and OpenAPI structure.
- **All Members:** Evaluate the "Open Decisions" to finalize the Sprint 1 scope in the next meeting.

---

## Meeting 2 – November 1, 2026
Attendees: Aybüke BALÇIK, Şevval Nil UÇAR, Fatima Zehra ÖKTEM, Ebrar COMART, Yağız Efe DERE, Emine BARAN
Format: Online (Google Meet)

### Decisions and Topics
- Technology: Python and Django for the backend; JavaScript, HTML, CSS and React for the web frontend.
- Feature Additions: CV upload and external video meetings added (video depends on instructor's preference).
- Cancellation Rule: Appointments cannot be cancelled within 30 minutes before start time (applies to both students and advisors).
- Matching & Capacity:
  - Advisor quota: Default set to 30 students until clarified with the instructor (to be verified with the instructor during Tuesday's class).
  - Grade levels: Advisors choose which student grade levels they serve.
  - Interest areas: Students and advisors select 1–5 interest areas. Unmatched students default to advisors with the most free capacity. Equal match scores default to the advisor with fewer assigned students.
  - Match Visibility: Students can view the reasoning behind their advisor match.
- Execution & Profile: Advisors write a short introduction text. Automatic advisor assignment runs weekly every Sunday at 22:00 (Istanbul time).
- Working Groups & Roles (Parallel Development Strategy): 
  To execute the API-first approach effectively, the team was divided into two parallel streams:
  - Group A (Product & UI): Aybüke, Nil, Ebrar.
  - Group B (Platform & API): Yağız, Emine, Fatima.

### Impediments & Technical Decisions
- Branch Protection Limitation: Rulesets are not enforced on private repositories under the GitHub Free organization plan. 
- Solution: Nil and Yağız agreed to switch the repository to `public` to properly enforce branch protection rules.

### Next Steps & Action Items
- Aybüke: Update `decision.md` (supersede old 6 decisions with D-14–D-27 via PR #35), `proposal.md` (PR #39), and `backlog.md` (PR #41).
- Fatima: Translate `vision-boundary.md` and `openapi.yaml` to English, add constraints/missing fields, and create PRs.
- Ebrar: Update acceptance criteria and test matrix to reflect the 30-min cancellation rule, weekly 3-round matching, CV, Google Meet, and email verification.
- Emine: Map backlog user stories to OpenAPI operations and open a tracking issue for the weekly matching logic.
- Yağız: Open at least one PR from individual account and assist Nil in making the repo `public` for branch rulesets.
- Nil: Merge Aybüke's PR #35, update `standups.md` (Nov 1) and `retrospective.md` (Nov 3). Open and merge `develop` -> `main` PR before delivery.

---

## Meeting 3 - November 3, 2026
Format:  Face-to-face

### Notes and Decisions
- Şevval Nil and Fatima Zehra consulted the course instructor regarding the advisor student quota (following up on the open question from Meeting 2).
- The instructor recommended an admin-configurable quota; default 20, cannot go below the current student count (D-17).

---

## Informal discussions – November 17, 2026
Participants: some team members and the course instructor (face to face)

- Topic: advisor interest data. The instructor advised to take the keywords from the advisors' public web pages and Google Scholar, and to generate the other details randomly.
- Result: 24 advisors were shared between the six team members (four each) and the form was filled in on their behalf.
- Impediments: none.

---

## Sprint 2 — Asynchronous Coordination (WhatsApp)
No face-to-face stand-up meetings were held in Sprint 2. The team coordinated in the team WhatsApp group; the main points are recorded below. Fixed weekly meetings are an action item for Sprint 3 (see `docs/retrospective.md`).

| Date | Topic | Outcome |
|---|---|---|
| November 15, 2026 | Sprint 2 planning | The Scrum Master opened the Sprint 2 issues (#57–#71, #72 on November 16), assigned an owner and a reviewer to each and added them to the Sprint 2 view of the board. |
| November 17, 2026 | Advisor interest data | See the informal discussion above. |
| November 18, 2026 | Sprint 2 task list | The Product Owner shared a per-person task list. No branch or pull request existed yet; members were asked to open draft pull requests. |
| November 19–20, 2026 | Faculty form | The 24 advisors were shared between the six members (four each) and the form was filled in from public faculty pages and CVs. The final interest list and the seed data were merged on November 20 (#83). |
| November 22, 2026 | Status check | Review of the repository: OpenAPI v0.5.0 and the aligned diagrams were in review; the NFR, deployment and auth/matching sequence tasks (#60, #66, #67) had not started and were raised as the main risk. A list of remaining work was shared. |
| November 23, 2026 | Final check | #60, #66 and #67 were completed; review comments on the advisor and admin screens, the C4 terms, D-21 and the SRS were fixed; the submission section was prepared. |

---

## Sprint 3 — Coordination Log (November 22 – December 14, 2026)
The team coordinated mainly in the team WhatsApp group and through pull request reviews. The main points are recorded below; dates come from the GitHub records.

| Date | Topic | Outcome |
|---|---|---|
| November 22, 2026 | Sprint 3 planning | The Scrum Master opened the Sprint 3 issues #84 – #100 with an owner each. The project skeleton (#109) was merged the same day. |
| November 23, 2026 | CI pipeline | The GitHub Actions pipeline with tests, lint and the 50% coverage gate was merged (#110). |
| November 25, 2026 | Missing work items | Issues #128 – #132 were added for the advisor API, the administrator API, appointment e-mails, the run guide and the administrator screens. |
| December 2–3, 2026 | First backend and frontend parts | D-29 (14-day booking window) was recorded; the models (#138), authentication (#136) and the student auth/profile screens (#134) were merged. |
| December 5–6, 2026 | MVP scope and blockers | The MVP scope (D-30) was confirmed (#141). A merge that broke the tests on `develop` was fixed (#148), and migrations were excluded from ruff (#143). A priority list of blocking pull requests was shared. |
| December 8–9, 2026 | Merge order and conflicts | Several pull requests changed `backend/career_advising/urls.py`; the merge order was agreed so that no route was lost. The advisor API attempt #154 was based on old code and was replaced by #155. |
| December 12, 2026 | Status check and E2E run | The administrator screens (#157), the advisor change API (#153) and the first E2E run (#158: 34 pass, 11 fail) were merged. All failures were caused by the missing appointment API (#90), which became the main risk. |
| December 13, 2026 | Appointment API and demo | The appointment API (#160), the run and demo guide (#161) and the anonymized seed data (#162) were merged; the E2E checklist was run again. |
| December 14, 2026 | Final check | The appointment e-mails (#163) were merged and the E2E checklist passed 45 of 45 items (#164). The submission section, `CONTRIBUTIONS.md` and the retrospective were prepared and the `sprint-3` release was published. |

## Final Sprint — Coordination Log (December 14 – 27, 2026)
The team coordinated in the team WhatsApp group and through pull request reviews. A list of the remaining work with "who is waiting on whom" was shared several times. Dates come from the GitHub records.

| Date | Topic | Outcome |
|---|---|---|
| December 14, 2026 | Final planning | The Scrum Master opened the final issues #168 – #180 with an owner and a reviewer each and created the Final milestone. The live demo and the slides were kept outside the issues and planned in the group. |
| December 16, 2026 | Automated tests | The Playwright E2E tests (#181) and the PostgreSQL integration tests (#182) were merged; both run on every pull request. |
| December 17, 2026 | Google Calendar and Figma | The Google Calendar connection (#184) and the final student screens in Figma (#183) were merged. |
| December 19, 2026 | Remaining stories | The manual meeting link (#185) and CV upload and download (#186) were merged; all 26 stories were implemented. |
| December 20, 2026 | Requirement check | The team checked that e-mails on change request creation, rejection and reassignment are not required (FR-32, FR-38, US-26). |
| December 22, 2026 | Architecture and instructor question | The architecture update (#188) was merged. The instructor asked whether elicitation, specification and unit testing were done; the team answered with the survey and stakeholder analysis (`docs/proposal.md`), the SRS and acceptance criteria, and the unit tests in CI. |
| December 23–24, 2026 | DevOps work | The API gaps (#189) and the final Docker setup (#190) were merged after a macOS test. SonarCloud was set up (#191); the first CI scan found 20 findings and the quality gate passed. The final traceability (#187) was merged. |
| December 25, 2026 | SonarCloud remediation | All 20 findings were fixed (#192). The quality gate first failed on new code coverage, because the frontend is tested by E2E tests without a coverage report; the frontend was excluded from the coverage measure and the gate passed. |
| December 26, 2026 | Quality report | The results after remediation were recorded (#193): 20 → 0 findings, 32 → 0 minutes of debt. |
| December 27, 2026 | Submission | The final submission section, `CONTRIBUTIONS.md` and the retrospective were prepared and the `v1.0.0` release was published. |

