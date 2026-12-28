<div align="center">

<h1>🧪 CityLab Diagnostics</h1>

<p><strong>Lab Diagnostic Online Appointment, Sample Tracking &amp; Reporting System</strong></p>

<p>
  End-to-end single-laboratory platform built for <strong>Patient → Lab Staff → Administrator</strong> with
  atomic <code>select_for_update()</code> slot locking, 4-step session booking, <strong>QR-based sample lifecycle tracking</strong>,
  structured results with <strong>A4 PDF reports &amp; receipts</strong>, and a live operations dashboard on <strong>Render + TiDB Cloud (MySQL-compatible TLS)</strong>.
</p>

<p>
  <a href="https://x-mega-lab-management-system.onrender.com/"><img src="https://img.shields.io/badge/Live_Demo-Render-0f766e?style=for-the-badge&logo=render&logoColor=white" alt="Live Demo on Render"/></a>
  <a href="https://drive.google.com/file/d/1_nGb8qxnz5qRbUypA6sj1GGNDAo5cwoV/view?usp=drive_link"><img src="https://img.shields.io/badge/Demo_Video-Google_Drive-4285F4?style=for-the-badge&logo=googledrive&logoColor=white" alt="Demo Video on Google Drive"/></a>
  <a href="https://x-mega-lab-management-system.onrender.com/health/"><img src="https://img.shields.io/badge/Health_Check-%2Fhealth%2F-16a34a?style=for-the-badge" alt="Health Check"/></a>
  <a href="docs/ARCHITECTURE.md"><img src="https://img.shields.io/badge/SRS-XMEGA_v1.0-0d9488?style=for-the-badge" alt="SRS XMEGA"/></a>
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12"/>
  <img src="https://img.shields.io/badge/Django-4.2_LTS-092E20?style=flat-square&logo=django&logoColor=white" alt="Django 4.2 LTS"/>
  <img src="https://img.shields.io/badge/MySQL_8.0-TiDB_Cloud_TLS-4479A1?style=flat-square&logo=mysql&logoColor=white" alt="MySQL 8.0 / TiDB Cloud"/>
  <img src="https://img.shields.io/badge/Bootstrap_5-Vanilla_JS-7952B3?style=flat-square&logo=bootstrap&logoColor=white" alt="Bootstrap 5"/>
  <img src="https://img.shields.io/badge/Docker-Gunicorn_+_WhiteNoise-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/Tests-180_Passed-16a34a?style=flat-square" alt="180 Tests Passed"/>
  <img src="https://img.shields.io/badge/Coverage-96.8%25-15803d?style=flat-square" alt="96.8% Coverage"/>
</p>

<p>
  <a href="#-live-deployments">Live App</a> ·
  <a href="#-product-showcase">Screenshots</a> ·
  <a href="#-architecture">Architecture</a> ·
  <a href="#-demo-accounts">Demo Logins</a> ·
  <a href="#-quick-start-local">Quick Start</a> ·
  <a href="#-verification--test-results">Tests</a> ·
  <a href="#-documentation">Docs</a>
</p>

<br/>

<img src="docs/screenshots/01-landing.png" alt="CityLab Diagnostics Public Landing Page" width="100%"/>

</div>

---

## ✨ Why CityLab Diagnostics?

