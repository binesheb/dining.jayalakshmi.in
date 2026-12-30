# Incremental roadmap
All milestones pending verification. Only v0.0.1 authorized.
| Version | Scope |
|---|---|
|0.0.1|Basic Android counter, website, updater|
|0.0.2|History, corrections, CSV|
|0.0.3|Showrooms and device assignment|
|0.0.4|Administration and RBAC|
|0.0.5|Employee ID and duplicate prevention|
|0.0.6|Recurring preferences and cancellations|
|0.0.7|Catering orders and cutoffs|
|0.0.8|Vendor portal and delivery|
|0.0.9|HRONE integration|
|0.1.0|Automatic forecasting|
|0.2.0|Physical AiFace integration|
|0.3.0|Actual consumption|
|0.4.0|Offline edge|
|0.5.0|Wastage|
|0.6.0|Financial reconciliation|
|0.7.0|Corporate dashboard|
|0.8.0|Local AI forecasting|
|0.9.0|Security, load, recovery and pilot|
|1.0.0|Full master PRD acceptance|

## ARC-001 — approved architecture revision
Supersedes conflicting native UI requirements: responsive server-hosted /kiosk is the canonical meal selection UI, / is dashboard. Android is a lightweight HTTPS WebView wrapper with immersive mode, keep-awake, reconnect and secure native APK updater. Web changes deploy through manage.sh update without APK replacement. Preserve pending UUID submissions across reloads; reload only when idle. Authenticated live events target one second. PWA support and managed lock-task provisioning are required before claiming those capabilities. Retain existing package identity, persistent signing, Docker/PostgreSQL and later hardware integration. Scope remains v0.0.1.

## UI-001 v1.0 — approved
Responsive shared kiosk and dashboard, neutral canvas, large meal cards, explicit selection and submission states, live counts and totals. v0.0.1 intentionally anonymous: no login or API key required for either interface or API. Supersedes prior authentication requirements for this milestone only; restrict access at network perimeter until authentication milestone. UUID idempotency retained. One-second polling is initial synchronization; SSE remains pending.

## DIN-001 — employee APK
Approved local daily lock; separate employee flavor and release. Implementation candidate; signed build and device verification pending. See MASTER_PRD.md.

DIN-001 v0.0.2: employee-only native lock and existing kiosk URL; build and device verification pending.

## ESSL-001-R1 — approved independent attendance integration
Dining-only read-only SQL connectivity to existing ESSL; no ADMS or HRONE modifications. Latest mapped attendance punch per distinct employee code determines showroom, ignoring direction and assigned showroom. All six mappings required; PVM display only initially. Refresh every 30 seconds; missing/stale distinct from zero. Disabled by default; source implemented, Docker build and live verification pending. ESSL-002 configurable showroom selection remains pending approval. See ESSL-001.md.

## DIN-ESSL-002 — HRONE attendance integration
Approved replacement of direct SQL with authenticated HTTPS HRONE latest-attendance API. Configurable device registry, aggregate-only response, unmapped devices, 30-second polling, stale indicator and historical date selection. Configure using `bash manage.sh hrone` with verified certificate chain in `hrone-trust/ca.pem`. Production operator output on 2026-12-29 17:55:52 IST confirms live, non-stale API, total 1115, PVM 311, TVM 251, TCR 202, MLR 165, COK 150, CO 36, CLT null, no unmapped observed devices. Counts reconcile. Corporate mapping provisional; Calicut mapping pending. Dashboard rendering, historical queries, outage and rollover tests remain pending; do not claim full acceptance. No payroll changes in this Dining milestone.

## DIN-ESSL-003 — Central showroom mapping
Dining reads `/api/device-showrooms` and `/api/attendance/latest` from the same authenticated HTTPS HRONE server each synchronization. Device IDs alone determine showroom; unassigned or absent devices remain unmapped. No local registry or mapping edits. Failure retains last good aggregate in memory and marks it stale. Historical counts use current mapping, not historical mapping versions. Source implementation committed; production endpoint and deployment verification pending. Existing credentials and certificate retained.

