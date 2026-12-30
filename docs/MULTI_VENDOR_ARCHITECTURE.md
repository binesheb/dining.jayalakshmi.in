# DIN-VND-001 — Multi-vendor architecture and migration plan
Status: approved architecture scope; implementation not authorized. 2026-12-30.

## Current-state audit
backend/main.py uses daily_menus keyed solely by meal_date, with structured items JSON and legacy summaries. dining_showrooms uses code as primary key. DIN-MNU-002 uses one vendor_menu_account, hashed sessions and scoped PUT menu authorization; vendor GET counts/menu are public when portal enabled. This cannot isolate vendors. Do not expand this credential or expose company totals to authenticated vendors after cutover. Existing production verification of DIN-MNU-002 is open.

## Ownership and integration
SRM (vendor.jayalakshmi.in) is intended authoritative vendor organization/contact master; IAM (iam.jayalakshmi.in) intended identity authority. Dining owns catering contracts, assignments, menus and requirements. External identifiers immutable; no cross-service DB writes. Integration contracts and readiness must be verified before adoption. Interim local identities only if separately approved, with Argon2 and revocable sessions; never copy passwords to IAM. Admin creates/invites individual users, unique username or IAM subject, vendor membership, active status, role. No shared credential in target state.

## Proposed relational model
- vendor_org(id UUID, external_srm_id unique nullable, display_name, status, timestamps).
- vendor_membership(id, vendor_id FK, identity_subject, role, enabled, unique vendor_id+identity_subject); roles vendor_manager, menu_editor, requirements_viewer. Admin remains separate.
- catering_contract(id, vendor_id FK, reference, valid_from, valid_until_exclusive nullable, status, revision).
- catering_assignment(id, contract_id FK, vendor_id FK, showroom_code FK dining_showrooms, meal enum, effective daterange, state). Enforce one active primary supplier per showroom/meal/date via PostgreSQL exclusion constraint on showroom, meal and overlapping daterange (btree_gist prerequisite). Validate contract/vendor/date consistency transactionally. Adjacent ranges allowed. Split supply not supported until allocation policy approved; no double-counting.
- showroom_menu(id, showroom_code, service_date, meal, assignment_id, vendor_id, revision, status draft/published/superseded, items JSON, created_by, published_by, timestamps). Unique current published version per showroom/date/meal; optimistic concurrency, immutable published history. Items preserve order/name/nonveg nullable/special boolean/allergen.
- menu_audit(actor subject, vendor_id, showroom, date, meal, action, revision, request_id, timestamp); append-only app permissions; no secrets or employee data.
- legacy_menu_archive and migration ledger retain original date-keyed rows, source hash, migration status and explicit mapping decisions.

## Authorization
Deny by default. Resolve membership server-side on every request; verify vendor enabled, role, active assignment on requested service date and contract validity. Never trust client vendor ID. For multiple memberships require explicit validated context. Revoke sessions on disable/role changes; enforce exact origin on mutations, secure HttpOnly SameSite cookies, rate limits, CSRF, audit. Vendor may read only assigned showroom/meal aggregate requirements and own menu history, edit drafts and publish if role permits. No attendance, consumption, employee identities, company totals, other vendors, admin or HR endpoints. Historical visibility restricted to own authorized service periods and current enabled membership. Kiosk/employee reads published menu by verified showroom context; unpaired/unknown context must not guess showroom. Admin can manage assignments and publish on behalf with attribution. HR existing scope unchanged.

## API and UX contract (proposed)
GET /api/vendor/me; GET /api/vendor/assignments?day=; GET /api/vendor/requirements?day=&showroom=; GET/PUT /api/vendor/menus/{showroom}/{day}/{meal}; POST /api/vendor/menus/publish-batch. Admin CRUD under /api/admin/vendors and /api/admin/catering-assignments. Explicit dates ISO YYYY-MM-DD IST, future scheduling within contract validity, no arbitrary tomorrow cap. Batch preview targets, validate every target and revision, atomic all-or-nothing transaction, idempotency key; no partial unauthorized writes. Return 401 unauthenticated, 403 unauthorized, 409 assignment/revision conflict, 422 invalid payload. Vendor dashboard showroom selector, assigned meal tabs, per-showroom and consolidated requirements (sum only authorized non-overlapping assignments), calendar, menu editor, copy-to-selected-showrooms, publish confirmation, history, logout. Admin directory, account/contract mapping, conflict preview, audit. Counts sourced only from verified showroom requests; unassigned counts not attributed, show coverage warning without leaking totals. No change to meal collection or payroll.

## Migration and rollback
1. Inventory schema, counts, legacy menu hashes, portal/device mappings, sessions, backups and restore drill in isolated environment; no live calls in architecture phase.
2. Add tables/indexes/constraints without dropping legacy tables; test idempotent migration and lock duration. Feature flag default off.
3. Import vendor master and individual memberships from explicitly approved roster; no invented mappings, no shared-password reuse. Validate contract ranges and showroom registry.
4. Archive legacy rows verbatim with hashes. Legacy global menu is not evidence of vendor/showroom ownership. Admin reviews date/meal/showroom mapping; copy only approved targets, retain original metadata and item flags. Unmapped rows remain archived, not assigned automatically. Reconcile row counts, hashes and published targets; rerun safely.
5. Synthetic pilot then approved showroom pilot; shadow compare read results and request aggregates; freeze legacy menu writes during cutover, revoke shared sessions and disable legacy public vendor counts/menu routes, switch kiosk/employee reads to verified showroom scope. No public fallback exposing other vendors. Verify no cross-tenant access before enabling.
6. Rollback: disable new writes, retain new revisions/audit, restore approved compatible read mode only if isolation remains intact; otherwise disable vendor portal and use admin-only operations. Never re-enable shared public access as rollback. Restore backup only with explicit approval and reconciliation of post-backup writes.

## Acceptance gates
Synthetic vendors A/B, six showroom codes, overlapping and adjacent assignments, disabled accounts, expired contracts, multiple memberships. Test unauthorized direct URLs, forged vendor/showroom IDs, cross-tenant history, batch atomicity, stale revisions, duplicate idempotency, future dates beyond tomorrow, date boundary IST, special/nonveg/allergen round trip, no attendance/consumption fields, unpaired kiosk, legacy archive hashes, migration rerun, rollback drill, mobile/desktop visual tests. CI evidence and operator sign-off required before production. No actual database or browser verification performed in this architecture phase.

## Roadmap (one approval per stage)
DIN-VND-002 P0 additive schema and synthetic migration tests.
DIN-VND-003 P0 individual identity and tenant authorization, synthetic security tests.
DIN-VND-004 P0 admin vendor/contract/assignment management.
DIN-VND-005 P0 scoped requirements and showroom menu APIs.
DIN-VND-006 P1 vendor portal and batch scheduling UI.
DIN-VND-007 P0 showroom-aware kiosk/employee menu reads and legacy migration rehearsal.
DIN-VND-008 P0 end-to-end security, visual QA, rollback drill.
DIN-VND-009 P0 approved pilot and production cutover; retire shared credential.
DIN-VND-010 P1 SRM/IAM integration subject to verified readiness.
All stages pending approval; DIN-UI-011 and DIN-MNU-002 runtime QA remain open.
