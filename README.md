# Jayalakshmi Dining (JFMS)

Internal meal-request, consumption, menu and dining-management system for the Jayalakshmi Silks locations.

## Interfaces
- `/` — authenticated unified administration dashboard: Overview, Analytics, Operations, Planning, Reports and Settings
- `/admin/manage` — authenticated operational controls and configuration
- `/kiosk`, `/employee`, `/vendor`, `/hr` — existing purpose-specific interfaces
- `/health` — health check

## Deployment
The existing Docker Compose setup uses PostgreSQL and FastAPI. Use the repository's management script:
- New install: `bash manage.sh install`
- Existing installation: see `bash manage.sh` usage and use the update operation after backing up PostgreSQL and verifying CI.

Keep the existing `.env`, persistent database volume, HTTPS reverse proxy and HRONE TLS trust configuration. Never commit credentials or delete the database volume to update the application.

## Specifications and checks
- [Master PRD](docs/MASTER_PRD.md)
- [Implementation roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Unified dashboard contract](docs/JFMS-DASHBOARD.md)
- [Dashboard CI](.github/workflows/dashboard.yml)

`python -m unittest tests.test_dashboard` checks aggregation, scope, data availability and XLSX. Dedicated CI checks live synthetic PostgreSQL, auth, browser layout and Docker build. Production validation is separate.