### DIN-ESSL-003 production acceptance evidence — 2026-12-29
Operator-provided live API output at 19:30:15 IST showed 1115 unique employees, 1085 mapped and 30 unmapped across device IDs 1, 27, 29. After HRONE mapping correction, output at 19:32:45 IST showed COK 150, PVM 310, TVM 251, CLT 0, MLR 165, TCR 202, CO 37; total 1115, unmapped [], stale false, status live. Sum reconciles. Central mapping refresh and live count acceptance passed. Independent physical attendance accuracy, CLT zero confirmation, historical mapping semantics and outage/rollover tests remain unverified. No claim of full regression acceptance.

## DIN-UX-005 — Approved dashboard showroom attendance display
Dashboard `/` only: responsive showroom cards, full names and codes, aggregate total, unmapped count and device details, 30-second refresh, last synchronization, date selection, distinct zero/unavailable/stale states. Showroom counts and mappings remain HRONE-sourced; known names are display labels only and additional API codes are shown. Future dates show unavailable. Daily unique biometric attendance is not total workforce or meal demand. No kiosk, APK, submission or backend changes. Source commit 4cbc947cf5772224e3cee5ea6e4e2d5c8433e6f7; JavaScript syntax and isolated rendering checks passed for live sample, zero, future and stale states. Production browser and deployment verification pending.

## DIN-UX-006 — Approved dashboard attendance layout refinement
Dashboard attendance only: prominent total with segmented attendance-share bar, responsive three/two/one-column showroom grid, consistent cards, percentage of recorded total, separate corporate office and unmapped cards. Shares omitted for unavailable or zero totals; no workforce-capacity inference. Existing polling, date selection and stale handling retained. Source commit fc1fa1f73a52bd4870b77766666ada1bbced4084. JavaScript syntax and isolated rendering checks passed for six showroom cards, administrative separation, proportional shares, unavailable and zero totals. Browser visual and production deployment verification pending. No kiosk, APK, backend or attendance calculation changes.

## DIN-UX-007 — Approved individual attendance card simplification
Supersedes DIN-UX-006 individual percentage labels and bars only. Removed both from showroom cards; retained counts, names, codes, status, responsive layout, consolidated total and overall segmented bar. Source commit 7e8d15fed3a7c88d84fd7c8475a85565590587af. JavaScript syntax and isolated rendering checks passed: six showroom cards without individual shares, total 1115 and seven aggregate segments retained. Production browser verification pending. No kiosk, APK or backend changes.

## DIN-UX-008 — Approved dashboard PVM meal progress reference
Main dashboard meal distribution only: replace highest-meal normalization with same-date live positive PVM unique biometric attendance. Red full track, existing meal colors, animated width capped at 100%, actual requests / attendance labels without percentages. Recompute on meal and attendance refresh; unavailable/stale/zero/mismatched attendance suppresses progress and retains available request counts. PVM-only meal collection assumption; attendance is not workforce or forecast. Source commit 23d94f529d12428096c2c2a2c4362567ed36d42e. JS syntax and isolated checks passed for 0%, 50%, 100%, overflow, stale, date mismatch and denominator refresh. Production browser/deployment verification pending. No kiosk, APK, backend or attendance calculation changes.

## DIN-FIX-009 — Approved HR attendance endpoint correction
HR page `/hr` only: replace obsolete `/api/attendance/pvm` with `/api/attendance`, read `counts.PVM`, validate IST date, preserve 30-second refresh, distinguish zero/unavailable/stale/disconnected and retain same-day last known value on failure. Operator API evidence PVM 309, total 1115, live, 2026-12-29 20:15:49 IST. Source commit d840f173ee06c5cdbd9dc0e7f6fabcbe23f7c045. JS syntax and isolated live/zero/null/stale/disconnected rendering tests passed. Production HR page verification pending. No dashboard colour, kiosk, APK or backend changes.

## DIN-UX-010 — Approved theme-aware grey progress track
Supersedes the red track colour in DIN-UX-008 only. Main dashboard valid PVM attendance reference track uses #e5e7eb in light mode and #393b40 in dark mode. Existing meal fills, animation, counts, denominator and unavailable handling unchanged. Source commit d28b910933316f0066b8c7732548b9775205f7a1. Exact CSS-only replacement and JavaScript syntax checks passed; production browser appearance pending. No HR, kiosk, APK or backend changes.

