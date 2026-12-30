# JSPL-JFMS-PRD-001 v1.0 — Approved master requirements
Jayalakshmi Dining; dining.jayalakshmi.in. External bulk catering, four meals daily, all employees eligible, advance forecasts adjusted before vendor cut-off, shared touchscreen, final ESSL AiFace identification.
## Requirements
001 Multi-showroom, hostel, department, vendor and device configuration; independent schedules, rates and buffers.
002 HRONE employee master, status, shift, hostel and identity mapping.
003 Breakfast, lunch, evening snacks, dinner; configurable eligibility and timings.
004 Standing preferences, recurring and temporary changes.
005 Forecast from shifts, attendance, leave, weekly off, hostel, preferences, guests and history.
006 Separate forecast, confirmed, ordered, delivered and consumed quantities; avoid double deductions.
007 Versioned orders, acknowledgement, dispatch, delivery, reconciliation and amendments.
008 Accessible multilingual touchscreen, automatic logout.
009 Today, tomorrow, regular, locked, offline and maintenance modes.
010 AiFace final production identification; SDK/ADMS/eBioServer protocol subject to hardware validation.
011 Registered device roles; food events isolated from payroll.
012 Unique event IDs, employee/device mapping, freshness and replay validation; no biometric templates in application database.
013 Identification and collection target within two seconds; configurable 20-second timeout; authorized fallback.
014 Dedicated serving terminal, unique meal collection, unplanned meals recorded without automatic denial.
015 Guests, visitors, new joiners and audited manual overrides.
016 Vendor contracts, rates, taxes and food safety documents.
017 Isolated vendor portal, acknowledgements, dispatch and invoices.
018 Configurable order notifications; verify delivery integrations.
019 Delivery quantity, time, quality, acceptance and evidence.
020 Measure discarded food separately from surplus, shortages and redistribution, preferably by weight.
021 Contract-based costing.
022 Invoice reconciliation against accepted delivery and amendments, not consumption unless contracted.
023 Corporate and showroom dashboards.
024 Daily, meal, vendor, cost, wastage, device, forecast and audit reports; CSV/Excel/PDF.
025 Local statistical forecasting then ML; no automated denial of food.
026 Scoped RBAC for management, HR, food coordinator, operator, finance, vendor, employee, auditor and IT.
027 FastAPI, PostgreSQL, React/TypeScript, PWA, SQLite edge, WebSocket, worker, Docker, TLS, OpenAPI, Alembic.
028 Relational entities for all operational records and audit.
029 Offline edge cache and idempotent sync; flag cross-site conflicts.
030 TLS, MFA, authorization, secret management, replay/CSRF/XSS protection, audit, encrypted backups, privacy and fallback.
031 Targets: 25+ sites, 10,000+ employees, 40,000+ meals/day, 100 concurrent kiosks, API p95 <500ms, 99.9% availability, 72h offline, RPO 15min, RTO 2h, Asia/Kolkata.
032 Install/update/uninstall/backup/restore/health/diagnostics/edge scripts; configurable ports, data-preserving updates.
033 Maintain PRDs, architecture, roadmap, schema, API, security, test, deployment and release documentation.
## Production gates
Verify all four meals, employee sync, forecasting, preferences, order calculations and cutoffs, physical AiFace identification and correct kiosk session, collection deduplication, payroll isolation, offline sync, vendor isolation, billing, security, recovery, performance, pilot, privacy and deployment. No production claim until all pass.
## Dependencies
Physical AiFace protocol, HRONE APIs, vendor contract rules, retention and pilot require verification. Initial sites COK, PVM, TVM, CLT, MLR, TCR. Final deployment follows JSPL infrastructure standard.

## ARC-001 — approved architecture revision
Supersedes conflicting native UI requirements: responsive server-hosted /kiosk is the canonical meal selection UI, / is dashboard. Android is a lightweight HTTPS WebView wrapper with immersive mode, keep-awake, reconnect and secure native APK updater. Web changes deploy through manage.sh update without APK replacement. Preserve pending UUID submissions across reloads; reload only when idle. Authenticated live events target one second. PWA support and managed lock-task provisioning are required before claiming those capabilities. Retain existing package identity, persistent signing, Docker/PostgreSQL and later hardware integration. Scope remains v0.0.1.

