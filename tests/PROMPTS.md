# Functional Test Prompts (Prompt C)

Execute one block per phase. Each block is a specification turned into pytest tests, then satisfied.

## T-3.1 PATIENT MANAGEMENT
1. Registration creates User(role=PATIENT) + Patient in one transaction;
   duplicate email and duplicate mobile both rejected with field errors.
2. Weak password rejected by validators; valid one hashes (not plaintext).
3. Profile edit by owner succeeds; by another patient returns 403.
4. Appointment history lists only own appointments, newest first.
5. Anonymous access to every /accounts/ URL except register/login → 302
   to login with ?next= preserved.

## T-3.2 CATALOG
1. Admin can create/edit/delete a test; patient cannot (403 on POST).
2. Inactive tests hidden from patient list, visible to admin.
3. Search by name and filter by category/sample_type return correct subsets.
4. Detail page shows price, sample type, fasting flag, report time.
5. Price ≤ 0 rejected. Duplicate test name rejected.

## T-3.3 BOOKING + SLOTS
1. Booking decrements available capacity by exactly 1.
2. Booking at max_bookings raises SlotUnavailable and creates nothing.
3. Concurrent bookings on the last seat: exactly one wins (threaded test).
4. Past slot_date rejected.
5. HOME_COLLECTION without address → form error; with address → stored.
6. LAB_VISIT with an address supplied → address cleared/ignored.
7. total_amount equals the sum of selected item prices, snapshotted;
   later price change does not alter an existing appointment.
8. Appointment with zero items rejected.
9. Double POST of the same wizard submit creates one appointment.
10. Patient can cancel own BOOKED/CONFIRMED appointment; cannot cancel
    another patient's; cancel after REPORT_READY is blocked.
11. Staff reschedule moves slot and re-checks capacity of the new slot.

## T-3.4 PAYMENTS
1. ONLINE_DEMO sets status PAID and stamps paid_at.
2. PAY_AT_LAB leaves status PENDING.
3. Payment amount ≠ total_amount raises PaymentMismatch.
4. Replaying the same idempotency_key creates no second payment.
5. Receipt page renders only for the owner and staff.
6. Cancelling a PAID appointment flips payment to REFUNDED.

## T-3.5 REPORTS
1. Upload allowed only when status is PROCESSING.
2. Upload sets appointment REPORT_READY and stores uploaded_by.
3. .exe rejected; .pdf/.png/.jpg accepted; >10 MB rejected.
4. Download requires auth; owner and staff get 200; other patient 403;
   anonymous 302.
5. Replacing an existing report keeps exactly one Report row.

## T-3.6 NOTIFICATIONS
1. Booking sends one email to the patient containing date, slot, and total.
2. Reschedule, status change, and report-ready each send one email.
3. Exactly one notification row is written per event.
4. Email failure (SMTP patched to raise) does not roll back the booking.

## T-3.7 ADMIN
1. Only ADMIN role reaches /dashboard/.
2. Daily bookings count matches the seeded data for that date.
3. Top-tests report orders by count desc and caps at 10.
4. Revenue summary sums only PAID payments.
5. Admin can deactivate a patient; deactivated user cannot log in.
6. Feedback list shows rating and comment, filterable by rating.

## T-4 WORKFLOW (end to end)
Single test walking the full chain: register → browse → book 2 tests →
pay → staff confirm → collect → process → upload → report ready → patient
downloads → patient leaves feedback → admin sees it in the dashboard.
Assert the status value after every step.

## T-7 SECURITY SWEEP
For every named URL in urls.py: assert anonymous → 302, wrong role → 403,
owner → 200 (or 302 on successful POST). One parametrized test, table-driven.
Plus: CSRF missing → 403; password field never appears in logs.