## DIN-UX-011 — Approved future-date temporary meal reference
Main dashboard only. Valid positive live same-date PVM attendance takes precedence; otherwise future IST dates with valid same-date meal counts use the maximum of the four counts as a clearly labeled temporary reference. Zero requests produce empty bars; temporary labels show actual requests only. Recalculate on refresh, stop fallback when date becomes today, never use fallback for historical/today missing attendance or mismatched meal dates. Existing grey theme, fills and animations unchanged. Source commit 3afa03c5c1abfafbe4874a1882639d17e504cf97. JS syntax and isolated future maximum, recalculation, zero, actual priority, rollover, history and date mismatch checks passed. Production browser verification pending. No HR, kiosk, APK or backend changes.

## DIN-APP-012 — Dining Admin native wrappers (approved)
Separate Admin identity in.jayalakshmi.dining.admin, version 0.0.1, HTTPS root dashboard only. Android admin flavor and distinct icon, updater asset dining-admin and admin-v release prefix, existing signing workflow extended. iOS 16+ WKWebView, persistent default web data store, safe-area layout, retry and pull refresh, same-origin root navigation, unsigned device build workflow. No server or other role UI changes. Existing Android flavors retain identities and update channels. Source committed; compilation, signed APK release and physical device verification pending workflow results; iOS distribution requires Apple signing/provisioning and app icon before release. Wrapper navigation is not server authorization; existing server access policy must be verified before distributing to staff. Android native pull-to-refresh and dedicated retry screen not implemented in this increment (existing automatic retry reused).

2026-12-29 — DIN-APP-012: Android Admin auto-update worked, confirmed by operator Binesh. Mark auto-update functional device check passed (operator-reported); exact source/target versions and device model not supplied. Other device, authorization and iOS release gates remain open.

## DIN-UX-003 — PVM kiosk progress
Approved PVM-only kiosk shows live unique daily PVM attendance as fixed-length red reference with animated green meal request proportion, capped visually at 100% while retaining actual counts. Counts follow collection date; future dates use highest same-date meal request count as temporary reference (DIN-UX-011), not today's attendance. Stale/zero/missing reference shows neutral bar. Anonymous requests are not unique employees. Existing submissions/menu preserved. Inline JavaScript syntax and mocked rendering checks passed for live, over-target, zero, stale and future reference. Production browser/device acceptance pending. Counts are existing global submission counts, valid as PVM only while all submissions belong to PVM; multi-showroom isolation is future work.

## DIN-UX-013 — Individual meal cutoff configuration
Four optional daily IST HH:MM settings are independently configurable on the admin dashboard, persisted in meal_cutoffs, exposed via GET /api/collection and saved atomically via PUT /api/admin/meal-cutoffs. Null disables individual setting; existing advance collection cutoff remains unchanged. No automatic locking or countdown in this scope (DIN-UX-015/014 pending); UI explicitly states settings do not block submissions yet. No new authentication; existing confirmation header is not authorization. Source contract, JS parsing and time-pattern boundary checks passed; Python runtime, database persistence and production UI tests pending.

## DIN-UX-014 — Individual cutoff countdowns
Kiosk displays per-meal countdown refreshed every second using server_time from /api/collection and monotonic elapsed time; settings refresh with existing collection poll. Deadline is configured HH:MM IST on the selected meal date (including tomorrow); previous-day offsets are not supported. Amber at <=15 minutes, elapsed at deadline, explicit no-cutoff/unavailable states. Display only: no locking or submission changes (DIN-UX-015 pending). Eight mocked countdown boundary cases and all kiosk inline JS syntax checks passed. Production browser and API runtime verification pending.

## DIN-UX-015 — Individual meal locking
New submissions selecting a meal at or after its configured selected-date IST cutoff receive HTTP 409 with code meal_cutoff_passed and affected meal keys; entire transaction rejected. Existing submission IDs bypass cutoff evaluation but retain date/token/payload conflict checks, allowing identical retries. Cutoff settings and submission evaluation serialize on existing advisory transaction lock. Kiosk disables and deselects expired meals for new selections, preserves pending retry payloads, and clears pending only on definitive cutoff rejection, retaining other selections for explicit reconfirmation. No configured cutoff means no individual restriction. Previous-day offsets remain unsupported. Inline JS syntax, three boundary cases and backend source-order checks passed; actual Python/PostgreSQL integration, concurrent retry and production browser tests pending. Other submission clients receive backend enforcement but their UI was not changed.