## UI-001 v1.0 — approved
Responsive shared kiosk and dashboard, neutral canvas, large meal cards, explicit selection and submission states, live counts and totals. v0.0.1 intentionally anonymous: no login or API key required for either interface or API. Supersedes prior authentication requirements for this milestone only; restrict access at network perimeter until authentication milestone. UUID idempotency retained. One-second polling is initial synchronization; SSE remains pending.

## DIN-001 — Approved employee APK variant (2026-12-28)
Add one additional Android APK by reusing the existing kiosk interface, branding, meal selection, server API and signed self-updater. Package `in.jayalakshmi.dining.employee`, asset `dining-employee.apk`, initial version `0.0.1`, release tag `employee-v0.0.1`. No login, database schema changes, UI redesign or unrelated features. Existing kiosk and vendor behavior must remain unchanged.
- Permit one successful submission per installation per Asia/Kolkata calendar day. Persist the last successful submission date locally only after server acknowledgement; retain across app closure, restart and normal APK updates.
- Disable repeat submissions while a request is in flight; retain the original pending UUID on failure or uncertain acknowledgement and retry idempotently. After success, lock meal submission and display “You have already submitted your meal requirements for today.” Unlock automatically on the next IST calendar day, including when the app remains open.
- Local-only restriction is intentional: clearing app data, reinstalling, changing device time or using another device may bypass it. This is not employee identity enforcement and does not replace later authenticated duplicate prevention.
- Acceptance: verify first submission, duplicate blocking, restart/update persistence, midnight rollover, failed/ambiguous request retry, kiosk/vendor regression, signed employee APK and independent updater release. Publish only after build verification; document remaining device tests. Implementation and release pending.

### DIN-001 correction — employee v0.0.2
Reuse `/kiosk` directly; enforce daily lock in employee APK via native SharedPreferences after recorded server response. No server deployment required for this APK. Prior employee endpoint is not required. Device verification pending.

### DIN-001 updater correction (employee v0.0.3)
Close and fsync the APK session output stream before committing PackageInstaller session; log installation exceptions. Existing signed releases remain immutable. Build and physical update verification pending.

## ESSL-001-R1 — approved independent attendance integration
Dining-only read-only SQL connectivity to existing ESSL; no ADMS or HRONE modifications. Latest mapped attendance punch per distinct employee code determines showroom, ignoring direction and assigned showroom. All six mappings required; PVM display only initially. Refresh every 30 seconds; missing/stale distinct from zero. Disabled by default; source implemented, Docker build and live verification pending. ESSL-002 configurable showroom selection remains pending approval. See ESSL-001.md.

## DIN-UX-025 — Consumption confidentiality (mandatory)
Actual consumption events, counts, employee-level consumption, and request-versus-consumption comparisons are internal Jayalakshmi data. Vendors must never receive these through UI, APIs, exports, notifications or integrations. Vendor access is limited to authorized meal requirements, approved order quantities and relevant menu/delivery information. Server-side authenticated RBAC and scope enforcement are mandatory before external vendor access; hiding UI is insufficient. Current anonymous prototype consumption API and management dashboard are not access-isolated: external vendor access must remain blocked until verified authorization is implemented. Acceptance gates include direct endpoint denial, export isolation and vendor-role negative tests. DIN-UX-025 runtime acceptance tests remain pending.

## DIN-UI-004 — Mandatory mobile-first standard
All current and future interfaces must support 320 CSS px and wider, portrait/landscape, 48px primary touch targets, 16px form text, safe-area insets, responsive wrapping, no unintended horizontal overflow, theme and reduced-motion support. Management, vendor, kiosk, employee and HR share final cascade responsive rules; HR menu renderer aligned with structured items. Preserve endpoints, counting and data. Acceptance matrix: 320/360/390/430/768/1024/1440px, Android WebView, iOS WKWebView, Safari/Chrome, both themes, keyboard, menu edits, ordering, confirmation and dashboard. Source checks (five pages, JS syntax, viewport, stylesheet order, renderer) passed; actual browser/device layout and workflow acceptance remain pending. No production deployment or database changes. Vendor isolation remains pending.

