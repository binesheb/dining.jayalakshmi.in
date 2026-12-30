# Unified JFMS dashboard — 2026-12-30

Owner-approved JFMS-DASH-001–008. The authenticated root dashboard now replaces the stacked legacy reporting layouts. Operational forms remain in the authenticated management workspace at `/admin/manage`; no kiosk, HR, vendor, mobile app, authentication, or write API contract has been changed.

| Area | Implementation |
|---|---|
| Overview | Attendance, recorded requested/consumed events, completeness-aware ratio, four meal comparisons and location table |
| Analytics | 7/14/30-day trends from the same grouped query as the selected date totals |
| Operations | Recent scoped request/consumption activity, current kiosk registrations and links to existing corrections/reconciliation |
| Planning | Published vendor menus from active date-valid assignments when the additive schema exists; separately labelled shared legacy menu; existing company-wide tomorrow forecast only in All locations |
| Reports | Native XLSX with metadata, per-location/per-meal rows and trend data; no formula cells; export regenerates an authoritative snapshot using the same filters |
| Settings | Links to retained location, HR, vendor, meal window, kiosk, portal and admin controls |

## Data contract
`GET /api/admin/dashboard?day=YYYY-MM-DD&showroom=*&days=7` and `GET /api/admin/dashboard.xlsx` are protected by existing admin middleware. Location codes are registry-validated; dates are IST service dates from 2000-01-01 through tomorrow; range 1–30 days. Queries run in a repeatable-read read-only transaction after registry/attendance lookup. Requests after the latest reset and attributed consumption are grouped by date and location. A location with no rows is unknown/no records; a known meal count of zero remains numeric zero. The recorded subtotal is shown with coverage (locations with records / selected locations). Unassigned records are excluded and separately counted only for All locations. Attendance is the existing read-only HRONE snapshot, displayed only when live, date-matched and non-stale. Attendance and meal totals are not unique diners.

The optional standalone vendor schema is detected rather than automatically migrated. Published menus are read only; no new vendor permissions are granted. Existing shared menus and advisory company-wide forecast are not represented as location-specific.

## Verification and deployment gate
- Local: Python compilation, JS syntax, legacy management script syntax, five unit tests including reconciliation/missing data/scope and XLSX readback.
- CI: real disposable PostgreSQL with reset, unassigned, optional vendor schema and draft isolation fixtures; auth/validation checks; Chromium 320–1440px and theme/navigation/download; Docker build.
- Production release requires successful CI plus live authorized smoke test, HRONE source validation, real vendor assignment verification (if enabled), and a database backup. No production migration or deployment is performed by this change.

The older `/api/admin/showroom-overview`, `/api/admin/dashboard-trends` and legacy write routes remain for compatibility. Only the new dashboard reports use the unified snapshot.
