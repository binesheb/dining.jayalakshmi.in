import getpass, json, os, ssl, re
from pathlib import Path
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler
from datetime import datetime
from zoneinfo import ZoneInfo

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

url = "https://10.10.12.3:8009/api/attendance/latest"
token = getpass.getpass("Dining API token: ").strip()
if not re.fullmatch("[0-9a-fA-F]{64}", token):
    raise SystemExit("Invalid token")
ca = Path("hrone-trust/ca.pem")
if not ca.is_file():
    raise SystemExit("Place verified HRONE CA certificate at hrone-trust/ca.pem first")
context = ssl.create_default_context(cafile=str(ca))
opener = build_opener(HTTPSHandler(context=context), NoRedirect())
with opener.open(Request(url, headers={"Authorization": "Bearer "+token}), timeout=30) as response:
    data = json.load(response)
if data.get("ok") is not True or data["date"] != str(datetime.now(ZoneInfo("Asia/Kolkata")).date()):
    raise SystemExit("Unexpected response")
default = {"PVM":[2,3],"TVM":[5,6,20,23,24],"TCR":[9,21,22],"MLR":[13,25,26],"COK":[7,8],"CO":[1,18,27,28,29],"CLT":[]}
print("Proposed registry:", json.dumps(default))
raw = json.loads(input("Registry JSON (Enter to accept): ") or json.dumps(default))
ids = [i for v in raw.values() for i in v]
if not raw or any(type(i) is not int or i <= 0 for i in ids) or len(ids)!=len(set(ids)):
    raise SystemExit("Invalid registry")
print("Verified unique staff:", data["totalEmployees"])
env = Path(".env")
settings = {"HRONE_ENABLED":"true","HRONE_API_URL":url,"HRONE_API_TOKEN":token,"HRONE_SHOWROOM_DEVICES":json.dumps(raw,separators=(",",":"))}
lines = [line for line in env.read_text().splitlines() if line.split("=",1)[0] not in settings]
lines += [k+"="+v for k,v in settings.items()]
tmp = env.with_name(".env.hrone.tmp")
fd = os.open(tmp, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
with os.fdopen(fd,"w") as out:
    out.write("\n".join(lines)+"\n")
os.replace(tmp,env)
print("Configuration saved")