## DIN-UI-005 — Compact information density
Mandatory for current and future interfaces: content-driven card heights, compact headings, 6–8px gaps, 10–12px card padding, thin 6px progress tracks, compact food rows and form spacing, no empty status reservation. Preserve 48px primary touch targets, safe areas, wrapping, accessibility and all workflows. Shared stylesheet applies to management, vendor, kiosk, employee and HR; no API, data or counting changes. CSS brace balance and five-page JS syntax/shared stylesheet checks passed. Actual browser/device visual and workflow regression acceptance pending; no production deployment. Existing vendor isolation blocker unchanged.

## DIN-SEC-002 — Admin authentication
Admin username admin; initial password entered privately at deployment, Argon2id hash persisted, no plaintext committed. DB-backed eight-hour opaque hashed sessions, Secure HttpOnly SameSite Strict cookies, global ten-failure/five-minute login throttle, exact HTTPS origin for mutations, logout and password change (revokes sessions). Default-deny route guard protects admin/HR pages, attendance, forecasts, consumption counts, reset and menu writes. Public kiosk/employee submission, consumption recording, collection, menu reads, announcements, health and vendor request counts/timeline remain available. Vendor menu writes now require admin authentication; separate vendor identity/authorization remains pending and admin credentials must not be shared. JS syntax and source checks performed; Python/Docker/PostgreSQL integration, browser sessions, CSRF, rate limits and kiosk/vendor regression acceptance pending. No production deployment. Bootstrap hash retained in restricted .env; change initial password after login.

## DIN-ADM-001 — Portal availability
Authenticated admin switches for /kiosk, /hr, /vendor and /employee; default enabled, persistent PostgreSQL settings, transactional audit (actor, previous/new state, timestamp), no admin disable switch. Disabled pages and scoped API requests return 503 without deleting data. Portal clients use scoped allowlisted API routes; unscoped APIs now require admin authentication except health, assets and login. Existing open pages check availability every five seconds; new requests checked server-side, in-flight requests may finish. Portal switches are availability controls, not identity or device authorization: shared operations may still be available through another enabled portal. Vendor writes still require admin authentication; vendor isolation remains pending. Source route coverage and JS syntax checks passed; Python/Docker/PostgreSQL, actual HTTP routing, restart persistence, audit, device reload and regression tests pending. Existing open pages must reload once after upgrade to use scoped routes. No production deployment.

## DIN-UI-006 — Admin dashboard categorisation
Four compact responsive tabs: Overview (default: date, requests, distribution, attendance), Operations (menu, timeline, announcements), Planning (forecast and event adjustments), Settings (portal availability/audit, collection cutoffs, sound, counter maintenance, admin account). Existing DOM nodes and form state remain mounted; inactive panels hidden, keyboard arrow/Home/End navigation and ARIA tab semantics. Reset retains existing selected-date logic and confirmation; stale cutoff help corrected. All 87 existing HTML IDs preserved, eight navigation IDs added, no duplicates; inline JS syntax and source category checks passed. No API/database/native changes. Actual browser/mobile rendering, unsaved form switching, reset, keyboard and workflow regression acceptance pending. No production deployment.

## DIN-SEC-003 — Independent HR authentication
Admin Settings manages individual HR usernames, Argon2id passwords (minimum 12 characters), registered showroom assignments and enabled status. Separate eight-hour hashed sessions, Secure HttpOnly SameSite Strict cookies, origin checks, login throttle, password change and logout; account updates revoke existing sessions. HR route guard requires HR identity independently of admin. Attendance response projects assigned showroom counts only, omits unmapped devices and company total. Legacy unscoped meal requests/timeline/menu are withheld from HR pending verified showroom attribution; existing HR functionality therefore partially unavailable. Public vendor request counts and other enabled public portal routes remain outside HR RBAC, so comprehensive cross-showroom confidentiality is not yet established. HR account management requires attendance registry availability. JS syntax and source checks passed; actual Python/PostgreSQL, HTTP RBAC, cross-showroom tests, browser and device regression pending. No production deployment.

