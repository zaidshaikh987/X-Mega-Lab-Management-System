# Operations Runbook — CityLab Diagnostics

## 1. Environments
- **Development / Local Tests**: `DJANGO_SETTINGS_MODULE=config.settings.dev`
  Uses MySQL 8.0 when `.env` provides database settings, or SQLite (`db.sqlite3`) when `DB_ENGINE=sqlite` or `.env` is absent.
- **Production**: `DJANGO_SETTINGS_MODULE=config.settings.prod`
  Enforces `DEBUG=False`, `SECRET_KEY` from environment, HSTS, secure session/CSRF cookies, `X_FRAME_OPTIONS=DENY`, and MySQL 8.0 (`STRICT_TRANS_TABLES`).

## 2. Database Provisioning (MySQL 8.0)
```sql
CREATE DATABASE lab_appointments CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'lab'@'127.0.0.1' IDENTIFIED BY 'lab';
GRANT ALL PRIVILEGES ON lab_appointments.* TO 'lab'@'127.0.0.1';
FLUSH PRIVILEGES;
```
Apply schema migrations and seed initial catalog/slots:
```bash
python manage.py migrate
python manage.py seed_demo
```

## 3. Static Files & Production Check
```bash
python manage.py collectstatic --noinput
python manage.py check --deploy
```

## 4. Logging & Diagnostics
- General application events (`INFO`): `logs/app.log` (5 MB rotating, 3 backups).
- Exceptions, uncaught `AppError`s, and SMTP delivery errors (`ERROR`): `logs/error.log` (5 MB rotating, 5 backups).
- Never log raw passwords or payment secrets.

## 5. Common Recovery Procedures
- **Stuck login lockout**: Wait 10 minutes (`LOGIN_THROTTLE_SECONDS = 600`) or clear cache entry `login_fail:<username>`.
- **SMTP outage**: Bookings commit normally; failed notification rows appear in `notifications_notification` with `status='FAILED'` and error details in `logs/error.log`.
- **Deactivated patient**: Admin reactivates the account at `/dashboard/patients/`.
