# CityLab Diagnostics — Screenshot Gallery

Visual walkthrough of the redesigned **Lab Diagnostic Online Appointment System** across all three roles (**Patient**, **Lab Staff**, **Administrator**) and mobile (`375px`) viewports.

> All captures are password-free and reflect seeded demo structure without exposing static credentials.

| # | Screenshot | Route | Description |
| :---: | :--- | :--- | :--- |
| 01 | [01-landing.png](01-landing.png) | `/` | Public landing hero, instant test search, fasting/category pills, and popular packages |
| 02 | [02-login.png](02-login.png) | `/accounts/login/` | Split-panel portal sign-in with show/hide password toggle |
| 03 | [03-register-staff-toggle.png](03-register-staff-toggle.png) | `/accounts/register/` | Role-aware account registration (`Patient` / `Lab Staff` toggle with live field switching) |
| 04 | [04-catalog.png](04-catalog.png) | `/catalog/` | Diagnostic test grid with INR tabular pricing, fasting badges, and quick actions |
| 05 | [05-quick-view-modal.png](05-quick-view-modal.png) | `/catalog/` | Inline quick-view modal showing price, fasting flag, report turnaround, and cart action |
| 06 | [06-cart-drawer.png](06-cart-drawer.png) | `/catalog/` | Slide-over booking cart drawer with fasting advisory and live INR total |
| 07 | [07-booking-step2-slots.png](07-booking-step2-slots.png) | `/booking/step-2/` | 4-step wizard slot picker showing open 30-minute windows and remaining seat counts |
| 08 | [08-booking-step3-review.png](08-booking-step3-review.png) | `/booking/step-3/` | Final booking review with collection summary and snapshotted itemized prices |
| 09 | [09-payment-gateway.png](09-payment-gateway.png) | `/payments/<id>/checkout/` | Interactive sandbox payment selector (`UPI`, `Card`, `NetBanking`, `Wallet`, `Pay at lab`) |
| 10 | [10-payment-receipt.png](10-payment-receipt.png) | `/payments/<id>/receipt/` | Official itemized receipt with transaction ID, print action, and PDF receipt download |
| 11 | [11-qr-sample-tracking.png](11-qr-sample-tracking.png) | `/booking/<id>/` | Inline SVG QR sample label (`CLB-...`), lifecycle timeline, and home-collection dispatch |
| 12 | [12-structured-results.png](12-structured-results.png) | `/booking/<id>/#results` | Structured test measurements with visual reference range bars and PDF downloads |
| 13 | [13-live-tracker.png](13-live-tracker.png) | `/booking/track/<token>/` | Shareable token-gated live QR sample tracker and phlebotomist ETA view |
| 14 | [14-staff-console.png](14-staff-console.png) | `/staff/` | Staff daily queue with live KPI counters, instant client filter, QR lookup, and reminders |
| 15 | [15-admin-dashboard.png](15-admin-dashboard.png) | `/dashboard/` | Admin operations header, date/month/rating filters, KPI cards, and CSV revenue export |
| 16 | [16-admin-analytics.png](16-admin-analytics.png) | `/dashboard/` | Interactive 14-day booking/revenue chart, 6-month summary, payment & collection mix |
| 17 | [17-admin-top-tests-feedback.png](17-admin-top-tests-feedback.png) | `/dashboard/` | Package-inclusive top 10 booked tests, popular health packages, and patient feedback |
| 18 | [18-mobile-home.png](18-mobile-home.png) | `/` (`375px`) | Mobile-first single-column landing screen with touch-friendly filter pills |
| 19 | [19-mobile-catalog.png](19-mobile-catalog.png) | `/catalog/` (`375px`) | Mobile catalog search, filter controls, and stacked test discovery |