## DIN-UX-016 — Confirmed meal count animation
Kiosk requests immediate authoritative count refresh after successful recorded response; in-flight pre-confirmation results are discarded and refresh queued. No optimistic increment. Same-date increases from confirmed server counts (including other kiosks) animate over 350ms with brief 650ms highlight; existing green bar transition retained. Initial load, date changes, decreases/reset, missing counts and reduced-motion preference do not animate numeric increases. Five mocked rendering cases and inline JavaScript syntax passed. Production browser, network race and device visual acceptance pending. No backend, APK or authentication changes.

## DIN-UX-017 — Full-screen confirmation
Kiosk listens to existing dining-confirmed event emitted only after recorded server response and pending cleanup. Full viewport overlay displays confirmed meal names and collection date, auto-dismisses after 2000ms, supports Done/Escape, makes underlying main inert and restores focus on dismissal. Reduced-motion preference respected. No sound, backend, APK or submission logic changes. Four mocked overlay scenarios (show, automatic dismissal, invalid meal rejection, manual dismissal) and inline JS syntax passed. Physical kiosk/browser accessibility and production acceptance pending.

## DIN-UX-018 — Optional confirmation sound
Global admin-controlled boolean persisted in collection_settings, defaults false for existing and new installations; GET /api/collection exposes setting and PUT /api/admin/confirmation-sound saves strict boolean with existing confirmation-header convention (not authentication). Kiosk unlocks Web Audio on user gesture only when enabled; confirmed event plays a low-gain 660Hz sine tone lasting 210ms. No sound on failed/unconfirmed submissions, disabled setting or unavailable audio; failures are silent. Five mocked audio scenarios, dashboard/kiosk JS syntax and backend source contract checks passed. Database migration, real-device audio level/autoplay and production acceptance pending. No APK rebuild required.

## DIN-UX-019 — Multilingual kiosk
English, Malayalam, Tamil, Kannada and Hindi selector with localStorage preference, English fallback and document language; language changes reload kiosk (pending submissions persist; unsubmitted selections may be lost). Dictionary covers meal names, meal periods, primary selection, confirmation, retry, connection, selected cutoff and menu status messages; localized date formatting. Vendor menu text unchanged. Some secondary labels, attendance/progress explanations, initial loading text and time units remain English. Five language dictionary checks, invalid preference fallback and inline JS syntax passed. Native-speaker translation review, font/layout/device testing and complete localization pending. No backend/APK changes.

## DIN-UX-019A — Kiosk-only simplification
Supersedes kiosk count/progress presentation in DIN-UX-003 and DIN-UX-016. Removed attendance display, four meal count/progress elements, reference explanation, count animation and kiosk count/attendance polling. Meal selection, menu, cutoff, language, confirmation and optional sound remain. Backend counting, attendance endpoints and management dashboard unchanged. Re-read source verifies removed UI/polling, all four menu/cutoff pairs, inline JS syntax and management endpoint references. Production visual and submission regression tests pending. No APK rebuild required.

## DIN-UX-020 — Today and tomorrow menu preview
Collapsible read-only menu preview with independent today/tomorrow selector based on server IST dates. Active meal cards, collection date/token, pending payload and selection remain unchanged. Preview fetches existing menu endpoint only while open, rejects stale responses, refreshes every five seconds, shows missing/unavailable menu states and localized labels/date. Vendor text unchanged; no counts or attendance. Mocked date selection, stale response rejection, collection isolation and inline JS syntax passed. Physical browser and production acceptance pending. No backend or APK changes.

## DIN-UX-021 — Automatic kiosk recovery
Automatically retries existing persisted pending submission after health check, with 2/5/10/20/30-second capped backoff; online/visibility events wake recovery. Existing busy guard and original UUID/payload preserved, no new submission generated. Stops when confirmed or definitively rejected by existing cutoff handler. Existing collection/menu polling restores UI on connectivity return. Mocked offline backoff, original UUID/payload recovery, successful stop and inline JS syntax passed. Real network interruption, lost-response database idempotency and physical kiosk tests pending. No backend/APK changes; browser process crash recovery remains outside scope.

## DIN-UX-022 — Scheduled kiosk announcements
Persistent announcements with message (500 chars), showroom code or ALL, timezone-aware start/end and revocation. Server filters active window start inclusive/end exclusive and target, max 20 active. Admin form uses IST and existing confirmation-header convention (not authentication), lists latest 100 and revokes without deleting. Current PVM kiosk polls every five seconds, displays plain text non-blocking and hides on empty/error. Other showroom kiosks require future device assignment; admin selector uses current showroom codes. Three mocked kiosk display cases, JS syntax and SQL source contract passed. Database migration, scheduling boundary integration and production UI tests pending. No APK changes.

