# JSPL-JFMS-PRD-002 v1.0 — Approved
Parent: JSPL-JFMS-PRD-001. Repository and domain dining.jayalakshmi.in.
## v0.0.1 only
MVP-001 Four options: breakfast, lunch, evening snacks, dinner.
002 Independent multi-selection. 003 Commit button. 004 Increment selected counters once per transaction. 005 Success confirmation. 006 Clear after success. 007 Website consolidated counters. 008 Automatic refresh. 009 Daily counts Asia/Kolkata. 010 Preserve history. 011 Idempotent retries and repeated taps. 012 Connectivity status. 013 In-app GitHub APK updater with version comparison, release notes, integrity and signing verification, Android installation confirmation. 014 Installed version. 015 Initial server configuration.
Store UUID, meal date, four booleans, device ID and timestamp. No employee identity, HRONE, biometrics or complex administration yet. Intentional repeat submissions by the same person cannot be prevented. Restrict API access using provisioned credentials; no embedded secrets. Native Kotlin/Compose, HTML/CSS/JS, FastAPI, PostgreSQL, Docker, proposed port 3006. Preserve configuration across updates.
## Release gates
Install signed APK; verify independent selections, empty rejection, successful reset, live counters, concurrency, retry idempotency, persistence, midnight rollover, unauthorized access rejection, updater, Docker install/update, downloadable signed APK. No unverified readiness claims.
## Governance
Main branch; implement only approved milestone; test, verify, document and release before next. Master PRD remains final scope. Public repository must contain no secrets or employee data.

## Approved kiosk clarification — v0.0.1
APK is a shared dedicated kiosk, full-screen, touch-first, adaptive portrait/landscape, four large independent meal buttons and Commit. No employee login. Keep screen awake while operating. Clear selections only after durable server acknowledgement; show brief success and immediately accept next employee. Disable Commit while in flight; retry uncertain submissions with the same UUID. Show connectivity and synchronization status; do not falsely report success offline. Website must receive committed count changes automatically in real time (target within one second on healthy network), with initial snapshot, reconnect/resnapshot and date rollover. Prefer server-sent events with authenticated access; polling only as fallback. Verify with two kiosks and a dashboard, concurrent commits, disconnect/reconnect, duplicate retries and midnight rollover. Android managed lock-task mode requires device provisioning; immersive UI alone is not device lockdown. No later milestone authorized.

## ARC-001 — approved architecture revision
Supersedes conflicting native UI requirements: responsive server-hosted /kiosk is the canonical meal selection UI, / is dashboard. Android is a lightweight HTTPS WebView wrapper with immersive mode, keep-awake, reconnect and secure native APK updater. Web changes deploy through manage.sh update without APK replacement. Preserve pending UUID submissions across reloads; reload only when idle. Authenticated live events target one second. PWA support and managed lock-task provisioning are required before claiming those capabilities. Retain existing package identity, persistent signing, Docker/PostgreSQL and later hardware integration. Scope remains v0.0.1.

## UI-001 v1.0 — approved
Responsive shared kiosk and dashboard, neutral canvas, large meal cards, explicit selection and submission states, live counts and totals. v0.0.1 intentionally anonymous: no login or API key required for either interface or API. Supersedes prior authentication requirements for this milestone only; restrict access at network perimeter until authentication milestone. UUID idempotency retained. One-second polling is initial synchronization; SSE remains pending.

## ESSL-001-R1 — approved independent attendance integration
Dining-only read-only SQL connectivity to existing ESSL; no ADMS or HRONE modifications. Latest mapped attendance punch per distinct employee code determines showroom, ignoring direction and assigned showroom. All six mappings required; PVM display only initially. Refresh every 30 seconds; missing/stale distinct from zero. Disabled by default; source implemented, Docker build and live verification pending. ESSL-002 configurable showroom selection remains pending approval. See ESSL-001.md.

## ESSL configuration wizard — approved
`bash manage.sh essl` prompts for read-only SQL credentials, discovers device IDs observed in the last 30 days, validates six showroom mappings and tests current counts before saving configuration. Recreates only the application container. Failed preflight leaves existing configuration unchanged. Runtime errors log exception class without credentials. Live SQL verification required on deployment.

## DIN-ESSL-002 — HRONE attendance integration
Approved replacement of direct SQL with authenticated HTTPS HRONE latest-attendance API. Configurable device registry, aggregate-only response, unmapped devices, 30-second polling, stale indicator and historical date selection. Configure using `bash manage.sh hrone` with verified certificate chain in `hrone-trust/ca.pem`. Production operator output on 2026-12-29 17:55:52 IST confirms live, non-stale API, total 1115, PVM 311, TVM 251, TCR 202, MLR 165, COK 150, CO 36, CLT null, no unmapped observed devices. Counts reconcile. Corporate mapping provisional; Calicut mapping pending. Dashboard rendering, historical queries, outage and rollover tests remain pending; do not claim full acceptance. No payroll changes in this Dining milestone.

## DIN-ESSL-003 — Central showroom mapping
Dining reads `/api/device-showrooms` and `/api/attendance/latest` from the same authenticated HTTPS HRONE server each synchronization. Device IDs alone determine showroom; unassigned or absent devices remain unmapped. No local registry or mapping edits. Failure retains last good aggregate in memory and marks it stale. Historical counts use current mapping, not historical mapping versions. Source implementation committed; production endpoint and deployment verification pending. Existing credentials and certificate retained.

### DIN-ESSL-003 production acceptance evidence — 2026-12-29
Operator-provided live API output at 19:30:15 IST showed 1115 unique employees, 1085 mapped and 30 unmapped across device IDs 1, 27, 29. After HRONE mapping correction, output at 19:32:45 IST showed COK 150, PVM 310, TVM 251, CLT 0, MLR 165, TCR 202, CO 37; total 1115, unmapped [], stale false, status live. Sum reconciles. Central mapping refresh and live count acceptance passed. Independent physical attendance accuracy, CLT zero confirmation, historical mapping semantics and outage/rollover tests remain unverified. No claim of full regression acceptance.

## DIN-UX-004 — Approved revised meal progress bar
Reverted at user request. Previous kiosk progress styling restored; no further implementation authorized.
