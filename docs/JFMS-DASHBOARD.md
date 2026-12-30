# JFMS dashboard increment — approved 2026-12-30

All eight items approved by owner. Implementation and verification pending. Extend existing website/index.html and backend/main.py; preserve existing multi-vendor authorization, mobile clients and meal windows. No branches or PRs.

| ID | Acceptance criteria |
|---|---|
| JFMS-DASH-001 | Responsive navigation and authorized showroom selector; keyboard accessible; existing admin actions retained. |
| JFMS-DASH-002 | Four meal counts and reconciled total from existing authoritative events; distinguish loading, zero and failure. |
| JFMS-DASH-003 | Showroom and IST date filters consistently applied server-side; no cross-scope leakage. |
| JFMS-DASH-004 | Read-only Windows HRONE dashboard integration; no direct DB access; show source timestamp and unavailable/stale states; no fabricated counts. |
| JFMS-DASH-005 | Daily meal trend reconciles to filtered totals; missing data distinct from zero. |
| JFMS-DASH-006 | Display authorized vendor menus by date and showroom; preserve vendor permissions. |
| JFMS-DASH-007 | Excel export matches filters and totals; prevent spreadsheet formula injection. |
| JFMS-DASH-008 | Latest activity ordered by timestamp, scoped and refreshed without disrupting controls. |

## Roadmap
1. Audit existing admin UI, API contracts and PRD for overlap.
2. Implement foundation and filters; then counters, menu, trend and timeline.
3. Integrate attendance and export.
4. Run regression, authorization, reconciliation, responsive browser and Docker smoke tests. Verify CI before release; production deployment separate.