| Real-World Lab Problem | How CityLab Solves It |
| :--- | :--- |
| **Overbooked slots & front-desk queues** | Every booking and reschedule runs inside `transaction.atomic()` with **`TimeSlot.objects.select_for_update()`** row locks and future-only slot checks (plus a 60-second duplicate-submit guard). |
| **Hidden prices & fasting confusion** | Transparent INR pricing with **`tabular-nums`**, sample type, turnaround hours, fasting pills, inline Quick View, and a **slide-over cart drawer** showing combined fasting advisories. |
| **Unclear sample progress after collection** | Every appointment generates a unique **`CLB-...` sample code** and **inline SVG QR token** (`segno`), tracking `Booked → Confirmed → Sample collected → Processing → Report ready → Completed` plus home-collection phlebotomist ETA. |
| **Unstructured paper reports & receipt loss** | Lab staff enter structured test parameters with reference ranges or upload validated files (`.pdf`/`.png`/`.jpg`, `<= 10 MB`, magic-byte checked) — auto-generating downloadable **A4 PDF reports & receipts** via `fpdf2`. |
| **Sensitive health data & role leakage** | Fail-closed **RBAC** (`PATIENT`, `STAFF`, `ADMIN`), **`/media/` unmounted** (files stream only via authorization-checked `FileResponse`), `no-store` cache headers, CSRF everywhere, and **5-attempt / 10-min login throttling**. |
| **Price drift after catalog updates** | `unit_price` and `total_amount` are **snapshotted at booking time** so future catalog edits never alter historical invoices, receipts, or revenue analytics. |

---

## 🌐 Live Deployments