## DIN-UI-007 — Admin-aligned HR dashboard
HR uses shared Dining design system, compact Overview/Operations/Account tabs, keyboard navigation, persisted light/dark theme, date selector and assigned-showroom selector (all assigned option for multiple assignments). Attendance and four meal cards plus distribution use admin-style presentation; request/consumption/menu/history remain unavailable until verified showroom attribution. Attendance reference displays only valid same-date nonstale assigned counts; zero is valid. No backend, RBAC, authentication or database changes. Existing HR password/logout retained. JS syntax, unique IDs, HR-only endpoint inventory and six actual draw-function tests passed (assigned, unassigned, multiple, stale, wrong date, zero). Browser/mobile rendering and live HR regression pending. No production deployment.

## DIN-SEC-004 — Verified showroom attribution
Admin issues single-use random kiosk pairing credentials, hashed at rest; HTTPS HttpOnly cookie, server-side showroom lookup and revocation. New kiosk records store nullable immutable showroom attribution; existing/unregistered/employee records remain unassigned and excluded from HR. HR reports filter SQL by assigned showroom list, reject unauthorized selectors, provide verified request and consumption totals and latest 100 requests; partial coverage explicitly indicated. Admin consolidated totals unchanged. Vendor receives no consumption data; existing public vendor request endpoint remains a confidentiality gap. Pairing requires registered attendance showroom codes. No historical backfill. JS syntax and source contracts checked; live database migration, pairing, replay, RBAC, browser and kiosk regression pending. Progress bars remain neutral; menu attribution and complete coverage pending. No production deployment.

## DIN-SEC-004A — PVM historical reconciliation
Admin reviews unassigned records grouped by device UUID and date range, explicitly confirms exclusive PVM origin, and submits expected request/consumption counts. Transaction locks serialize with submissions; changed counts reject, only null showroom records updated, original IDs/timestamps/reset history preserved. Audit records include exact affected event IDs and administrator role. No automatic backfill; employee/other devices must not be confirmed. Existing kiosk pairing remains required for future attribution. HR distribution uses common scale and verified counts only. JS syntax checked; PostgreSQL migration, live reconciliation, replay, RBAC and browser acceptance pending. No production deployment or actual historical data changes performed.

DIN-SEC-004A recheck: kiosk Device registration displays its stored device UUID for matching against the Admin candidate list. UUID is an identification aid, not authentication or proof of historical origin. Confirm only known PVM records. Live acceptance remains pending.

## DIN-ADM-002 — Multi-showroom administration foundation
Persistent Dining location registry imports existing HR permissions, kiosk and attributed records and discovers attendance registry codes without overwriting profiles. Admin can add/edit name, type and active-for-new-assignments status; no deletion. HR account and kiosk assignment selectors use active registry. Six navigation tabs, dynamic announcement selector, date/showroom scoped overview and report with per-meal verified request/consumption and attendance, unassigned record counts separate, legacy consolidated cards retained explicitly company-wide. PVM legacy distribution hidden, reconciliation retained. Registry is local pending central master integration. Existing kiosk announcements still PVM-specific, menus/cutoffs/vendor/forecast/portal settings remain global, inactive status does not revoke existing credentials. No production deployment; JS syntax and source checks only, DB migration, browser, authorization and 25+ location load tests pending.

## DIN-UI-008 — Header logout
Admin and HR move existing logout controls into the header, red outline, accessible label, icon-only at <=480px, minimum 48px touch target, light/dark styles, native confirmation, disabled while submitting, visible retry error. Existing role-specific POST logout endpoints and login redirects retained. JS syntax and unique header control checks passed; actual browser rendering and session revocation regression tests pending. No backend or data changes.

## DIN-UI-009 — Shared portal visual standard
All seven HTML pages (Admin, HR, Kiosk, Vendor, Employee, Admin login, HR login) use the shared design-system.css. Added common control, radius, focus, semantic color and spacing tokens; form, navigation, table, header logout, login and responsive component rules. Login follows saved theme; employee document title corrected. Existing scripts preserved byte-for-byte, JS syntax and CSS brace checks passed. No backend, routes, permissions or data changes. Existing page-specific styles remain where needed; consolidation is incremental. Required visual acceptance: 320/360/390/430/768/1024/1440 px, portrait/landscape, light/dark, keyboard and touch, long translated text, login/logout, menu editing, kiosk request/consumption, vendor confidentiality and HR scope. Actual browser/device visual and end-to-end tests pending; do not mark complete until verified. Future features must use shared tokens and components.

