"""Ensure admin dashboard/export/management remain inaccessible without an admin session."""
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from tests.test_dashboard import DashboardTests

client=TestClient(app)
q="?day=2026-12-30&showroom=COK&days=7"
for path in ("/api/admin/dashboard","/api/admin/dashboard.xlsx"):
    assert client.get(path+q).status_code==401
assert client.get("/admin/manage",follow_redirects=False).status_code==303
assert client.get("/assets/dashboard.js").status_code==401
with patch("backend.main.authenticated",return_value=True),patch("backend.main.dashboard_snapshot",return_value=DashboardTests().snapshot("COK")):
    assert client.get("/api/admin/dashboard"+q).status_code==200
    r=client.get("/api/admin/dashboard.xlsx"+q)
    assert r.status_code==200 and r.content.startswith(b"PK") and r.headers["cache-control"]=="no-store"
    assert client.get("/api/admin/dashboard?day=invalid").status_code==422
    assert client.get("/api/admin/dashboard?day=2026-12-30&days=31").status_code==422
print("Admin authentication and input validation passed")
