"""Browser contract tests with deterministic synthetic admin API responses."""
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from datetime import timedelta,date
from playwright.sync_api import sync_playwright
from backend.dashboard import MEALS,aggregate
from tests.test_dashboard import DashboardTests

ROOT=Path("website")
def route(r):
    u=urlsplit(r.request.url)
    if u.path=="/api/admin/dashboard":
        params=parse_qs(u.query)
        day=params["day"][0];scope=params["showroom"][0];period=int(params["days"][0])
        s=DashboardTests().snapshot(scope)
        s["date"]=day;s["period"]=period
        return r.fulfill(json=s)
    if u.path=="/api/forecast":
        return r.fulfill(json={"target_date":"2026-12-31","sample_days":5,"meals":{k:{"estimate":3,"adjusted_estimate":4} for k in MEALS}})
    if u.path=="/api/admin/dashboard.xlsx":
        from backend.dashboard import workbook
        return r.fulfill(status=200,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",body=workbook(DashboardTests().snapshot()))
    mapping={"/":("index.html","text/html"),"/assets/dashboard.css":("dashboard.css","text/css"),"/assets/dashboard.js":("dashboard.js","application/javascript")}
    if u.path in mapping:
        filename,content_type=mapping[u.path]
        return r.fulfill(status=200,content_type=content_type,body=(ROOT/filename).read_text())
    return r.fulfill(status=404,body="Not found")

with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1440,"height":900},accept_downloads=True)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("https://dining.test/**",route)
    page.goto("https://dining.test/")
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Updated')")
    assert "6" in page.locator("#metrics").inner_text()
    assert "NaN" not in page.locator("#metrics").inner_text()
    for width in [320,360,390,768,1024,1440]:
        page.set_viewport_size({"width":width,"height":850})
        for view in ["overview","analytics","operations","planning","reports","settings"]:
            page.locator(f'[data-view="{view}"]').click()
            assert page.locator("#"+view).is_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(width,view)
    page.locator('[data-view="overview"]').click()
    page.locator("#scope").select_option("COK")
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Updated')")
    assert "Palarivattom" not in page.locator("#locations").inner_text()
    assert "—" in page.locator("#metrics").inner_text()
    page.locator("#theme").click()
    assert page.locator("html").get_attribute("data-theme")=="dark"
    page.locator('[data-view="reports"]').click()
    with page.expect_download() as d:page.locator("#export").click()
    assert d.value.suggested_filename.endswith(".xlsx")
    assert not errors,errors
    browser.close()
print("Browser navigation, filtering, theme, export and 320–1440 px layout passed")
