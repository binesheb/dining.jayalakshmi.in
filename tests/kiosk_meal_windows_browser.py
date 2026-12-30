"""Optional Playwright/Chromium UI test using synthetic responses, no live server."""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright
from backend.meal_windows import DEFAULT_WINDOWS

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-30"
TOMORROW = "2026-12-31"
MEALS = list(DEFAULT_WINDOWS)


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH", "/usr/bin/chromium"), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1280,"height": 800})
        errors, posts = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        clock = {"value": datetime.fromisoformat(DATE+"T06:00:00+05:30"),"reject":False}
        def route(r):
            path=r.request.url.split("?",1)[0].removeprefix("http://localhost")
            if path=="/kiosk":
                return r.fulfill(content_type="text/html",body=(ROOT/"website/kiosk.html").read_text())
            if path=="/assets/design-system.css":
                return r.fulfill(content_type="text/css",body=(ROOT/"website/design-system.css").read_text())
            if path.endswith("/api/collection"):
                now=clock["value"]; advance=now.strftime("%H:%M")>="16:30"
                data={"date":str(now.date()+timedelta(days=advance)),"today":str(now.date()),"tomorrow":str(now.date()+timedelta(days=1)),
                      "advance":advance,"server_time":now.isoformat(),"cutoff":"16:30","token":"synthetic",
                      "meal_cutoffs":{k:v[0] for k,v in DEFAULT_WINDOWS.items()},"consumption_cutoffs":{k:v[1] for k,v in DEFAULT_WINDOWS.items()}}
            elif path.endswith("/api/menu"):
                data={"menu":{k:"Synthetic menu item" for k in MEALS},"items":{k:[{"name":"Synthetic menu item","nonveg":False}] for k in MEALS}}
            elif path.endswith("/api/announcements"):
                data={"announcements":[]}
            elif path.endswith(("/api/consumption","/api/submissions")):
                payload=r.request.post_data_json
                posts.append((path,payload))
                if clock["reject"]:
                    return r.fulfill(status=409,json={"detail":{"code":"consumption_window_closed","meal":payload["meal"]}})
                data={"recorded":True,"date":payload.get("service_date",payload.get("meal_date"))}
            else:
                data={"status":"ok"}
            return r.fulfill(json=data)
        page.route("http://localhost/**",route)
        page.goto("http://localhost/kiosk")
        def adjust(time,consumed,requested):
            clock["value"]=datetime.fromisoformat(DATE+"T"+time+"+05:30")
            # Refresh exactly as the poll does, then check rendered visibility.
            page.evaluate("refreshCollection()")
            page.wait_for_function("""([c,r])=>consumptionButtons.map((b,i)=>!b.hidden?fields[i]:null).filter(Boolean).join(',')===c.join(',') && buttons.map((b,i)=>!b.hidden?fields[i]:null).filter(Boolean).join(',')===r.join(',')""",arg=[consumed,requested],timeout=8000)
            assert page.locator(".kiosk-lane").nth(0).locator(".meal:visible").count()==len(consumed)
            assert page.locator(".kiosk-lane").nth(1).locator(".meal:visible").count()==len(requested)
        adjust("06:59:00",[],MEALS)
        adjust("07:00:00",["breakfast"],MEALS[1:])
        adjust("10:30:00",[],MEALS[1:])
        adjust("11:00:00",["lunch"],MEALS[2:])
        adjust("15:00:00",["lunch","evening_snacks"],["dinner"])
        adjust("15:30:00",["evening_snacks"],["dinner"])
        adjust("16:30:00",["evening_snacks"],MEALS)
        # Tomorrow requirements and today's eligible consumption coexist.
        page.locator(".kiosk-lane").nth(1).locator(".meal:visible").first.click()
        page.locator("#commit").click()
        page.wait_for_function("!pending&&!busy")
        assert posts[-1][1]["meal_date"]==TOMORROW and posts[-1][1]["breakfast"]
        page.locator("#confirmation-dismiss").click()
        page.locator(".kiosk-lane").nth(0).locator(".meal:visible").first.click()
        page.locator(".kiosk-lane").nth(0).locator(".action").click()
        page.wait_for_function("!pending&&!busy")
        assert posts[-1][1]["service_date"]==DATE and posts[-1][1]["meal"]=="evening_snacks"
        page.locator("#confirmation-dismiss").click()
        # Definitive server-side expiry clears persisted pending instead of endlessly retrying.
        clock["reject"]=True
        page.locator(".kiosk-lane").nth(0).locator(".meal:visible").first.click()
        page.locator(".kiosk-lane").nth(0).locator(".action").click()
        page.wait_for_function("!pending&&!busy")
        assert page.evaluate("localStorage.getItem('dining.pending')") is None
        assert "Nothing was recorded" in page.locator("#status").inner_text()
        adjust("18:00:00",[],MEALS)
        adjust("19:00:00",["dinner"],MEALS)
        adjust("22:30:00",[],MEALS)
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
        browser.close()
        print("Kiosk browser: cutoff boundaries, two dates, submissions, expiry rejection, mobile overflow passed")

if __name__=="__main__":
    run()
