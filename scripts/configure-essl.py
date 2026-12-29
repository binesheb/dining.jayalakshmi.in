"""Interactive host-side configuration; never print credentials."""
import getpass
import json
import os
import pathlib
import re
import subprocess
import tempfile

env = pathlib.Path(".env")
original = env.read_text()
keys = {"ESSL_ENABLED", "ESSL_HOST", "ESSL_PORT", "ESSL_USER", "ESSL_PASSWORD", "ESSL_SHOWROOM_DEVICES"}
base = "\n".join(line for line in original.splitlines() if line.split("=", 1)[0].strip() not in keys)
def ask(label):
    value = input(label).strip()
    if not value:
        raise ValueError("Required value missing")
    return value
def quote(value):
    if any(c in value for c in "\r\n\x00"):
        raise ValueError("Invalid configuration value")
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
host = ask("ESSL SQL host: ")
port = input("SQL port [1433]: ").strip() or "1433"
if not port.isdecimal() or not 1 <= int(port) <= 65535:
    raise ValueError("Invalid port")
user = ask("Read-only SQL username: ")
password = getpass.getpass("SQL password: ")
if not password:
    raise ValueError("Password required")
values = dict(ESSL_ENABLED="true", ESSL_HOST=host, ESSL_PORT=port, ESSL_USER=user, ESSL_PASSWORD=password)
fd, name = tempfile.mkstemp(prefix=".essl-", dir=".")
os.close(fd)
candidate = pathlib.Path(name)
def write():
    candidate.write_text(base + "\n" + "\n".join(k+"="+quote(v) for k,v in values.items())+"\n")
def run(code):
    clean = {k:v for k,v in os.environ.items() if k not in keys}
    return subprocess.check_output(["docker","compose","--env-file",name,"-p","jspl-dining","run","--rm","--no-deps","-T","app","python","-c",code], env=clean, text=True)
try:
    write()
    print("Checking SQL connectivity and discovering devices recorded in the last 30 days...")
    code = """import os,json,pymssql
with pymssql.connect(server=os.environ['ESSL_HOST'],port=os.environ['ESSL_PORT'],user=os.environ['ESSL_USER'],password=os.environ['ESSL_PASSWORD'],database='eBioServerNew',login_timeout=5,timeout=15,encryption='require') as c:
 with c.cursor() as cur:
  cur.execute("SELECT DISTINCT DeviceId FROM dbo.DeviceLogs WHERE LogDate >= DATEADD(day,-30,GETDATE()) ORDER BY DeviceId")
  print(json.dumps([int(row[0]) for row in cur if row[0] is not None]))"""
    devices = json.loads(run(code).strip().splitlines()[-1])
    print("Observed device IDs:", devices)
    mapping = {}
    used = set()
    for showroom in ("PVM","COK","TVM","CLT","MLR","TCR"):
        while True:
            try:
                ids = [int(x.strip()) for x in ask(showroom+" device IDs (comma separated): ").split(",")]
                if len(set(ids)) != len(ids) or any(x <= 0 or x in used for x in ids):
                    raise ValueError()
                if any(x not in devices for x in ids) and input("Some IDs were not observed. Confirm manually verified IDs [yes/no]: ") != "yes":
                    continue
                mapping[showroom] = ids
                used.update(ids)
                break
            except ValueError:
                print("Enter unique positive IDs; no device may belong to two showrooms.")
    values["ESSL_SHOWROOM_DEVICES"] = json.dumps(mapping,separators=(",",":"))
    write()
    print("Testing today's counts:", run("from backend.essl import query_counts,_ZONE; from datetime import datetime; import json; print(json.dumps(query_counts(datetime.now(_ZONE).date())))").strip())
    if input("Enable synchronization with this configuration? [yes/no]: ") != "yes":
        print("Cancelled; existing configuration unchanged.")
        raise SystemExit(1)
    os.replace(candidate, env)
    print("Configuration saved.")
except subprocess.CalledProcessError:
    raise SystemExit("SQL or Docker validation failed; existing configuration unchanged.")
finally:
    candidate.unlink(missing_ok=True)
