# Architecture — Lab Diagnostic Online Appointment System

Frozen contract. The agent reads this at the start of every session. If code and
this document disagree, this document wins and the code is the bug.

## 1. Layer map

| Layer | Owns | May import | Must not |
|---|---|---|---|
| `views.py` | HTTP, permissions, redirects, messages | forms, services, selectors, exceptions | touch `Model.objects`, contain branching business rules |
| `forms.py` | Field validation, widget choice, labels | models, validators | save anything, call services |
| `services.py` | Write operations, invariants, transactions | models, exceptions, selectors | return `HttpResponse`, read request |
| `selectors.py` | Read queries, prefetch tuning | models | write, mutate |
| `models.py` | Schema, `clean()`, cheap properties, `__str__` | core.choices | run queries in `save()`, send email |
| `signals.py` | Post-commit fan-out only | services, notifications | hold business logic |
| `templates/` | Presentation | — | compute, query |

Dependency direction is one-way: views → services/selectors → models. No cycles.
`core/` imports nothing from feature apps.

## 2. Module map

| App | Responsibility | SRS section |
|---|---|---|
| accounts | User, Patient, LabStaff, auth, profiles | 2.1, 3.1 |
| catalog | Test, TestPackage, browse, search | 2.3, 3.2 |
| scheduling | TimeSlot, capacity | 3.3 |
| booking | Cart, Appointment, AppointmentItem, SampleTrackingEvent, QR & home dispatch | 3.3, 4 |
| payments | Payment, sandbox gateway methods, transaction history, PDF receipts | 3.4 |
| reports | Report upload, structured parameters, reference ranges, A4 PDF reports | 3.5 |
| notifications | Email & SMS templates, reminders (`send_reminders`), audit log | 3.6 |
| feedback | Ratings, comments | 2.1 |
| dashboard | Daily/monthly analytics, booking trends, revenue CSV, user management | 3.7 |

## 3. Invariant register

Every invariant has exactly one enforcing layer and at least one test. No
invariant may be enforced only in a view or only in a template.

| # | Invariant | Enforced in | Test |
|---|---|---|---|
| I1 | `booked_count < max_bookings` at booking, under row lock | `booking/services.py` | T-3.3.2, T-3.3.3 |
| I2 | `total_amount` snapshotted, never recomputed | `booking/services.py` | T-3.3.7 |
| I3 | No booking on a past `slot_date` | `booking/services.py` | T-3.3.4 |
| I4 | `address` required for HOME_COLLECTION | `booking/models.py clean()` + form | T-3.3.5, T-3.3.6 |
| I5 | Only whitelisted status transitions | `booking/services.py ALLOWED_TRANSITIONS` | T-3.3.10 |
| I6 | Report only from PROCESSING; upload ⇒ REPORT_READY atomically | `reports/services.py` | T-3.5.1, T-3.5.2 |
| I7 | Payment amount == `total_amount` | `payments/services.py` | T-3.4.3 |
| I8 | Cancel of a PAID appointment ⇒ payment REFUNDED | `booking/services.py` | T-3.4.6 |
| I9 | Patients read only their own rows | `get_queryset()` in every patient view | T-7 |
| I10 | Exactly one of test/package per AppointmentItem | DB `CheckConstraint` | T-3.3.8 |

## 4. Permission matrix

| URL prefix | Anonymous | Patient | Staff | Admin |
|---|---|---|---|---|
| `/accounts/register/`, `/accounts/login/` | 200 | 302 home | 302 home | 302 home |
| `/catalog/` | 200 | 200 | 200 | 200 |
| `/booking/` | 302 | 200 own | 302 | 200 |
| `/staff/` | 302 | 403 | 200 | 200 |
| `/dashboard/` | 302 | 403 | 403 | 200 |
| `/reports/<pk>/download/` | 302 | 200 own | 200 | 200 |
| `/accounts/profile/` | 302 | 200 own | 200 own | 200 own |

`superuser` passes every role check. `RoleRequiredMixin` is the only mechanism.

## 5. Error taxonomy

```
AppError
├── SlotUnavailable      → 400 "That time slot just filled up. Pick another."
├── DuplicateBooking     → 400 "You already have this booking."
├── InvalidTransition    → 400 "This appointment is already <status>."
├── PaymentMismatch      → 400 "Payment amount does not match the total."
└── ReportNotAllowed     → 400 "A report needs a sample in processing."
```

Services raise these. Views catch these only. Everything else reaches
`AppErrorMiddleware` → logged at ERROR → styled 400 page. No bare `except`.
No `except Exception`. No silent `pass`.

## 6. Transaction boundaries

Atomic: `book_appointment`, `reschedule_appointment`, `cancel_appointment`,
`collect_sample`, `start_processing`, `upload_report`, `record_payment`.
Row lock: `TimeSlot.objects.select_for_update()` inside the booking atomic block.
Side effects: `transaction.on_commit(...)` for all email and notification writes.

## 7. ADR log

Format: `### ADR-nn — <title>` / Context / Decision / Consequence. Append only.

### ADR-01 — Session-backed booking cart
Context: wizard spans four requests.
Decision: cart lives in `request.session["cart"]`, not in the DB.
Consequence: abandoned carts leave no rows; a cart is lost on session expiry.

### ADR-02 — File validation in three places
Context: extensions alone are spoofable.
Decision: extension + MIME + size checked in the form validator, model
validator, and service.
Consequence: duplicated checks, but no single bypass point.

### ADR-03 — Price snapshot over live price
Context: catalog prices change.
Decision: `unit_price` and `total_amount` copied at booking time.
Consequence: appointments need no join to price history.

## 8. Phase → module map

P0 core/config · P1-P2 accounts · P3 catalog · P4 scheduling · P5 booking ·
P6 payments · P7 staff · P8 reports · P9 notifications · P10 feedback+dashboard ·
P11 UX · P12 hardening

## 9. Non-negotiables checklist for review

- [ ] No `Model.objects` in views
- [ ] No function over 40 lines, no module over 250
- [ ] No bare `except`
- [ ] Every service write inside `transaction.atomic()`
- [ ] Every protected view has an anonymous test and a wrong-role test
- [ ] Every public function has a docstring
- [ ] `make check` green