## DIN-UX-023 — Menu classification
Daily menu metadata supports vegetarian, non_vegetarian, mixed and unclassified per meal. Existing/blank menus default unclassified; older clients omitting classifications reset to unclassified to avoid stale dietary claims. Admin/vendor edit classification with menu, kiosk active cards and independent preview show localized text labels (not graphical certification symbols). Mixed denotes both categories, not separate selectable portions. No submission/counting changes. Six mapping tests, three page JS syntax checks and storage source contract passed. Database migration, API integration, native translation and production UI tests pending. No APK rebuild.

## DIN-UX-024 — Food allergen declarations
Per-meal free-text declaration (500 chars) supports ingredients and cross-contact notes; stored with daily menu, edited by vendor/admin. Missing, blank, legacy or omitted declarations are unknown, never allergen-free. Kiosk active cards and today/tomorrow preview display plain text with localized unknown/declared labels and provider-check reminder. Vendor text remains original language. No structured allergen taxonomy, independent verification or changes to counting/selection. Six mocked declaration cases, three page JS syntax checks and backend storage source contract passed. Database migration, API integration, production layout and translation review pending. No APK rebuild.

## DIN-PLN-001 — Historical demand forecasting
Read-only GET /api/forecast and management dashboard panel estimate tomorrow's four meal request counts using arithmetic mean rounded half-up over observed days in preceding 14 calendar days (IST), excluding today, dates without requests and dates with counter resets. Minimum three observed days; otherwise estimate null. Includes sample dates/count, window, average and observed min/max (not confidence intervals). Scope all recorded requests, not unique employees, actual consumption or showroom-specific demand. No attendance/weekday/holiday adjustment or automatic ordering. Six arithmetic reference cases, SQL source contract and dashboard JS syntax passed; Python/PostgreSQL runtime and production integration pending. No migration or APK rebuild.

## DIN-PLN-002 — Day-of-week demand forecasting
Tomorrow forecast prefers matching weekday observed dates in previous 56 calendar days (IST), minimum three matching dates; otherwise uses original previous 14-day observed-day mean with minimum three dates. Both exclude today, missing submission days and reset-affected days. Same arithmetic and rounding as PLN-001. API reports selected method, actual sample dates/count and window; dashboard identifies weekday method or fallback. Six date-selection reference cases and source/JS checks passed; actual Python/PostgreSQL runtime and production integration pending. No kiosk, submission, ordering, schema or APK changes.

## DIN-PLN-003 — Event demand adjustment
One named event per IST date, integer percentage -100 to +300, applies equally to four base forecasts, half-up rounding; null base stays null. Admin date editor supports save/remove, dashboard displays base and adjusted estimates and event. No changes to actual requests or orders. Six arithmetic reference cases, source checks and JS syntax passed; Python/PostgreSQL migration and production tests pending. Existing admin confirmation headers are not authentication. DIN-UX-025 post-cutoff card counters requested separately; scope requires clarification of individual/global cutoff and displayed date/count before implementation.

## DIN-UX-025 — Consumption recording
Separate UUID-idempotent consumption table/API, one meal per confirmation, service date today, previous-day late retry allowed, configured individual cutoff required. Kiosk defaults to today's consumption after global advance cutoff with explicit tomorrow request switch; no visible counters. Existing pending storage/recovery reused. Management date report compares requests and consumption. Anonymous events cannot prevent intentional repeated staff confirmations. JS syntax checked; Python/PostgreSQL integration, rollover, mixed-mode UI, confirmation wording/localization and physical kiosk tests pending. No APK rebuild.

## DIN-UX-025 — Consumption confidentiality (mandatory)
Actual consumption events, counts, employee-level consumption, and request-versus-consumption comparisons are internal Jayalakshmi data. Vendors must never receive these through UI, APIs, exports, notifications or integrations. Vendor access is limited to authorized meal requirements, approved order quantities and relevant menu/delivery information. Server-side authenticated RBAC and scope enforcement are mandatory before external vendor access; hiding UI is insufficient. Current anonymous prototype consumption API and management dashboard are not access-isolated: external vendor access must remain blocked until verified authorization is implemented. Acceptance gates include direct endpoint denial, export isolation and vendor-role negative tests. DIN-UX-025 runtime acceptance tests remain pending.

