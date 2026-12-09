# Prompt Pack Reference

Stored reference for the master build prompt, autonomous loop protocol, functional test prompts, quality gates (D–G), and fix template (H).

## Prompt A — Master Build Prompt Summary
- Stack: Python 3.10+, Django 4.2 LTS, MySQL 8.0 via mysqlclient, Bootstrap 5, vanilla JS only, Django templates.
- Roles: Patient, Lab Staff, Administrator.
- Constraints: Thin views, services for writes (`transaction.atomic()`), selectors for reads, custom `AppError` hierarchy, <= 250 lines/module, <= 40 lines/function, <= 5 params/function, ruff + black + pytest + coverage gates (90% on services/selectors/validators, 80% overall).
- Phases: P0..P12, one commit per phase.

## Prompt B — Autonomous Loop Protocol
1. State phase, SRS bullets, and test IDs from `tests/PROMPTS.md`.
2. Write failing tests first. Confirm failure for the right reason.
3. Implement until green.
4. Run full gate: ruff, black --check, pytest, coverage.
5. Fix up to 3 iterations; on 4th failure stop/record blocker in `docs/DECISIONS.md`.
6. Run regression slice for all earlier phases.
7. Commit with conventional commit message.
8. Emit interval report.
9. After P12, run full suite 3 times consecutively before declaring complete.

## Prompt D — Code Quality Gate
- No view >40 lines, no module >250 lines.
- No `Model.objects` in views where a selector exists.
- No bare `except`, `pass`-only handler, or `except Exception`.
- Every multi-write operation inside `transaction.atomic()`.
- No business logic in templates, signals, or `save()`.
- Docstring on every public function/class.
- Domain naming only; no duplicated 5+ line blocks; `select_related`/`prefetch_related` on list views.

## Prompt E — Error Handling Audit
- Services raise specific `core.exceptions` subclasses.
- Views catch only expected domain exceptions; others bubble to `AppErrorMiddleware` / 500 handler.
- Actionable messages; `appointment_id` or `user_id` in structured logs.
- No traceback when `DEBUG=False`.
- `transaction.on_commit` for emails/external effects.
- Idempotency on mutating POSTs.

## Prompt F — UX Naturalness Pass
- Short concrete lab front-desk sentences (<=12 words where possible).
- Human-readable labels, `tabular-nums` prices with currency suffix, status chips (word + color).
- Touch targets >=44px, >=15px mobile font, single column <=768px, 375px viewport check, keyboard navigation, empty states with CTA, skeletons, confirm modals, toasts, role-specific nav, no emoji.

## Prompt G — Pre-Release Acceptance
1. Fresh MySQL database -> migrate -> seed_demo -> full suite green.
2. `DEBUG=False`, `collectstatic`, load every URL as each role.
3. Confirm all 10 SRS tables exist with specified columns.
4. Zero SRS bullets unimplemented.
5. Zero out-of-scope features.
6. Coverage >=90% services/selectors/validators, >=80% overall.
7. `make check` equivalent green, 3 consecutive runs.
8. README setup steps verified.

## Prompt H — Fix Template
FAILED TEST / EXPECTED / ACTUAL / ROOT CAUSE / FIX / REGRESSION.
