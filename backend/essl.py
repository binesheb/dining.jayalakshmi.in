import os, json, ssl, logging, threading
from datetime import datetime, date
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit

_ZONE = ZoneInfo("Asia/Kolkata")
_lock = threading.Lock()
_cache = {}

def registry(data):
    if data.get("ok") is not True:
        raise ValueError("Invalid mapping response")
    codes = data["showrooms"]
    if not isinstance(codes, list) or not codes or any(not isinstance(x, str) or not x for x in codes) or len(set(codes)) != len(codes):
        raise ValueError("Invalid showroom list")
    raw = {code: [] for code in codes}
    seen = set()
    for row in data["devices"]:
        device, code = row["deviceId"], row["showroomCode"]
        if type(device) is not int or device <= 0 or device in seen or (code is not None and code not in raw):
            raise ValueError("Invalid device mapping")
        seen.add(device)
        if code is not None:
            raw[code].append(device)
    return raw, {i: code for code, ids in raw.items() for i in ids}

def aggregate(data, day, mapping):
    raw, devices = registry(mapping)
    if data.get("ok") is not True or data.get("date") != str(day):
        raise ValueError("Invalid attendance response")
    rows = data["employees"]
    if len(rows) != data["totalEmployees"] or len({e["employeeCode"] for e in rows}) != len(rows):
        raise ValueError("Invalid unique count")
    counts = {code: 0 if ids else None for code, ids in raw.items()}
    unknown = {}
    for e in rows:
        device = e["deviceId"]
        code = devices.get(device)
        if code is None:
            key = str(device)
            entry = unknown.setdefault(key, {"deviceId": device, "deviceName": e.get("deviceName"), "count": 0})
            entry["count"] += 1
        else:
            counts[code] += 1
    return {"counts": counts, "total": len(rows), "unmapped": list(unknown.values())}

def query(day):
    url = os.environ["HRONE_API_URL"]
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.path != "/api/attendance/latest" or parsed.query or parsed.fragment or parsed.username:
        raise ValueError("Invalid HTTPS endpoint")
    context = ssl.create_default_context(cafile=os.environ.get("HRONE_CA_FILE") or None)
    # Never forward credentials on redirects.
    from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = build_opener(HTTPSHandler(context=context), NoRedirect())
    def get(endpoint):
        req = Request(endpoint, headers={"Authorization": "Bearer " + os.environ["HRONE_API_TOKEN"]})
        with opener.open(req, timeout=25) as response:
            payload = response.read(16 * 1024 * 1024 + 1)
        if len(payload) > 16 * 1024 * 1024:
            raise ValueError("Response too large")
        return json.loads(payload)
    mapping = get(parsed._replace(path="/api/device-showrooms").geturl())
    return aggregate(get(url + "?" + urlencode({"day": str(day)})), day, mapping)

def refresh(day=None):
    day = day or datetime.now(_ZONE).date()
    if os.environ.get("HRONE_ENABLED", "").lower() != "true":
        return
    try:
        data = query(day)
        with _lock:
            _cache[day] = dict(data, received_at=datetime.now(_ZONE), status="live")
            while len(_cache) > 32:
                del _cache[next(iter(_cache))]
    except Exception as exc:
        logging.getLogger(__name__).warning("HRONE attendance failed: %s", type(exc).__name__)
        with _lock:
            _cache.setdefault(day, {})["status"] = "unavailable"

def snapshot(day=None):
    now = datetime.now(_ZONE)
    day = day or now.date()
    with _lock:
        data = dict(_cache.get(day, {}))
    received = data.get("received_at")
    return {"date": str(day), "counts": data.get("counts", {}), "total": data.get("total"),
            "unmapped": data.get("unmapped", []), "received_at": received.isoformat() if received else None,
            "stale": not received or data.get("status") != "live" or (now-received).total_seconds()>90,
            "status": data.get("status", "waiting") if os.environ.get("HRONE_ENABLED", "").lower()=="true" else "disabled"}

def run(stop):
    while not stop.is_set():
        refresh()
        stop.wait(30)
