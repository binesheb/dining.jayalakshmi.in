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