| Service | Link | Status / Details |
| :--- | :--- | :--- |
| **Live Web App** | **[x-mega-lab-management-system.onrender.com](https://x-mega-lab-management-system.onrender.com/)** | Docker + Gunicorn + WhiteNoise on Render · TLS-secured TiDB Cloud MySQL |
| **Sign In & Demo Access** | **[`/accounts/login/`](https://x-mega-lab-management-system.onrender.com/accounts/login/)** | Role-aware routing + env-gated **Demo Login Credentials** box (`Use` 1-click fill) |
| **Test & Package Catalog** | **[`/catalog/`](https://x-mega-lab-management-system.onrender.com/catalog/)** | Public search, category/sample/fasting filters, Quick View, and bundled packages |
| **Account Registration** | **[`/accounts/register/`](https://x-mega-lab-management-system.onrender.com/accounts/register/)** | Self-registration with dynamic **Patient** / **Lab Staff** toggle |
| **Health Check** | **[`/health/`](https://x-mega-lab-management-system.onrender.com/health/)** | Container readiness probe (exempt from HTTPS redirect) |
| **Demo Video** | **[Google Drive Walkthrough](https://drive.google.com/file/d/1_nGb8qxnz5qRbUypA6sj1GGNDAo5cwoV/view?usp=drive_link)** | End-to-end walkthrough across Patient, Lab Staff, and Administrator flows |
| **GitHub Repository** | **[zaidshaikh987/X-Mega-Lab-Management-System](https://github.com/zaidshaikh987/X-Mega-Lab-Management-System)** | Full source, migrations, Docker setup, test suites, and SRS docs |

> **Note:** On Render's free tier, the very first request after idle sleep can take ~30–45 seconds to wake up.

---

## 📸 Product Showcase

Browse all **19 verified screenshots** in **[docs/screenshots/](docs/screenshots/README.md)**.

### Public Discovery & Role-Aware Authentication

| Portal Sign In (`/accounts/login/`) | Patient / Lab Staff Registration (`/accounts/register/`) |
| :---: | :---: |
| <img src="docs/screenshots/02-login.png" alt="Portal Sign In"/> | <img src="docs/screenshots/03-register-staff-toggle.png" alt="Lab Staff Registration Toggle"/> |
| <sub>Split-panel login with show/hide password toggle, throttling &amp; env-gated demo panel</sub> | <sub>Dynamic role toggle switching Patient profile fields and Lab designation cleanly</sub> |

| Diagnostic Catalog (`/catalog/`) | Quick-View Modal |
| :---: | :---: |
| <img src="docs/screenshots/04-catalog.png" alt="Diagnostic Catalog"/> | <img src="docs/screenshots/05-quick-view-modal.png" alt="Quick-View Modal"/> |
| <sub>12 diagnostic tests &amp; 3 health packages with fasting badges and INR pricing</sub> | <sub>Inspect preparation rules, turnaround time, and add/remove without leaving catalog</sub> |

### 4-Step Interactive Booking Wizard & Sandbox Payments

| Slide-Over Booking Cart Drawer | Step 2 — Slot &amp; Collection (`/booking/step-2/`) |
| :---: | :---: |
| <img src="docs/screenshots/06-cart-drawer.png" alt="Slide-Over Booking Cart Drawer"/> | <img src="docs/screenshots/07-booking-step2-slots.png" alt="Booking Wizard Step 2"/> |
| <sub>Session-backed cart with combined fasting advisory and live tabular total</sub> | <sub>Date chips + 30-minute windows displaying live remaining seat capacity</sub> |

| Step 3 — Review &amp; Confirm (`/booking/step-3/`) | Step 4 — Sandbox Payment Gateway |
| :---: | :---: |
| <img src="docs/screenshots/08-booking-step3-review.png" alt="Booking Wizard Step 3"/> | <img src="docs/screenshots/09-payment-gateway.png" alt="Sandbox Payment Gateway"/> |
| <sub>Snapshotted item totals, collection mode summary &amp; single-submit guard</sub> | <sub>UPI, Card, NetBanking, Digital Wallet simulation, or Pay at laboratory</sub> |

### Official Receipts, QR Sample Tracking & Structured PDF Reports

| Official Payment Receipt | QR Sample Code &amp; Lifecycle Timeline |
| :---: | :---: |
| <img src="docs/screenshots/10-payment-receipt.png" alt="Official Payment Receipt"/> | <img src="docs/screenshots/11-qr-sample-tracking.png" alt="QR Sample Tracking"/> |
| <sub>Transaction ID, itemized breakdown, print view &amp; downloadable A4 PDF receipt</sub> | <sub>Inline SVG QR label (<code>CLB-...</code>), timestamps &amp; home phlebotomist details</sub> |

| Structured Test Results &amp; PDF Downloads | Shareable Live QR Tracker (`/booking/track/<token>/`) |
| :---: | :---: |
| <img src="docs/screenshots/12-structured-results.png" alt="Structured Test Results"/> | <img src="docs/screenshots/13-live-tracker.png" alt="Live QR Tracker"/> |
| <sub>Observed values, visual reference-range bars &amp; authorized report download</sub> | <sub>Token-gated tracking link with phlebotomist ETA and copyable share link</sub> |

### Lab Staff Console & Administrator Operations Dashboard

| Lab Staff Queue (`/staff/`) | Admin Dashboard KPIs (`/dashboard/`) |
| :---: | :---: |
| <img src="docs/screenshots/14-staff-console.png" alt="Staff Appointment Queue"/> | <img src="docs/screenshots/15-admin-dashboard.png" alt="Admin Dashboard KPIs"/> |
| <sub>Live status counters, instant search filter, QR lookup, dispatch &amp; reminders</sub> | <sub>Daily/monthly bookings, paid revenue KPIs, filters &amp; CSV revenue export</sub> |

| 14-Day &amp; 6-Month Analytics | Top 10 Tests, Packages &amp; Feedback |
| :---: | :---: |
| <img src="docs/screenshots/16-admin-analytics.png" alt="Admin Analytics Charts"/> | <img src="docs/screenshots/17-admin-top-tests-feedback.png" alt="Top Tests and Feedback"/> |
| <sub>Interactive booking/revenue bar chart, payment mode &amp; collection mix</sub> | <sub>Package-inclusive test rankings, popular bundles &amp; rating-filtered reviews</sub> |

<details>
<summary><b>📱 View Mobile Responsive Screenshots (375×812)</b></summary>
<br/>

| Mobile Landing (`/`) | Mobile Catalog (`/catalog/`) |
| :---: | :---: |
| <img src="docs/screenshots/18-mobile-home.png" alt="Mobile Home Page" width="260"/> | <img src="docs/screenshots/19-mobile-catalog.png" alt="Mobile Catalog Page" width="260"/> |
| <sub>Single-column hero, full-width CTA &amp; 44px touch targets</sub> | <sub>Stacked search, dropdowns &amp; category filter pills</sub> |

</details>

---

## 🏗️ Architecture

### Layered Request Flow

One-way dependency graph across **10 focused Django apps** (`config/` holds wiring only; `core/` imports nothing from feature apps).

```mermaid
flowchart TD
    Req["HTTP Request (Browser / Mobile)"] --> MW["Security, CSRF, WhiteNoise & AppErrorMiddleware"]
    MW --> View["Thin CBV (views.py / staff_views.py) — RoleRequiredMixin + NeverCacheMixin"]
    View --> Form["Form Layer (forms.py) — AccessibleFormMixin"]
    View --> Sel["Selectors (selectors.py) — select_related / prefetch_related"]
    View --> Svc["Services (services.py) — transaction.atomic() + select_for_update()"]
    Form --> Val["Validators (validators.py) — Magic-Byte, Size & Capacity Guards"]
    Svc --> Val
    Svc --> Model["Models (models.py) — clean() + DB Constraints"]
    Sel --> Model
    Svc -->|"transaction.on_commit"| Sig["Signals (notifications/signals.py)"]
    Sig --> Notif["Email & SMS Dispatch + Audit Log"]
    Svc -.->|"raises AppError"| MW
    MW -->|"400 + logs/error.log"| Err["Styled Error Pages (400 / 403 / 404 / 500)"]
```

### Appointment Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> BOOKED: book_appointment (lock slot + snapshot INR)
    BOOKED --> CONFIRMED: confirm_appointment (staff)
    BOOKED --> CANCELLED: cancel_appointment (refunds PAID)
    CONFIRMED --> SAMPLE_COLLECTED: collect_sample (staff)
    CONFIRMED --> CANCELLED: cancel_appointment (refunds PAID)
    SAMPLE_COLLECTED --> PROCESSING: start_processing (staff)
    PROCESSING --> REPORT_READY: upload_report (atomic file + status)
    REPORT_READY --> COMPLETED: complete_appointment (staff)
    COMPLETED --> [*]
    CANCELLED --> [*]
```

### Core Data Model (12 SRS Tables + Tracking & Result Extensions)

```mermaid
erDiagram
    ACCOUNTS_USER ||--o| ACCOUNTS_PATIENT : "patient_profile"
    ACCOUNTS_USER ||--o| ACCOUNTS_LABSTAFF : "staff_profile"
    ACCOUNTS_USER ||--o{ REPORTS_REPORT : "uploaded_by"
    ACCOUNTS_USER ||--o{ NOTIFICATIONS_NOTIFICATION : "receives"
    ACCOUNTS_LABSTAFF ||--o{ BOOKING_APPOINTMENT : "assigned_staff"
    ACCOUNTS_PATIENT ||--o{ BOOKING_APPOINTMENT : "books"
    SCHEDULING_TIMESLOT ||--o{ BOOKING_APPOINTMENT : "assigns"
    CATALOG_TEST }o--o{ CATALOG_TESTPACKAGE : "tests"
    BOOKING_APPOINTMENT ||--|{ BOOKING_APPOINTMENTITEM : "items"
    CATALOG_TEST ||--o{ BOOKING_APPOINTMENTITEM : "test (nullable)"
    CATALOG_TESTPACKAGE ||--o{ BOOKING_APPOINTMENTITEM : "package (nullable)"
    BOOKING_APPOINTMENT ||--o{ BOOKING_SAMPLETRACKINGEVENT : "timeline"
    BOOKING_APPOINTMENT ||--o| PAYMENTS_PAYMENT : "payment"
    BOOKING_APPOINTMENT ||--o| REPORTS_REPORT : "report"
    REPORTS_REPORT ||--o{ REPORTS_REPORTPARAMETER : "parameters"
    BOOKING_APPOINTMENT ||--o| FEEDBACK_FEEDBACK : "feedback"
```

### Key Features by Role

| Role | Capabilities |
| :--- | :--- |
| **Patient** (`PATIENT`) | Register/edit profile; browse, search & filter tests and health packages; inspect sample type, fasting rules & turnaround times; persistent 4-step booking wizard (`Lab visit` or `Home collection` with address validation); interactive sandbox payment (`UPI`/`Card`/`NetBanking`/`Wallet`/`Pay at lab`); payment history & PDF receipts; live QR tracking & phlebotomist ETA; structured results & authorized PDF report downloads; alert center; 1–5 star feedback. |
| **Lab Staff** (`STAFF`) | Self-register with designation or be onboarded by Admin; daily appointment queue with `?all=1`, date, status & instant search filters; QR/sample-code lookup (`/staff/track/`); assign phlebotomist & ETA; confirm/reschedule appointments with live capacity checks; settle `Pay at lab` payments; progress sample states (`Booked → Confirmed → Sample collected → Processing → Completed`); upload validated report files or structured parameter results; trigger 24-hour visit reminders. |
| **Administrator** (`ADMIN`) | Full CRUD for tests & bundled packages (`ProtectedError`-safe deletion); time-slot creation & `max_bookings` caps; KPI & analytics dashboard (`/dashboard/`) with 14-day & 6-month trends, package-inclusive top-10 tests, popular packages, payment/collection breakdown, CSV revenue export & rating-filtered feedback; patient/staff account management (activate/deactivate & onboard staff); filterable payment ledger. |

### Key Architecture & Security Highlights

- **Strict Layering**: `views.py` never runs `Model.objects` queries; `services.py` owns atomic writes & typed dataclasses; `selectors.py` owns optimized reads; `templates/` perform zero business calculations.
- **Dual-Mode Concurrency Guard (`D-07`)**: Uses `TimeSlot.objects.select_for_update()` inside `transaction.atomic()` for MySQL/TiDB row locks, plus an in-process per-slot `threading.Lock` fallback only when `connection.vendor == "sqlite"`.
- **Protected Media Streaming**: `MEDIA_URL` is **not** wired into `config/urls.py` (`/media/...` returns `404`). Reports stream exclusively via `ReportDownloadView` after ownership/role checks, and uploads validate extension, size (`1 B – 10 MB`), MIME, and magic-byte signatures (`MZ`, `\x7fELF`, `<html`, `<script`).
- **TiDB Cloud Compatibility**: Split `0002` migrations separate column creation (`AddField`) from index/foreign-key constraints (`AlterField`) for clean DDL execution on TiDB Cloud MySQL-compatible clusters with TLS (`DB_SSL_CA`).
- **Zero Static Secrets (`D-14`)**: No passwords are committed to source, seed scripts, or documentation. `seed_demo` resolves credentials from `--password`, `SEED_DEMO_PASSWORD`, or a random per-run string, and syncs existing demo users whenever an explicit password is provided.

### Deliberate Scope Exclusions (SRS §10–§11)

This application targets a **single diagnostic laboratory** and intentionally excludes automated medical diagnosis/result interpretation, direct analyzer hardware integration, live merchant payment settlement, multi-branch support, chat, coupons, and insurance billing. SMS defaults to safe `sandbox` logging unless `SMS_WEBHOOK_URL` is configured.

---

## 🔑 Demo Accounts

> **Zero hardcoded passwords in this repository (`D-14`).**
> On the live Render deployment, visit **[`/accounts/login/`](https://x-mega-lab-management-system.onrender.com/accounts/login/)** to use the **env-gated Demo Login Credentials** panel (enabled via `SHOW_DEMO_CREDENTIALS=True`) with one-click **Use** buttons.

| Role | Seeded Email | Landing Workspace | Capabilities |
| :--- | :--- | :--- | :--- |
| **Patient** | `patient1@citylab.test` *(also `patient2`–`patient5`)* | `/` | Browse catalog, book 4-step wizard, demo pay, track QR sample, download PDF reports, submit feedback |
| **Lab Staff** | `staff1@citylab.test` *(also `staff2`–`staff3`)* | `/staff/` | Daily queue, QR lookup, assign home ETA, confirm/reschedule, settle desk payment, upload reports |
| **Administrator** | `admin@citylab.test` | `/dashboard/` | Analytics KPIs, CSV export, catalog/package/slot CRUD, manage patients/staff, payments & feedback |

To set or sync the demo account password locally:

```bash
SEED_DEMO_PASSWORD="<your-strong-password>" python manage.py seed_demo
# or auto-generate a random per-run password locally:
python manage.py seed_demo --show-credentials
```

---

## 🚀 Quick Start (Local)

**Prerequisites:** Python `3.10+` *(verified on `3.12.4`)*, MySQL `8.0` *(optional locally — `config/settings/dev.py` falls back to SQLite when `DB_ENGINE=sqlite` or `.env` is absent)*.

```bash
git clone https://github.com/zaidshaikh987/X-Mega-Lab-Management-System.git
cd X-Mega-Lab-Management-System

# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1

# 2. Install dev dependencies & pre-commit hooks
pip install -r requirements/dev.txt
pre-commit install

# 3. Copy environment template (keep absent or set DB_ENGINE=sqlite for quick SQLite run)
cp .env.example .env

# 4. Migrate, collect static assets, and seed demo catalog & accounts
python manage.py migrate
python manage.py collectstatic --noinput
SEED_DEMO_PASSWORD="<your-local-password>" python manage.py seed_demo

# 5. Start development server with optional demo login box
SHOW_DEMO_CREDENTIALS=True SEED_DEMO_PASSWORD="<your-local-password>" python manage.py runserver
```

| Endpoint | Local URL |
| :--- | :--- |
| Home Portal | `http://127.0.0.1:8000/` |
| Tests & Packages | `http://127.0.0.1:8000/catalog/` |
| Sign In (+ Demo Panel) | `http://127.0.0.1:8000/accounts/login/` |
| Register (Patient / Lab Staff) | `http://127.0.0.1:8000/accounts/register/` |
| Staff Console | `http://127.0.0.1:8000/staff/` |
| Admin Dashboard | `http://127.0.0.1:8000/dashboard/` |
| Health Probe | `http://127.0.0.1:8000/health/` |

---

## 🧰 Tech Stack & Repository Layout

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python `3.12`, Django `4.2.16` LTS, `django-environ`, `mysqlclient 2.2.4` |
| **Database** | MySQL `8.0` / TiDB Cloud (TLS `VERIFY_IDENTITY`, `utf8mb4`, `STRICT_TRANS_TABLES`) · SQLite dev fallback |
| **Frontend** | Django Templates, HTML5, CSS3 (custom teal design tokens), Bootstrap 5, Vanilla JS (zero React/HTMX/Alpine) |
| **PDF & QR** | `fpdf2 2.8.2` (A4 reports & receipts), `segno 1.6.1` (inline SVG QR labels), `Pillow 10.4.0` |
| **Production** | Docker (`python:3.12-slim`), Gunicorn `23.0.0`, WhiteNoise `6.8.2`, Render, TiDB Cloud |
| **Quality** | Ruff (`E,F,I,UP,B,DJ,SIM,D,C90 max=8`), Black, Pytest, `pytest-cov`, FactoryBoy, Freezegun, Pre-commit |

```text
.
├── config/           # settings/{base,dev,prod}.py · urls.py · wsgi.py · asgi.py
├── core/             # choices, exceptions, mixins, middleware, logging, validators, seed_demo
├── accounts/         # User, Patient, LabStaff, role-aware auth/throttle, Patient/Staff registration
├── catalog/          # Test, TestPackage, search/filter, Quick View, admin CRUD
├── scheduling/       # TimeSlot, capacity properties, admin slot management
├── booking/          # Session cart, 4-step wizard, atomic booking, staff queue, QR tracking & ETA
├── payments/         # Sandbox gateway (UPI/Card/NetBanking/Wallet/Cash), history, PDF receipts
├── reports/          # Validated uploads, structured parameters, reference ranges, A4 PDF reports
├── notifications/    # Email templates, SMS sandbox/webhook, post-commit signals, 24h reminders
├── feedback/         # Post-report 1–5 star ratings & comments
├── dashboard/        # Analytics KPIs, 14-day/6-month trends, CSV export, patient/staff admin
├── templates/        # base.html, home.html, partials/, role templates, styled 400/403/404/500
├── static/           # css/app.css (custom tokens, 44px targets, tabular-nums) · js/{app,booking}.js
├── tests/            # PROMPTS.md, conftest.py, factories.py, test_e2e.py, test_security.py, test_ux_audit.py
├── docs/             # ARCHITECTURE.md, DECISIONS.md, RUNBOOK.md, screenshots/ (19 verified captures)
├── requirements/     # base.txt, dev.txt, prod.txt
├── Dockerfile        # Collects static, runs migrate + seed_demo, starts Gunicorn (2 workers)
├── Makefile          # install, fmt, lint, test, coverage-strict, check, migrate, seed, run
└── pyproject.toml    # Ruff, Black, Pytest & Coverage gates (>=80% overall, >=90% strict)
```

---

## ⚙️ Environment Variables & Deployment

<details>
<summary><b>Expand complete environment variable reference</b></summary>
<br/>

| Group | Variable | Required | Default / Notes |
| :--- | :--- | :---: | :--- |
| **Core Django** | `DJANGO_SETTINGS_MODULE` | **Yes** | `config.settings.dev` \| `config.settings.prod` |
| | `SECRET_KEY` | **Yes (prod)** | Random 50+ char string |
| | `DEBUG` | No | `False` in prod (`True` in dev) |
| | `ALLOWED_HOSTS` | Prod | Comma-separated hosts (`RENDER_EXTERNAL_HOSTNAME` & `RAILWAY_PUBLIC_DOMAIN` auto-added) |
| | `CSRF_TRUSTED_ORIGINS` | Prod | Auto-includes `https://<platform-host>` |
| **Database** | `DB_HOST` / `MYSQLHOST` | **Yes (prod)** | MySQL 8.0 or TiDB Cloud host |
| | `DB_PORT` / `MYSQLPORT` | No | `3306` (`4000` for TiDB Cloud) |
| | `DB_NAME` / `MYSQLDATABASE` | **Yes (prod)** | `lab_appointments` |
| | `DB_USER` / `MYSQLUSER` | **Yes (prod)** | Database user |
| | `DB_PASSWORD` / `MYSQLPASSWORD` | **Yes (prod)** | Database password |
| | `DB_SSL_CA` | For TLS | `/etc/ssl/certs/ca-certificates.crt` (enables `VERIFY_IDENTITY` TLS) |
| | `DB_ENGINE` | Dev only | Set `sqlite` to force local SQLite fallback |
| **Demo Access** | `SEED_DEMO_PASSWORD` | Optional | Password assigned/synced to seeded demo accounts by `seed_demo` |
| | `SHOW_DEMO_CREDENTIALS` | Optional | `False` (default); set `True` to show 1-click demo panel on `/accounts/login/` |
| | `DEMO_LOGIN_PASSWORD` | Optional | Defaults to `SEED_DEMO_PASSWORD` when omitted |
| **Email & SMS** | `EMAIL_BACKEND` | No | `django.core.mail.backends.smtp.EmailBackend` (console in dev) |
| | `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USE_TLS` | No | `smtp.gmail.com` / `587` / `True` |
| | `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | For SMTP | Gmail App Password or SMTP credentials |
| | `DEFAULT_FROM_EMAIL` | No | `lab@example.test` |
| | `SMS_BACKEND` / `SMS_WEBHOOK_URL` | No | `sandbox` (default) / optional external webhook |

</details>

<details>
<summary><b>Expand Render + TiDB Cloud Docker deployment guide</b></summary>
<br/>

1. **TiDB Cloud Starter (`$0/month`, MySQL-compatible):**
   - Create a Starter cluster, allow `0.0.0.0/0` under **Networking**, and run in **SQL Editor**:
     ```sql
     CREATE DATABASE IF NOT EXISTS lab_appointments CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
     ```
2. **Render Docker Web Service:**
   - Connect `zaidshaikh987/X-Mega-Lab-Management-System` (`main`), set **Runtime = Docker**, leave Build/Start commands blank ([`Dockerfile`](Dockerfile) handles `collectstatic`, `migrate`, `seed_demo`, and `gunicorn --workers 2`).
   - Set environment variables: `DB_HOST`, `DB_PORT=4000`, `DB_NAME=lab_appointments`, `DB_USER`, `DB_PASSWORD`, `DB_SSL_CA=/etc/ssl/certs/ca-certificates.crt`, `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY`, and optionally `SEED_DEMO_PASSWORD` + `SHOW_DEMO_CREDENTIALS=True`.
3. **Optional Scheduled Reminders:**
   - Run `python manage.py send_reminders --hours 24` as a scheduled job/cron.

</details>

---

## ✅ Verification & Test Results

| Gate / Suite | Command | Result |
| :--- | :--- | :--- |
| **Ruff Lint** | `ruff check .` | `All checks passed!` (`E,F,I,UP,B,DJ,SIM,D,C90 max=8`) |
| **Black Formatting** | `black --check .` | `148 files would be left unchanged.` |
| **Pytest Full Suite** | `pytest` | **`180 passed`** (`14 warnings`, `0` failed, `0` skipped) |
| **Overall Coverage** | `pytest` (`>= 80%` gate) | **`96.80%`** (`3,239` statements, `482` branches) |
| **Strict Layer Coverage** | `make coverage-strict` (`>= 90%` gate) | **`96.3%`** (`899` statements, `188` branches on `services`/`selectors`/`validators`) |
| **Security Matrix (`T-7`)** | `tests/test_security.py` | **56/56 named routes** checked (anonymous `302`, wrong-role `403`, owner `200`/`302`, CSRF, XSS/SQLi, `/media/` block, `no-store`) |
| **Migrations & Drift** | `manage.py makemigrations --check --dry-run` | `No changes detected` (TiDB Cloud DDL verified on live deploy) |

> **Latest Run Note:** The full `180 passed` / `96.80%` coverage run passed on commit `fcd7c62`. Subsequent commits `bf490f4` (`seed_demo` password sync) and `15ab726` (TiDB `0002` migration split) were verified with `ruff`, `black --check`, `makemigrations --check --dry-run`, `core/tests/test_core.py` (`16 passed`), and live Render + TiDB Cloud deployment.

---

## 📚 Documentation

| Document | What's Inside |
| :--- | :--- |
| **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** | Frozen layer rules, invariant register (`I1`–`I10`), permission matrix, error taxonomy & ADRs |
| **[docs/DECISIONS.md](docs/DECISIONS.md)** | Append-only engineering decision log (`D-01`–`D-15`) |
| **[docs/RUNBOOK.md](docs/RUNBOOK.md)** | MySQL provisioning, static collection, rotating log locations & recovery procedures |
| **[docs/screenshots/](docs/screenshots/README.md)** | Full gallery of **19 verified screenshots** (desktop & `375px` mobile) |
| **[tests/PROMPTS.md](tests/PROMPTS.md)** | Functional test specifications (`T-3.1`–`T-3.7`, `T-4` E2E, `T-7` security sweep) |

---

<div align="center">

<sub>Built for <strong>XMEGA SRS v1.0</strong> — Lab Diagnostic Online Appointment System (CityLab Diagnostics)</sub>

</div>
