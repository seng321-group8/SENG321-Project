# Career Advisor Matching — Frontend

React + Vite web client for the Career Advisor Matching system.

## Scripts

- `npm run dev` — Start the Vite development server (`http://localhost:5173`)
- `npm run build` — Build the production bundle into `dist/`
- `npm run lint` — Run ESLint checks
- `npm run check:api` — Verify that `src/api/endpoints.js` matches every `operationId` in `openapi.yaml`

---

## Shared UI Components & Design System (#93)

To keep all **Student (#94, #95)**, **Advisor (#96)**, and **Admin (#132)** screens visually consistent with the Figma designs, **do not create separate per-page CSS files or duplicate navigation bars**. Use the shared layout, helpers, CSS variables, and classes in `src/styles.css`.

### 1. Layout, Navigation & Route Guards
- **`src/components/Layout.jsx` & `src/navigation.js`:** Authenticated routes automatically render inside `Layout` via `App.jsx`, providing the top header (`Career Advisor Matching`), role-based navigation links separated by `|` (`Profile | My Advisor | Appointments | Advisor Change` for Student; `Profile | Requests | Advisees` for Advisor; `Quotas & Matching | Interests | Change Requests | Accounts` for Admin), responsive mobile menu (`☰`), `Sign out` button, and footer with live `ApiStatus`. **Never create a separate `<header>`, `<nav>`, or `<footer>` inside page components.**
- **`src/components/RequireRole.jsx`:** Guards `/student`, `/advisor`, and `/admin` routes and renders the standard `403` card if a user accesses another role's path.
- **`src/pages/PlaceholderPage.jsx`:** Temporary placeholder card (`title`, `note`) used until a route's screen is implemented.

### 2. Typography (`Inter`)
Font family defined in `:root`: `Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
- **Bold (`700`):** Page & card titles (*Student Profile*, *My Assigned Advisor*, *Advisor Quotas*, *Incoming Requests*), active navigation link (`.nav__link--active`), active auth tab (*Log In* / *Register*), and primary student/advisor names in list rows.
- **SemiBold (`600`):** Topbar brand (`Career Advisor Matching`), nested section titles (*Education*, *Skills*, *Projects*, *Selected Advisor Details*), table column headers (*Name*, *Status*, *Action*, *Advisor*, *Department*), and buttons (`.button`).
- **Medium (`500`):** Form labels (`.field__label`), inactive topbar links (`.nav__link`), pill tags (`.interest-pill`), and status badges.
- **Regular (`400`):** Body copy, descriptions, table cell values, form inputs, and helper captions.

### 3. Color Palette (`src/styles.css`)

#### Brand & Neutral Tokens
| Token / Usage | Hex | Where Used |
| :--- | :--- | :--- |
| `--blue` | `#2563eb` | Primary buttons (`Log In`, `Save Profile`, `Approve`, `Activate`, `+ Add ...`), active nav link, active auth tab, solid match/waiting callout box |
| `--blue-dark` | `#1d4ed8` | Primary button hover, selected interest chip text |
| `--blue-soft` | `#eff6ff` | Interest pill fill, `.alert--info` background |
| `--blue-border` | `#bfdbfe` | Interest pill border, `.alert--info` border |
| `--ink` / Pure Black | `#0f172a` / `#000000` | Primary dark headings, card titles, form labels, main row text |
| `--slate-700` | `#334155` | Table headers, secondary headings, `COMPLETED` badge text |
| `--slate-600` | `#475569` | Input borders, inactive nav links, muted descriptions |
| `--muted` / Disabled | `#64748b` / `#94a3b8` | Placeholders, secondary metadata (`#94a3b8` for locked/disabled controls) |
| `--line` / Inner Divider | `#cbd5e1` / `#e2e8f0` | Outer/inner card borders, topbar and footer dividers (`#d1d5db` for secondary inputs) |
| `--surface` | `#f8fafc` | Main container card background (`.card`) |
| `--surface-alt` | `#f1f5f9` | Hover surfaces, `COMPLETED` / `Inactive` badge fill (`#f3f4f6` for secondary neutral surfaces) |
| White | `#ffffff` | Page background, form inputs, inner list/row cards, secondary outlined buttons |

#### Semantic Status, Badge & Alert Colors
| State | Text / Accent | Fill / Border | Where Used |
| :--- | :--- | :--- | :--- |
| **Success / Active** | `--success` (`#166534`) / `#15803d` | `--success-bg` (`#f0fdf4`) / `#dcfce7` | Success alerts, `ACTIVE` and `CONFIRMED` status pills |
| **Danger / Reject** | `--danger` (`#b91c1c`) / `#dc2626` | `--danger-bg` (`#fef2f2`) / `#fee2e2` (`#fca5a5` border) | Error alerts, validation text, `Reject` / `Deactivate` / `Cancel` buttons, `CANCELLED` badge |
| **Warning / Pending** | `--warning` (`#92400e`) / `#d97706` | `--warning-bg` (`#fef3c7`) / `#fde68a` border | Pending admin review banner, `Waiting`, `Pending`, and `Verification pending` pills |

### 4. Reusable CSS Classes & Screen Patterns (`src/styles.css`)
- **Cards & Containers:**
  - `.card` — Standard rounded container (`border: 1px solid var(--line)`, `border-radius: 14px`, `background: var(--surface)`). Expands to `100%` inside `.content` (`max-width: 1100px`) for multi-column and list screens.
  - `.auth-card` / `.profile-card` + `.profile-center` — Centered single-column cards (`max-width: 500px`–`560px`) used on Auth, Student Profile, My Advisor, Advisor Profile, and Request Advisor Change.
  - **Two-Column & Split Layouts:** Use CSS Grid (`grid-template-columns: 1fr 1fr`, `gap: 24px`) for Student *Appointments* (`Request Appointment` + `My Appointments`) and asymmetric grid (`1fr 240px`) for Admin *Quotas & Matching*.
  - **Inner List / Row Cards:** White background (`#ffffff`), `1px solid var(--line)`, `border-radius: 10px`–`12px`, `padding: 14px 18px` for advisor/student rows, appointment items, interest rows, and CV preview sections.
- **Forms & Validation:**
  - `.form` — Vertical flex stack (`gap: 18px`).
  - `.field` — Label + control wrapper (`gap: 7px`), `.field__label` (`font-weight: 500`).
  - `.field__input` — Standardized `<input>`, `<select>`, `<textarea>` (`border: 1px solid var(--slate-600)`, `border-radius: 7px`, `background: #ffffff`), plus `.field__input--error`.
  - `.field__hint` — Helper text (`font-size: 0.76rem`); align right (`text-align: right`) for character/format rules (`Minimum 8 characters`, `Minimum 20 characters`, `first.last@ankarabilim.edu.tr`).
  - `.field__error` (`--danger`) & `.field__success` (`--success`).
- **Buttons & Interactive States:**
  - `.button` — Base white outlined button (`border-radius: 8px`, `font-weight: 600`) for `Rename`, `View CV`, `No-Show`, `Connect Google Calendar`, `Request Advisor Change`.
  - `.button--primary` — Solid `--blue` (`#2563eb`) button for `Log In`, `Save Profile`, `Approve`, `Activate`, `Download CV`, `Completed`, `+ Add ...`.
  - `.button--danger` — Solid `--danger` (`#dc2626`) button for `Reject`, `Deactivate`, `Cancel`.
  - `.button--small` — Compact inline button (`padding: 6px 14px`, `font-size: 0.82rem`) for list/table actions; stack vertically in narrow action columns (`Requests`, `Advisees`).
  - `.button--full` — Full-width submit button (`width: 100%`).
  - **Disabled / Locked Buttons:** Background `#cbd5e1`, text `#475569` / `#334155`, `cursor: not-allowed` (e.g., `Submit Request` when an active appointment exists, `Request pending`, `Cancel locked (< 30 mins)`).
  - **Mode Toggle Buttons (`Online` / `In-person`):** Outlined `.button` group; active selection uses `border-color: var(--blue)` and `color: var(--blue)`.
- **Pills, Badges & Callout Banners:**
  - `.interest-row`, `.interest-pill`, `.interest-add-btn` — Rounded blue pill tags (`border-radius: 999px`) for interest areas across all roles.
  - **Status Badges:** Compact uppercase/title pills (`border-radius: 999px`, `padding: 3px 10px`, `font-size: 0.75rem`, `font-weight: 600`) using the semantic status colors above.
  - `.alert` with `.alert--info`, `.alert--warning`, `.alert--error`, or `.alert--success` — Top or bottom callout banners (e.g., *"Max 5 interest areas per person"*, *"Status: Pending Admin Review..."*).
  - **Primary Blue Callout Box:** Solid `--blue` (`#2563eb`) box (`border-radius: 8px`, `padding: 18px 22px`, white `#ffffff` text) used on Student *My Advisor* for *"Waiting for Advisor Match"* and *"Why you were matched"*.

### 5. API, Session & Naming Rules
- **API Client (`src/api/endpoints.js`):** Always import typed endpoint functions from `endpoints.js` (e.g., `listAppointments`, `requestAppointment`, `listAdvisors`). Never call `fetch()` directly. Failures throw `ApiError` (`status`, `code`, `message`, `details`).
- **Session (`src/auth/session.js`):** Manage login state via `getSession()`, `startSession()`, and `clearSession()`.
- **OpenAPI Field Naming:** Strictly follow `openapi.yaml` (`interestIds` / `Interest`, `year` — never `Keyword` or `grade`).