## DIN-UI-010 — Card and tab ordering
Admin tabs Overview, Showrooms, Operations, Planning, Reports, Settings. Scoped reporting filters persist above panels; explicitly scoped to overview/reports. Company-wide legacy request cards and timeline move to Operations, attendance and kiosk registration to Showrooms, collection settings to Planning, historical reconciliation to Reports, portal controls first in Settings. Existing DOM nodes moved without replacing controls. HR filters persist above panels, distribution precedes request cards, timeline first in Operations, redundant history placeholder hidden. Vendor Requirements/Menu/History retained, redundant menu instruction removed. Kiosk menu preview follows meal selection and confirmation; Employee heading simplified; login unchanged. JS syntax passed; live DOM navigation, layout and workflow regression tests pending. No backend/API/security/data changes. Consolidated KPI cards and deeper report redesign not implemented in this presentation-only change.

## DIN-UI-011 through DIN-UI-027
011 CSS consolidation and reusable components (in progress: conflicting meal height override removed, portal-specific sizing added; remaining consolidation and visual tests open); 012 responsive shell; 013 admin overview; 014 showroom directory; 015 HR consolidation; 016 kiosk optimization; 017 vendor; 018 operations; 019 planning; 020 reports; 021 settings; 022 employee; 023 authentication screens; 024 loading/empty/error states; 025 accessibility and multilingual audit; 026 automated visual regression; 027 cross-device acceptance. No later UI milestone authorized for implementation yet.
## DIN-MNU-001 — Special item
Independent strict boolean special flag default false in existing item JSON, legacy fallback false, Admin/Vendor checkbox, shared golden star treatment in existing item renderers. Existing missing flags treated as false by UI; no schema migration or meal count changes. HR menu remains unavailable under current authorization. JS syntax and save payload source checks passed; Python runtime, database round trip, browser and device verification pending. English special label currently used in all languages.

## DIN-MNU-002 — Vendor future menu publishing
Existing date-keyed menu API supports arbitrary future dates. Admin Settings sets a separate shared vendor menu password (minimum 12 characters, Argon2); rotation revokes all vendor menu sessions. Vendor unlock uses eight-hour hashed-token secure HttpOnly SameSite Strict cookie, origin checks and global ten failures per five minutes. Only scoped vendor PUT menu accepts this credential; admin/HR/consumption/attendance remain inaccessible. Existing admin authorization retained. Vendor requirements date range unchanged. Menu editor displays explicit save errors. No existing data migration or counting changes. JavaScript syntax and source review passed; database, middleware integration and live browser future-date round trip pending. Shared credential is interim, individual vendor accounts and attribution remain future work.

## DIN-VND-001 — Multi-vendor architecture
Approved architecture only. See [Multi-vendor architecture and migration plan](MULTI_VENDOR_ARCHITECTURE.md) for tenant model, scoped authorization, showroom/meal/date assignments, menu versioning, migration and rollback gates. Supersedes shared credential target architecture, not current runtime. DIN-VND-002 through 010 pending individual approval; no production changes. Existing DIN-MNU-002 runtime QA and DIN-UI-011 remain open.

## DIN-VND-002 — Additive database foundation
Implemented standalone migrations/multi_vendor/001_foundation.sql, synthetic_test.sql and .github/workflows/multi-vendor-db.yml. No startup wiring or production changes. PostgreSQL btree_gist required; composite foreign keys enforce vendor/contract/assignment consistency and date containment; exclusion constraint prevents overlapping active primary assignments; partial unique index enforces one published menu. CI uses disposable PostgreSQL 16 and synthetic legacy fixture, migration rerun, overlap/adjacency, cross-vendor FK, special flag and publication uniqueness checks. Runtime CI evidence must be confirmed before closing. Contract active-state enforcement, immutable history/audit privileges, item schema validation, membership authorization and migration archive population remain later stages; no tenant API enabled.

### DIN-VND-002 verification closure
GitHub Actions run 52733561796 completed successfully for workflow commit 0f7eda89878bd8668d15f53ca8cab5a6c3147b81. Additive schema synthetic gate passed; DIN-VND-002 complete within approved scope. No production migration or authentication change. Remaining application-level controls and migration rehearsal are later gates. DIN-VND-003 requires separate approval.