## DIN-UX-026 — Unified management distribution bars
Existing distribution bars show green matched consumption, blue remaining requests, orange excess, neutral unused track. Shared scale is max of valid same-date PVM attendance and all observed request/consumption totals, minimum 1; explicit attendance and scale labels. Consumption unavailable shown as unknown, not zero. Prototype counts are unscoped and anonymous. Separate consumption report removed; kiosk/vendor files unchanged. Four segment arithmetic tests and JS syntax passed; browser rendering and live integration pending. Vendor confidentiality still requires server-side authorization (DIN-SEC-001).

DIN-UX-026 refinement: each existing bar label is Consumed / Requested / Total considered. Total considered is valid same-date recorded PVM attendance, not the expanded visual scale or total workforce; unavailable values display an em dash. JS syntax passed; live rendering pending.

## DIN-UX-027 — Itemized food menus
Ordered per-meal item arrays (max 30, name and optional declaration max 500 characters), new items vegetarian by default, per-item nonveg toggle, add/edit/remove/reorder. Legacy free-text retained as a single item, mixed/unknown classification remains unknown until reviewed; legacy summary fields capped at 500 characters. Declared allergens shown only when nonblank, not an allergen-free claim. Management/vendor editors and overview, employee/kiosk cards and kiosk date preview use structured menu. Counting endpoints unchanged; vendor isolation remains pending DIN-SEC-001. JS syntax checked; database migration, Python runtime, browser and legacy compatibility acceptance pending.

## DIN-UI-003 — Itemized menu UI
Shared theme-aware menu styles, compact meal selector, expandable item rows, per-item nonveg toggle, optional allergen field, desktop drag reorder and accessible move buttons. All four interfaces share outlined food symbols and compact item lists; declarations shown only when supplied. Existing API, data and counting unchanged. JS syntax checked on all four pages; live browser, touch drag, dark/light visual and accessibility acceptance pending. Vendor isolation remains pending DIN-SEC-001.

## DIN-UI-004 — Mandatory mobile-first standard
All current and future interfaces must support 320 CSS px and wider, portrait/landscape, 48px primary touch targets, 16px form text, safe-area insets, responsive wrapping, no unintended horizontal overflow, theme and reduced-motion support. Management, vendor, kiosk, employee and HR share final cascade responsive rules; HR menu renderer aligned with structured items. Preserve endpoints, counting and data. Acceptance matrix: 320/360/390/430/768/1024/1440px, Android WebView, iOS WKWebView, Safari/Chrome, both themes, keyboard, menu edits, ordering, confirmation and dashboard. Source checks (five pages, JS syntax, viewport, stylesheet order, renderer) passed; actual browser/device layout and workflow acceptance remain pending. No production deployment or database changes. Vendor isolation remains pending.

## DIN-UI-005 — Compact information density
Mandatory for current and future interfaces: content-driven card heights, compact headings, 6–8px gaps, 10–12px card padding, thin 6px progress tracks, compact food rows and form spacing, no empty status reservation. Preserve 48px primary touch targets, safe areas, wrapping, accessibility and all workflows. Shared stylesheet applies to management, vendor, kiosk, employee and HR; no API, data or counting changes. CSS brace balance and five-page JS syntax/shared stylesheet checks passed. Actual browser/device visual and workflow regression acceptance pending; no production deployment. Existing vendor isolation blocker unchanged.

## DIN-SEC-002 — Admin authentication
Admin username admin; initial password entered privately at deployment, Argon2id hash persisted, no plaintext committed. DB-backed eight-hour opaque hashed sessions, Secure HttpOnly SameSite Strict cookies, global ten-failure/five-minute login throttle, exact HTTPS origin for mutations, logout and password change (revokes sessions). Default-deny route guard protects admin/HR pages, attendance, forecasts, consumption counts, reset and menu writes. Public kiosk/employee submission, consumption recording, collection, menu reads, announcements, health and vendor request counts/timeline remain available. Vendor menu writes now require admin authentication; separate vendor identity/authorization remains pending and admin credentials must not be shared. JS syntax and source checks performed; Python/Docker/PostgreSQL integration, browser sessions, CSRF, rate limits and kiosk/vendor regression acceptance pending. No production deployment. Bootstrap hash retained in restricted .env; change initial password after login.
