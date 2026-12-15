# Lab Diagnostic Online Appointment System (CityLab Diagnostics)

A production-structured, single-laboratory diagnostic appointment, sample-workflow, demo payment, secure report-delivery, and analytics web application built with **Django 4.2 LTS**, **MySQL 8.0** (with SQLite local dev fallback), **Bootstrap 5**, and **vanilla JavaScript**.

Designed around strict separation of concerns (`views -> services / selectors -> models`), atomic row-locked slot booking, fail-closed role-based access control, and a mobile-first front-desk UX.

---

## Table of Contents

1. [Roles & Feature Scope](#1-roles--feature-scope)
2. [System Architecture](#2-system-architecture)
3. [Data Model & Invariants](#3-data-model--invariants)
4. [Workflows & Concurrency Design](#4-workflows--concurrency-design)
5. [Security & Error Handling](#5-security--error-handling)
6. [URL Surface & App Modules](#6-url-surface--app-modules)
7. [Repository Layout](#7-repository-layout)
8. [Local Setup & Database Provisioning](#8-local-setup--database-provisioning)
9. [Demo Accounts & Seeding](#9-demo-accounts--seeding)
10. [Quality Gates, Testing & Verification](#10-quality-gates-testing--verification)
11. [Related Documentation](#11-related-documentation)

---

## 1. Roles & Feature Scope

| Role | Core Capabilities |
|---|---|
| **Patient** (`PATIENT`) | Register and manage profile; search/filter diagnostic tests and health packages (including package-contained tests); inspect sample type, fasting rules, preparation notes, and report turnaround time; book appointments via a persistent 4-step session wizard (`Lab visit` or `Home collection` with address); pay via interactive sandbox gateway (`UPI`, `Card`, `NetBanking`, `Wallet`) or `Pay at lab`; view payment history and download PDF receipts; track sample lifecycle stages, home-collection phlebotomist ETA, and QR codes; download signed or structured PDF reports; inspect Email/SMS alert history; submit 1–5 star feedback. |
| **Lab Staff** (`STAFF`) | View daily appointment queue (defaulting to today, newest first, with `?all=1`, date, and status filters); scan/lookup samples by QR token or sample code (`CLB-...`); assign phlebotomist and estimated arrival time for home visits; confirm or reschedule appointments with live capacity checks; settle `Pay at lab` payments; progress sample states (`Booked -> Confirmed -> Sample collected -> Processing -> Completed`); upload report files or enter structured test results + reference ranges (auto-generating A4 PDF reports); dispatch 24-hour visit reminders. |
| **Administrator** (`ADMIN`) | Full catalog CRUD for diagnostic tests and bundled packages (`ProtectedError`-safe deletion); time-slot management with `max_bookings` caps; KPI & analytics dashboard (`/dashboard/`) with daily/monthly bookings, package-inclusive top-10 tests, popular packages, 14-day & 6-month trend breakdowns, revenue CSV export (`/dashboard/export/revenue.csv`), and rating-filtered feedback; patient & lab staff account management (`/dashboard/patients/`, `/dashboard/staff/`); filterable payment records (`/dashboard/payments/`); superuser access across all guards. |

### Deliberate Scope Exclusions

Per the Software Requirement Specification (SRS §10–§11), this application serves a **single diagnostic laboratory** and intentionally excludes automated medical diagnosis or result interpretation, direct analyzer hardware integration, live merchant payment settlement, multi-branch support, patient-staff chat, discount coupons, and insurance billing. SMS transport defaults to a safe sandbox log unless an external webhook (`SMS_WEBHOOK_URL`) is configured by the operator.

---

## 2. System Architecture

The codebase enforces a strict **one-way dependency graph** across 10 focused Django apps (`config/` contains wiring only; `core/` holds shared primitives and imports nothing from feature apps).

```mermaid
flowchart TD
    Req["HTTP Request"] --> MW["AppErrorMiddleware + Security, CSRF & Session"]
    MW --> View["Thin CBV (views.py / staff_views.py) — RoleRequiredMixin + NeverCacheMixin"]
    View --> Form["Form Validation (forms.py)"]
    View --> Sel["Read Queries (selectors.py) — select_related / prefetch_related"]
    View --> Svc["Domain Services (services.py) — transaction.atomic + select_for_update"]
    Form --> Val["Shared & File Validators (validators.py)"]
    Svc --> Val
    Svc --> Model["Domain Models (models.py) — clean() + DB Constraints"]
    Sel --> Model
    Svc -->|"transaction.on_commit"| Sig["Signals (notifications/signals.py)"]
    Sig --> Notif["Email & Audit Log (notifications/services.py)"]
    Svc -.->|"raises AppError"| MW
    MW -->|"400 + error.log"| Err["Styled Error Templates (400 / 403 / 404 / 500)"]
```

### Layer Responsibilities

| Layer | Owns | Forbidden From |
|---|---|---|
| `views.py` / `staff_views.py` | HTTP dispatch, RBAC mixins, form/service wiring, redirects, flash messages | Calling `Model.objects` directly or embedding branching domain rules |
| `forms.py` | Field widgets, labels, field-level cleaning | Persisting models or invoking service transactions |
| `selectors.py` | Read-only `QuerySet`s, `select_related`/`prefetch_related` optimization, ownership filters | Mutating database rows |
| `services.py` | Multi-step atomic writes, invariant checks, status transitions, row locks, typed dataclasses | Returning `HttpResponse` or reading `request` |
| `models.py` | Schema, indexes, DB constraints, `clean()`, display properties, `__str__` | Running queries in `save()` or triggering emails |
| `validators.py` | Reusable field, file-signature, booking-capacity, and duplicate guards | Side effects outside validation |
| `signals.py` | Post-commit fan-out wiring (`appointment_booked`, `appointment_rescheduled`, `appointment_status_changed`) | Holding business logic |
| `templates/` | Presentation-only HTML (Bootstrap 5 + accessible semantic markup) | Business calculations or database queries |

### Key Architecture Decisions

Recorded in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DECISIONS.md](docs/DECISIONS.md):

- **D-01–D-04 — MySQL-first split settings with SQLite fallback**: `config/settings/base.py` and `prod.py` target MySQL 8.0 (`mysqlclient`, `utf8mb4`, `STRICT_TRANS_TABLES`); `dev.py` falls back to SQLite when `DB_ENGINE=sqlite` or `.env` lacks credentials.
- **ADR-01 — Session-backed booking cart**: Step 1–3 wizard state lives in `request.session["booking_cart"]` (`booking/cart.py`), avoiding orphan draft rows in the database.
- **ADR-02 — Defense-in-depth file validation**: Report files are checked across form validation, model field validators, and `reports/services.py` (extension, `<= 10 MB`, MIME type, and file header signatures).
- **ADR-03 — Snapshotted booking prices**: `unit_price` (`AppointmentItem`) and `total_amount` (`Appointment`) are copied at booking time so later catalog price edits never alter existing bookings or receipts.
- **D-07 — Dual-mode slot concurrency guard**: Booking and rescheduling run `TimeSlot.objects.select_for_update()` inside `transaction.atomic()` for MySQL row locking, plus an in-process per-slot `threading.Lock` (`sqlite_slot_guard`) active only when `connection.vendor == "sqlite"`.
- **D-08 — Atomic report upload and safe replacement**: Uploading a report requires `PROCESSING` and transitions atomically to `REPORT_READY`; replacing an existing report in `REPORT_READY` overwrites the file and cleans up the prior file post-commit while keeping one `Report` row.
- **D-09 — Dashboard booking volume alignment**: `dashboard/selectors.py` counts daily bookings by `slot__slot_date` (excluding `CANCELLED`), matching the 14-day slot schedule.

---

## 3. Data Model & Invariants

All 12 SRS database tables are implemented across the domain apps using Django's `<app>_<model>` naming convention:

```mermaid
erDiagram
    ACCOUNTS_USER ||--o| ACCOUNTS_PATIENT : "patient_profile"
    ACCOUNTS_USER ||--o| ACCOUNTS_LABSTAFF : "staff_profile"
    ACCOUNTS_USER ||--o{ REPORTS_REPORT : "uploaded_by"
    ACCOUNTS_USER ||--o{ NOTIFICATIONS_NOTIFICATION : "receives"
    ACCOUNTS_PATIENT ||--o{ BOOKING_APPOINTMENT : "books"
    SCHEDULING_TIMESLOT ||--o{ BOOKING_APPOINTMENT : "assigns"
    CATALOG_TEST }o--o{ CATALOG_TESTPACKAGE : "tests"
    BOOKING_APPOINTMENT ||--|{ BOOKING_APPOINTMENTITEM : "items"
    CATALOG_TEST ||--o{ BOOKING_APPOINTMENTITEM : "test (nullable)"
    CATALOG_TESTPACKAGE ||--o{ BOOKING_APPOINTMENTITEM : "package (nullable)"
    BOOKING_APPOINTMENT ||--o| PAYMENTS_PAYMENT : "payment"
    BOOKING_APPOINTMENT ||--o| REPORTS_REPORT : "report"
    BOOKING_APPOINTMENT ||--o| FEEDBACK_FEEDBACK : "feedback"
```

### Schema & Database Constraints

| App / Table | Key Fields & Database-Level Constraints |
|---|---|
| `accounts_user` | `AbstractUser`, `email` (unique), `role` (`PATIENT`/`STAFF`/`ADMIN`), `mobile` (unique, regex `^(?:\+\d{1,3})?[6-9]\d{9}$`), `created_at`, index `(role, is_active)`. |
| `accounts_patient` | `user` (`OneToOne`), `full_name`, `dob`, `gender`, `address`, `created_at`, computed `age` property. |
| `accounts_labstaff` | `user` (`OneToOne`), `designation`, `created_at`. |
| `catalog_test` | `name` (unique), `category`, `sample_type`, `fasting_required`, `fasting_hours`, `report_time`, `price` (`Decimal(8,2)`), `preparation_notes`, `is_active`; `CheckConstraint` `price > 0`. |
| `catalog_testpackage` | `name` (unique), `description`, `price` (`Decimal(8,2)`), `is_active`, M2M `tests`; `CheckConstraint` `price > 0`. |
| `scheduling_timeslot` | `slot_date`, `start_time`, `end_time`, `max_bookings` (`>= 1`), `is_active`; `UniqueConstraint(slot_date, start_time)`; `clean()` asserts `end_time > start_time`. |
| `booking_appointment` | `patient` (`PROTECT`), `slot` (`PROTECT`), `collection_type` (`LAB_VISIT`/`HOME_COLLECTION`), `address`, `status`, `total_amount` (`Decimal(10,2)`), `booked_at`, `confirmed_at`, `cancelled_at`, `notes`. |
| `booking_appointmentitem` | `appointment` (`CASCADE`), `test` (`PROTECT`, nullable), `package` (`PROTECT`, nullable), `unit_price`; `CheckConstraint` enforcing XOR (`test` vs `package` set). |
| `payments_payment` | `appointment` (`OneToOne`, `CASCADE`), `amount`, `mode` (`ONLINE_DEMO`/`PAY_AT_LAB`), `status` (`PENDING`/`PAID`/`FAILED`/`REFUNDED`), `idempotency_key` (unique), `paid_at`. |
| `reports_report` | `appointment` (`OneToOne`, `CASCADE`), `file` (`reports/%Y/%m/`), `uploaded_by` (`PROTECT`), `uploaded_at`, `updated_at`. |
| `notifications_notification` | `user` (`CASCADE`), `kind`, `message`, `status` (`SENT`/`FAILED`), `sent_at`. |
| `feedback_feedback` | `appointment` (`OneToOne`, `CASCADE`), `rating` (1–5), `comments`, `created_at`. |

### Enforced Domain Invariants

1. **Atomic Slot Capacity**: `lock_available_slot()` checks `active_count < max_bookings` under `TimeSlot.objects.select_for_update()` (plus `sqlite_slot_guard` on SQLite); exceeded slots raise `SlotUnavailable`.
2. **Snapshotted Totals**: `total_amount` and `unit_price` are captured at booking in `book_appointment()` and never recomputed if catalog prices change.
3. **Future Slot Only**: Bookings or reschedules targeting a past `slot_date` or an already-passed `start_time` on `today` raise `SlotUnavailable`.
4. **Collection Address Normalization**: `HOME_COLLECTION` requires a non-blank `address` (enforced in form, `Appointment.clean()`, and `normalized_address()`); `LAB_VISIT` clears any submitted address.
5. **Status Transition Whitelist**: `transition_appointment()` enforces `ALLOWED_TRANSITIONS`; invalid moves raise `InvalidTransition`.
6. **Report Lifecycle Cascade**: `upload_report()` allows `PROCESSING` (or replacement in `REPORT_READY`), validates file constraints, saves atomically, and transitions to `REPORT_READY`.
7. **Payment Exactness & Idempotency**: `record_payment()` replays safely on matching `idempotency_key`, blocks cancelled bookings, and raises `PaymentMismatch` if `amount != appointment.total_amount`.
8. **Auto-Refund on Paid Cancel**: `cancel_appointment()` flips an attached `PAID` payment record to `REFUNDED` inside the cancellation transaction.
9. **Strict Patient Isolation**: Patient routes resolve records via `get_appointment_for_actor()`, `get_patient_for_user()`, or `get_report_for_download()`, returning `403` on cross-patient access.

---

## 4. Workflows & Concurrency Design

### Appointment Status State Machine

```mermaid
stateDiagram-v2
    [*] --> BOOKED : book_appointment
    BOOKED --> CONFIRMED : confirm_appointment
    BOOKED --> CANCELLED : cancel_appointment
    CONFIRMED --> SAMPLE_COLLECTED : collect_sample
    CONFIRMED --> CANCELLED : cancel_appointment
    SAMPLE_COLLECTED --> PROCESSING : start_processing
    PROCESSING --> REPORT_READY : upload_report
    REPORT_READY --> COMPLETED : complete_appointment
    COMPLETED --> [*]
    CANCELLED --> [*]
```

### 4-Step Patient Booking & Payment Flow

```mermaid
flowchart LR
    S1["1. Select Tests & Packages (/booking/) — Session Cart + Live Total"] --> S2["2. Slot & Collection (/booking/step-2/) — Future Slots Only"]
    S2 --> S3["3. Review & Book (/booking/step-3/) — Lock Slot + Snapshot Prices"]
    S3 --> S4["4. Checkout (/payments/{id}/checkout/) — Online Demo or Pay at Lab"]
    S4 --> Rcpt["Receipt (/payments/{id}/receipt/)"]
```

- **Duplicate Submit Defense**: Frontend `data-single-submit` (`static/js/booking.js`) disables the submit button after first click, and backend `assert_not_duplicate()` rejects identical active `(patient, slot, test_ids, package_ids)` bookings within 60 seconds with `DuplicateBooking`.
- **Resilient Notifications**: Every `booked`, `rescheduled`, `status_changed`, and `report_ready` event dispatches after commit via `transaction.on_commit`. SMTP failures are logged with `appointment_id` and `user_id` and recorded with `status="FAILED"` without rolling back booking or transition state.

---

## 5. Security & Error Handling

### Access Control Matrix

| Area | Anonymous | Patient | Lab Staff | Admin / Superuser |
|---|---|---|---|---|
| `/` & `/catalog/` | `200` | `200` | `200` | `200` |
| `/accounts/register/`, `/accounts/login/` | `200` | `302` home | `302` home | `302` home |
| `/accounts/profile/` | `302` login | `200` own | `200` own | `200` own |
| `/accounts/history/`, `/booking/*` (wizard) | `302` login | `200` / `302` | `403` | `403` (`is_superuser` bypasses) |
| `/booking/<pk>/`, `/payments/<id>/receipt/`, `/reports/<pk>/download/` | `302` login | `200` own / `403` other | `200` | `200` |
| `/staff/*`, `/reports/<id>/upload/` | `302` login | `403` | `200` / `302` | `200` / `302` |
| `/dashboard/*`, `/catalog/manage/`, `/scheduling/*` | `302` login | `403` | `403` | `200` / `302` |

### Hardening Controls

- **Fail-Closed Mixins**: Every protected view inherits `RoleRequiredMixin` (`NeverCacheMixin` setting `Cache-Control: no-store` to block browser back-button caching + `LoginRequiredMixin` + role check raising `PermissionDenied` -> `403`).
- **Protected File Serving**: `MEDIA_URL` is **never** wired into `config/urls.py`; requesting `/media/...` directly returns `404`. Validated report uploads stream only through `ReportDownloadView` (`/reports/<pk>/download/`, or `?inline=1` for authorized in-browser viewing) using `FileResponse`.
- **Executable & Payload Filtering**: `reports/validators.py` enforces `.pdf`/`.png`/`.jpg`/`.jpeg` extensions, size `1 B – 10 MB`, MIME verification, and magic-byte header rejection for `MZ`, `\x7fELF`, `<!DOCTYPE`, `<html`, and `<script`.
- **Authentication Protection**: Passwords use Django hashing + `AUTH_PASSWORD_VALIDATORS`, CSRF tokens are required on all POST forms (including POST-only logout), deactivated users (`is_active=False`) are denied sign-in, and `authenticate_with_throttle()` locks out repeated failures after **5 attempts for 10 minutes** (`LocMemCache`).
- **Production Headers (`config/settings/prod.py`)**: Enforces `DEBUG=False`, environment-sourced `SECRET_KEY`, `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_AGE=1800`, 1-year HSTS (`31536000` with subdomains + preload), `X_FRAME_OPTIONS="DENY"`, and `SECURE_CONTENT_TYPE_NOSNIFF=True`.
- **Exception Taxonomy & Logging**: `core/exceptions.py` defines `AppError` -> `SlotUnavailable`, `DuplicateBooking`, `InvalidTransition`, `PaymentMismatch`, `ReportNotAllowed`. Views handle domain errors with `messages.error` or form field errors; unhandled `AppError`s hit `AppErrorMiddleware`, log to `logs/error.log` (5 MB × 5 backups) and `logs/app.log` (5 MB × 3 backups), and render styled `400.html` without leaking stack traces. Raw passwords never appear in logs.

---

## 6. URL Surface & App Modules

| App / Module | URL Prefix | Named Routes | Responsibility |
|---|---|---|---|
| `config/` | `/` | `home`, `health`, `admin:*` | Settings (`base`/`dev`/`prod`), root URL routing, WSGI/ASGI, `/health/` readiness probe, error handlers |
| `core/` | — | — | Choices, custom exceptions, mixins, `AppErrorMiddleware`, rotating logs, currency/mobile helpers, `seed_demo` |
| `accounts/` | `/accounts/` | `register`, `login`, `logout`, `profile`, `patient_edit`, `history` | Custom `User` + `Patient`/`LabStaff` profiles, role-aware login routing & throttling, history |
| `catalog/` | `/catalog/` | `list`, `test_detail`, `package_detail`, `manage`, `test_create`/`update`/`delete`, `package_create`/`update`/`delete` | Diagnostic tests & packages catalog, search/filter, admin CRUD |
| `scheduling/` | `/scheduling/` | `manage`, `slot_create`, `slot_update`, `slot_delete` | Appointment time-slot creation and booking limit configuration |
| `booking/` | `/booking/` | `step1`, `cart_add`, `step2`, `step3`, `track`, `detail`, `cancel` | 4-step wizard, session cart, QR sample tracking (`sample_code` / `tracking_token`), lifecycle audit log |
| `booking/` (staff) | `/staff/` | `queue`, `scan`, `confirm`, `collect_sample`, `start_processing`, `complete`, `reschedule`, `assign_home_collection`, `settle_payment` | Staff daily queue, QR lookup, phlebotomist/ETA dispatch, state transitions, desk settlement |
| `payments/` | `/payments/` | `history`, `checkout`, `receipt`, `receipt_pdf` | Interactive sandbox gateway (`UPI`/`Card`/`NetBanking`/`Wallet`), patient transaction history, PDF receipts |
| `reports/` | `/reports/` | `upload`, `download`, `structured_pdf` | Structured test results & reference ranges, auto-generated `fpdf2` A4 PDF reports, secure downloads |
| `notifications/` | `/notifications/` | `list`, `send_reminders` | Email & SMS (`SMS_BACKEND`) delivery, 24h automated reminders (`send_reminders`), user alert center |
| `feedback/` | `/feedback/` | `create` | Patient post-report feedback ratings (1–5) & comments |
| `dashboard/` | `/dashboard/` | `index`, `revenue_export`, `patients`, `toggle_patient_active`, `staff`, `staff_create`, `toggle_staff_active`, `payments` | Daily/monthly analytics, 14-day & 6-month trends, CSV export, patient & staff onboarding, payments |

*(All **56** non-admin named URLs are mapped and continuously asserted by `test_security_matrix_covers_every_named_url` in [tests/test_security.py](tests/test_security.py).)*

---

## 7. Repository Layout

```text
.
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── Makefile
├── manage.py
├── pyproject.toml                  # Ruff (E,F,I,UP,B,DJ,SIM,D,C90 max=8), Black, Pytest, Coverage >=80%
├── conftest.py                     # Registers tests.conftest fixtures globally
├── README.md
├── config/
│   ├── asgi.py / wsgi.py / urls.py
│   └── settings/
│       ├── base.py                 # MySQL 8.0 base config, session age, LOGGING, auth validators
│       ├── dev.py                  # Dev settings + SQLite fallback + console email backend
│       └── prod.py                 # Hardened HTTPS/HSTS/cookies settings (DEBUG=False)
├── core/
│   ├── choices.py                  # Role, CollectionType, AppointmentStatus, PaymentMode/Status, Gender
│   ├── exceptions.py               # AppError hierarchy
│   ├── forms.py / validators.py / utils.py
│   ├── logging.py / middleware.py / mixins.py / views.py
│   └── management/commands/seed_demo.py
├── accounts/                       # models, managers, forms, selectors, services, views, urls, tests/
├── catalog/                        # models, forms, selectors, services, views, urls, tests/
├── scheduling/                     # models, forms, selectors, services, views, urls, tests/
├── booking/                        # cart, models, forms, selectors, services, tracking, tracking_views, validators, views, staff_views, urls, staff_urls, tests/
├── payments/                       # models, forms, selectors, services, pdf, views, urls, tests/
├── reports/                        # models, forms, services, pdf, validators, views, urls, tests/
├── notifications/                  # models, selectors, services, signals, sms, management/commands/, templates/mail/*.txt, views, urls, tests/
├── feedback/                       # models, forms, services, views, urls, tests/
├── dashboard/                      # selectors, analytics, views, urls, tests/
├── static/
│   ├── css/app.css                 # Palette variables, 44px touch targets, tabular-nums, reduced-motion, skeletons
│   └── js/
│       ├── app.js                  # Toasts, confirm modal, blur validation, filter skeletons
│       └── booking.js              # Home-address toggle, live INR total, single-submit guard
├── templates/
│   ├── base.html / home.html
│   ├── accounts/ booking/ catalog/ dashboard/ errors/ feedback/ partials/ payments/ reports/ scheduling/ staff/
├── docs/
│   ├── ARCHITECTURE.md             # Frozen architecture contract, invariants, ADRs
│   ├── DECISIONS.md                # Append-only implementation decision log (D-01–D-09)
│   └── RUNBOOK.md                  # MySQL provisioning, static collection, recovery procedures
├── requirements/
│   ├── base.txt / dev.txt / prod.txt
└── tests/
    ├── PROMPTS.md                  # Functional test prompt pack (T-3.1–T-3.7, T-4, T-7)
    ├── conftest.py / factories.py  # Pytest fixtures & FactoryBoy factories
    ├── test_e2e.py                 # T-4 full lifecycle test
    ├── test_security.py            # T-7 47-route security matrix, CSRF, XSS/SQLi, log hygiene, no-store
    └── test_ux_audit.py            # Zero-emoji, a11y landmarks, 44px rules, DEBUG=False 403/404 checks
```

---

## 8. Local Setup & Database Provisioning

### Prerequisites

- **Python 3.10+** (verified with Python 3.12.4)
- **MySQL 8.0** + `mysqlclient` system headers (or omit `.env` / set `DB_ENGINE=sqlite` to use the local SQLite development fallback)

### Quick Start

1. **Create and activate a virtual environment**:

   ```powershell
   # Windows PowerShell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   ```bash
   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install development dependencies & hooks**:

   ```bash
   pip install -r requirements/dev.txt
   pre-commit install
   ```

3. **Configure environment variables & database**:

   ```bash
   cp .env.example .env
   ```

   Provision MySQL 8.0 (see [docs/RUNBOOK.md](docs/RUNBOOK.md)):

   ```sql
   CREATE DATABASE lab_appointments CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'lab_app_user'@'127.0.0.1' IDENTIFIED BY '<STRONG_DB_PASSWORD>';
   GRANT ALL PRIVILEGES ON lab_appointments.* TO 'lab_app_user'@'127.0.0.1';
   FLUSH PRIVILEGES;
   ```

   *(To develop or run tests without MySQL, keep `.env` absent or set `DB_ENGINE=sqlite` so `config/settings/dev.py` uses `db.sqlite3`.)*

4. **Apply migrations, collect static files, and seed demo records**:

   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py seed_demo
   ```

5. **Start the local server**:

   ```bash
   python manage.py runserver
   ```

   Visit `http://127.0.0.1:8000/`.

### Production & Cloud Deployment (Railway / Render)

`Dockerfile` and `config/settings/prod.py` support Railway (`RAILWAY_PUBLIC_DOMAIN`, `MYSQL*`), Render (`RENDER_EXTERNAL_HOSTNAME`), MySQL 8.0 (`DB_*` or `MYSQL*`), WhiteNoise static serving, and the `/health/` readiness endpoint. Use `DJANGO_SETTINGS_MODULE=config.settings.prod` with real credentials supplied solely through environment variables, run `python manage.py collectstatic --noinput`, and schedule `python manage.py send_reminders --hours 24` cleanly as a cron/worker command.

---

## 9. Catalog Seeding & Account Provisioning

`python manage.py seed_demo` is **atomic and idempotent** (safe to run repeatedly). It provisions baseline sample structure without committing static credentials into the repository:

- **1 Admin**, **3 Lab Staff**, **5 Patients**
- **12 Diagnostic Tests**, **3 Bundled Health Packages**
- **14 Days of Time Slots** (4 windows/day: `08:00–08:30`, `09:00–09:30`, `10:30–11:00`, `15:00–15:30`, capacity `4` each)

No static passwords are stored in source control or documentation. Provide an initial password securely at runtime via environment variable or CLI flag:

```bash
SEED_DEMO_PASSWORD="<your-strong-local-password>" python manage.py seed_demo
# or omit env/flag to generate a random per-run password locally:
python manage.py seed_demo --show-credentials
```

In deployed environments, provision accounts via `python manage.py createsuperuser` and manage staff/patient onboarding directly inside `/dashboard/staff/` and `/accounts/register/`.

---

## 10. Quality Gates, Testing & Verification

### Running Checks

On Linux/macOS (`Makefile` installed):

```bash
make lint             # ruff check . && black --check .
make test             # pytest with >=80% branch+statement coverage fail-under
make coverage-strict  # >=90% coverage gate on */services.py, */selectors.py, */validators.py
make check            # runs lint + test + coverage-strict
```

On Windows PowerShell (without `make`):

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\black.exe --check .
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\coverage.exe report --include="*validators.py,*services.py,*selectors.py" --fail-under=90 --show-missing
```

### Verified Code & Test Baseline (SQLite dev DB)

- **Ruff & Black**: `All checks passed!` / `147 files would be left unchanged.`
- **Automated Test Suite (`pytest`)**: **`173 passed, 14 warnings`** (0 failed, 0 skipped; ran on `config.settings.dev` SQLite fallback), including:
  - Unit & invariant suites per app (`T-3.1`–`T-3.7`, QR tracking & lifecycle events, home phlebotomist ETA dispatch, structured results & `fpdf2` PDF reports/receipts, SMS/reminder idempotency, gateway channels & patient history, package-inclusive analytics & CSV export, login throttle, threaded slot race)
  - Full E2E chain (`T-4` in [tests/test_e2e.py](tests/test_e2e.py))
  - 56-route anonymous/wrong-role/owner permission sweep, CSRF rejection, password log hygiene, `/media/` block, XSS/SQLi input checks, and `no-store` cache headers (`T-7` in [tests/test_security.py](tests/test_security.py))
  - Zero-emoji, a11y landmarks, 44px touch targets, and `DEBUG=False` error page checks ([tests/test_ux_audit.py](tests/test_ux_audit.py))
- **Coverage**:
  - **Overall**: **`96.97%`** (`3,041` statements, `422` branches; gate `>= 80%`)
  - **Strict layer (`services.py`, `selectors.py`, `validators.py`)**: **`96.3%`** (`895` statements, `184` branches; gate `>= 90%`)
- **Live Browser & Manual Verification Notes**:
  - Verified on `http://127.0.0.1:8000/` across anonymous routes, patient booking wizard, staff console workflows, adversarial checks, admin dashboard KPIs, and `375x812` mobile viewport targets.
  - **Environment Checks Still Required Before Production Cutover**:
    1. Run `migrate`, `seed_demo`, and `pytest` against a provisioned **MySQL 8.0** database (local `MySQL92` instance lacked `lab` / passwordless `root` credentials).
    2. Run the 2-worker concurrency check (`gunicorn config.wsgi -w 2`) against **MySQL** on a Linux/POSIX host to verify cross-worker `select_for_update()` row locking (`gunicorn` cannot execute on Windows).

---

## 11. Related Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Layer rules, invariant register, permission matrix, error taxonomy, and ADRs.
- [docs/DECISIONS.md](docs/DECISIONS.md) — Chronological engineering decision log (`D-01`–`D-09`).
- [docs/RUNBOOK.md](docs/RUNBOOK.md) — Database provisioning, logging locations, and recovery steps.
- [tests/PROMPTS.md](tests/PROMPTS.md) — Functional test specifications (`T-3.1`–`T-3.7`, `T-4`, `T-7`).
