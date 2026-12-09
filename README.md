# Lab Diagnostic Online Appointment System (CityLab Diagnostics)

Django 4.2 LTS appointment, sample tracking, payment, report delivery, and analytics platform for a single diagnostic laboratory.

## Roles
- **Patient**: Register, browse/filter tests and packages, book lab-visit or home-collection appointments via a 4-step session wizard, choose online demo payment or pay-at-lab, view receipts, download lab reports, cancel eligible bookings, and leave feedback.
- **Lab Staff**: Manage the daily appointment queue, confirm/reschedule bookings, progress sample workflow (`BOOKED` -> `CONFIRMED` -> `SAMPLE_COLLECTED` -> `PROCESSING` -> `REPORT_READY` -> `COMPLETED`), settle pay-at-lab payments, and upload signed reports.
- **Administrator**: Manage catalog tests and health packages, configure time slots, inspect operational metrics (daily bookings, paid revenue, top 10 tests, filtered feedback), and activate/deactivate patient accounts.

## Local Setup (Clean Checkout)

1. Create and activate a virtual environment (Python 3.10+):
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements/dev.txt
   pre-commit install
   ```
3. Configure `.env` from `.env.example` and provision MySQL 8.0:
   ```bash
   cp .env.example .env
   ```
   Create the `lab_appointments` database and `lab` user in MySQL 8.0 (see [docs/RUNBOOK.md](docs/RUNBOOK.md)).
   *(For local development without MySQL, set `DB_ENGINE=sqlite` or omit `.env` to fall back to SQLite in `config/settings/dev.py`.)*
4. Migrate and seed demo data (idempotent):
   ```bash
   python manage.py migrate
   python manage.py seed_demo
   ```
5. Run the development server:
   ```bash
   python manage.py runserver
   ```

## Demo Credentials (created by `seed_demo`)
Password for all demo accounts: `LabDemo9Password`
- Admin: `admin@citylab.test`
- Staff: `staff1@citylab.test`, `staff2@citylab.test`, `staff3@citylab.test`
- Patients: `patient1@citylab.test` through `patient5@citylab.test`

## Quality Gates
```bash
ruff check .
black --check .
pytest
coverage report --include="*validators.py,*services.py,*selectors.py" --fail-under=90 --show-missing
```
