import os
import logging
import json
import threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_lock = threading.Lock()
_cache = {}
_ZONE = ZoneInfo("Asia/Kolkata")
_SHOWROOMS = {"PVM", "COK", "TVM", "CLT", "MLR", "TCR"}

def mapping():
    raw = json.loads(os.environ.get("ESSL_SHOWROOM_DEVICES") or "{}")
    if set(raw) != _SHOWROOMS:
        raise ValueError("All six showroom mappings required")
    result = {}
    for showroom, ids in raw.items():
        if not isinstance(ids, list) or not ids:
            raise ValueError("Empty device mapping")
        for device in ids:
            if type(device) is not int or device <= 0 or device in result:
                raise ValueError("Invalid or duplicate device")
            result[device] = showroom
    if len(result) > 1000:
        raise ValueError("Too many devices")
    return result

def query_counts(day):
    import pymssql
    devices = mapping()
    start = datetime.combine(day, datetime.min.time())
    placeholders = ",".join(["%s"] * len(devices))
    sql = ("WITH Latest AS (SELECT DeviceId, ROW_NUMBER() OVER "
           "(PARTITION BY LTRIM(RTRIM(EmployeeCode)) ORDER BY LogDate DESC, DeviceLogId DESC) AS rn "
           "FROM eBioServerNew.dbo.DeviceLogs WHERE LogDate >= %s AND LogDate < %s "
           "AND EmployeeCode IS NOT NULL AND LTRIM(RTRIM(EmployeeCode)) <> '' "
           "AND DeviceId IN (" + placeholders + ")) "
           "SELECT DeviceId, COUNT_BIG(*) FROM Latest WHERE rn=1 GROUP BY DeviceId")
    counts = dict.fromkeys(_SHOWROOMS, 0)
    with pymssql.connect(server=os.environ["ESSL_HOST"], port=os.environ.get("ESSL_PORT", "1433"),
                         user=os.environ["ESSL_USER"], password=os.environ["ESSL_PASSWORD"],
                         database="eBioServerNew", login_timeout=5, timeout=10,
                         autocommit=True, encryption="require") as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (start, start + timedelta(days=1), *devices))
            for device, count in cur:
                counts[devices[int(device)]] += int(count)
    return counts

def refresh():
    now = datetime.now(_ZONE)
    day = now.date()
    if os.environ.get("ESSL_ENABLED", "").lower() != "true":
        with _lock:
            _cache.clear()
            _cache.update(status="disabled")
        return
    try:
        counts = query_counts(day)
        with _lock:
            _cache.update(date=day, counts=counts, received_at=datetime.now(_ZONE), status="live")
    except Exception as exc:
        logging.getLogger(__name__).warning("ESSL synchronization failed: %s", type(exc).__name__)
        with _lock:
            _cache["status"] = "unavailable"

def snapshot():
    now = datetime.now(_ZONE)
    with _lock:
        data = dict(_cache)
    valid = data.get("date") == now.date()
    received = data.get("received_at") if valid else None
    return {"showroom":"PVM", "date":str(now.date()),
            "count":data["counts"]["PVM"] if valid else None,
            "received_at":received.isoformat() if received else None,
            "stale":not received or data.get("status") != "live" or (now-received).total_seconds()>90,
            "status":data.get("status","waiting")}

def run(stop):
    while not stop.is_set():
        refresh()
        stop.wait(30)
