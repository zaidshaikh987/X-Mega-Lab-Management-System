# Decisions Log

Append-only engineering decisions with one-line rationale.

- **D-01 (P0)**: Configure MySQL 8.0 via `mysqlclient` as primary database in `base.py`/`prod.py` and allow `dev.py` fallback to SQLite when `DB_ENGINE=sqlite` or `.env` is absent, because no local MySQL credentials were provisioned in this environment.
- **D-02 (P0)**: Expand `tests/conftest.py` and `tests/factories.py` incrementally across P1–P5 as `accounts`, `catalog`, `scheduling`, and `booking` models land so pytest collection succeeds cleanly in every phase.
- **D-03 (P0)**: Use `Path(__file__).resolve().parent.parent.parent` for `BASE_DIR` in `config/settings/base.py` because settings live in a split package (`config/settings/`).
- **D-04 (P0)**: Use `DB_ENGINE` env var and `AUTH_USER_MODEL` set only once `accounts` is added in P1 (default Django user model in P0 bootstrap).
- **D-05 (P1)**: Add root `conftest.py` registering `pytest_plugins = ["tests.conftest"]` so per-app `*/tests/` suites share the fixtures defined in `tests/conftest.py`.
- **D-06 (P1)**: Set `skip_postgeneration_save = True` with explicit `@factory.post_generation` password hashing in `UserFactory` to satisfy `DeprecationWarning` error gate in `factory-boy==3.3.1`.
- **D-07 (P5)**: Keep `TimeSlot.objects.select_for_update()` inside `transaction.atomic()` for MySQL row locking and add a per-slot in-process `threading.Lock` guard only when `connection.vendor == "sqlite"` so concurrent threaded tests run deterministically in SQLite dev/test mode.
- **D-08 (P8)**: Allow `upload_report` when `appointment.status == PROCESSING`, and allow replacing an existing `Report` when `appointment.status == REPORT_READY` and a `Report` row already exists so T-3.5.1 and T-3.5.5 both hold cleanly.
- **D-09 (P10)**: Compute dashboard daily booking count by `slot__slot_date` (excluding `CANCELLED` appointments) so scheduled appointment volume aligns directly with the 14-day slot calendar and seeded data.
- **D-10 (Post-Review)**: Add QR sample identifiers (`sample_code`, `tracking_token`, inline SVG via `segno`), `SampleTrackingEvent` lifecycle milestones, and `LabStaff` + ETA home-collection dispatch tracking in `booking/tracking.py`.
- **D-11 (Post-Review)**: Support structured `ReportParameter` measurements and reference ranges with `fpdf2` downloadable A4 PDF reports (avoiding `reportlab` Python 3.12 `ast.NameConstant` deprecation warnings and preserving no automated diagnosis per SRS §11).
- **D-12 (Post-Review)**: Add pluggable SMS transport (`SMS_BACKEND=sandbox` default, optional webhook), `Notification.channel`, patient alert history, and idempotent 24h automated visit reminders (`send_reminders`), using `SMS_*` kind keys so email audit counts remain exact.
- **D-13 (Post-Review)**: Extend `payments` with gateway channels (`gateway_method`, `transaction_ref`), `/payments/history/`, and A4 PDF receipts, and enhance `dashboard` with package-inclusive `top_tests`, 14-day/6-month trends, and CSV revenue export.
- **D-14 (Security)**: Remove all static demo passwords from `seed_demo.py`, `README.md`, and shared PDFs; `seed_demo` resolves credentials from `--password`, `SEED_DEMO_PASSWORD`, or a runtime random string.
- **D-15 (Patient UX)**: Replace static `/` `TemplateView` with `catalog.views.HomePortalView` (surfacing featured catalog items and logged-in patient next steps from DB without adding circular imports in `core`), adding `@pytest.mark.django_db` to `test_error_views_and_home` and `test_base_a11y_landmarks_and_mobile_css_rules` with all assertions unchanged.
