# Operations Runbook — CityLab Diagnostics

## 1. Environments
- **Development / Local Tests**: `DJANGO_SETTINGS_MODULE=config.settings.dev`
  Uses MySQL 8.0 when `.env` provides database settings, or SQLite (`db.sqlite3`) when `DB_ENGINE=sqlite` or `.env` is absent.
- **Production**: `DJANGO_SETTINGS_MODULE=config.settings.prod`
  Enforces `DEBUG=False`, `SECRET_KEY` from environment, HSTS, secure session/CSRF cookies, `X_FRAME_OPTIONS=DENY`, WhiteNoise static serving, HTTPS proxy headers, and MySQL 8.0 (`STRICT_TRANS_TABLES`). Supports `RAILWAY_PUBLIC_DOMAIN` and `RENDER_EXTERNAL_HOSTNAME`.

## 2. Database Provisioning (MySQL 8.0)
```sql
CREATE DATABASE lab_appointments CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'lab_app_user'@'127.0.0.1' IDENTIFIED BY '<STRONG_DB_PASSWORD>';
GRANT ALL PRIVILEGES ON lab_appointments.* TO 'lab_app_user'@'127.0.0.1';
FLUSH PRIVILEGES;
```
Apply schema migrations and provision catalog/slots securely:
```bash
python manage.py migrate
SEED_DEMO_PASSWORD="<STRONG_INITIAL_PASSWORD>" python manage.py seed_demo
```

## 3. Automated Visit Reminders
Run via cron or Railway/Render scheduled worker:
```bash
python manage.py send_reminders --hours 24
```
Configure `SMS_BACKEND=webhook` and `SMS_WEBHOOK_URL` in environment variables to enable live SMS webhook delivery; leave `SMS_BACKEND=sandbox` for local/demo isolation.

## 4. Static Files & Production Check
```bash
python manage.py collectstatic --noinput
python manage.py check --deploy
```

## 5. Logging & Diagnostics
- General application events (`INFO`): `logs/app.log` (5 MB rotating, 3 backups).
- Exceptions, uncaught `AppError`s, and Email/SMS delivery errors (`ERROR`): `logs/error.log` (5 MB rotating, 5 backups).
- Never log raw passwords or payment secrets.

## 6. Common Recovery Procedures
- **Stuck login lockout**: Wait 10 minutes (`LOGIN_THROTTLE_SECONDS = 600`) or clear cache entry `login_fail:<username>`.
- **SMTP / SMS outage**: Bookings commit normally; failed rows appear in `notifications_notification` with `status='FAILED'` and error details in `logs/error.log`.
- **Deactivated patient or staff**: Admin reactivates accounts at `/dashboard/patients/` or `/dashboard/staff/`.
