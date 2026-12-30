import os
from typing import Literal
import hmac
import hashlib
from datetime import timedelta
from datetime import datetime, date as Date
from zoneinfo import ZoneInfo
from uuid import UUID
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StrictBool, Field
import psycopg
from pathlib import Path
from backend.meal_windows import DEFAULT_WINDOWS, resolve_windows, meal_state, advance_cutoff

app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)

import secrets
import base64
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi.responses import JSONResponse, RedirectResponse

ADMIN_COOKIE = "dining_admin"
ADMIN_ORIGIN = "https://dining.jayalakshmi.in"
password_hasher = PasswordHasher()
PORTALS = ("kiosk","hr","vendor","employee")
PUBLIC_ROUTES = {("GET","/health"),("GET","/assets/design-system.css"),("GET","/login"),("POST","/api/auth/login")}
PORTAL_ROUTES = {
    "kiosk": {("GET","/api/collection"),("GET","/api/menu"),("GET","/api/announcements"),("POST","/api/submissions"),("POST","/api/consumption")},
    "employee": {("GET","/api/menu"),("POST","/api/submissions")},
    "vendor": {("GET","/api/counts"),("GET","/api/menu"),("PUT","/api/menu")},
    "hr": {("GET","/api/counts"),("GET","/api/timeline"),("GET","/api/menu"),("GET","/api/attendance")},
}
def portal_enabled(portal):
    with db() as conn:
        row=conn.execute("SELECT enabled FROM portal_settings WHERE portal=%s",(portal,)).fetchone()
        return bool(row and row[0])

def portal_disabled_response(page=False):
    headers={"Cache-Control":"no-store","Retry-After":"5"}
    if page:
        return HTMLResponse("<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>Dining unavailable</title></head><body style='font:16px system-ui;padding:24px'><h1>Portal unavailable</h1><p>This portal has been temporarily disabled by management.</p><button onclick='location.reload()'>Try again</button></body></html>",status_code=503,headers=headers)
    return JSONResponse({"detail":"Portal disabled","code":"portal_disabled"},status_code=503,headers=headers)

class PortalChange(BaseModel):
    enabled: StrictBool

@app.get("/api/admin/portals")
def portal_settings():
    with db() as conn:
        rows=conn.execute("SELECT portal,enabled FROM portal_settings ORDER BY portal").fetchall()
        audit=conn.execute("SELECT portal,previous_enabled,enabled,changed_at,actor FROM portal_audit ORDER BY id DESC LIMIT 20").fetchall()
    return {"portals":dict(rows),"audit":[dict(zip(("portal","previous_enabled","enabled","changed_at","actor"),row)) for row in audit]}

@app.put("/api/admin/portals/{portal}")
def change_portal(portal: Literal["kiosk","hr","vendor","employee"],value: PortalChange):
    with db() as conn:
        previous=conn.execute("SELECT enabled FROM portal_settings WHERE portal=%s FOR UPDATE",(portal,)).fetchone()[0]
        if previous != value.enabled:
            conn.execute("UPDATE portal_settings SET enabled=%s WHERE portal=%s",(value.enabled,portal))
            conn.execute("INSERT INTO portal_audit(portal,previous_enabled,enabled,actor) VALUES (%s,%s,%s,'admin')",(portal,previous,value.enabled))
    return {"portal":portal,"enabled":value.enabled}

def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def authenticated(request):
    token = request.cookies.get(ADMIN_COOKIE, "")
    if not token or len(token) > 128:
        return False
    with db() as conn:
        return conn.execute("SELECT 1 FROM admin_sessions WHERE token_hash=%s AND expires_at>now()", (token_digest(token),)).fetchone() is not None

@app.middleware("http")
async def admin_guard(request, call_next):
    from starlette.concurrency import run_in_threadpool
    path = request.url.path
    method = request.method
    if path=="/hr" or path=="/hr/login" or path.startswith("/api/hr/") or path.startswith("/portal/hr/"):
        if not await run_in_threadpool(portal_enabled,"hr"):
            return portal_disabled_response(page=path in ("/hr","/hr/login"))
        if (method,path) not in {("GET","/hr/login"),("POST","/api/hr/login")}:
            identity=await run_in_threadpool(hr_identity,request)
            if not identity:
                if path=="/hr" and method=="GET":
                    return RedirectResponse("/hr/login",status_code=303)
                return JSONResponse({"detail":"HR authentication required"},status_code=401)
            request.state.hr=identity
            if method not in ("GET","HEAD","OPTIONS") and request.headers.get("origin")!=ADMIN_ORIGIN:
                return JSONResponse({"detail":"Invalid origin"},status_code=403)
            if (method,path) not in {("GET","/hr"),("GET","/api/hr/me"),("GET","/api/hr/attendance"),("GET","/api/hr/meals"),("POST","/api/hr/logout"),("POST","/api/hr/password")}:
                return JSONResponse({"detail":"Showroom-scoped data unavailable"},status_code=403)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        return response
    if path=="/api/kiosk/pair" and method=="POST":
        if not await run_in_threadpool(portal_enabled,"kiosk"):
            return portal_disabled_response()
        return await call_next(request)
    if path in ("/api/vendor-menu/login","/api/vendor-menu/logout","/api/vendor-menu/status"):
        if not await run_in_threadpool(portal_enabled,"vendor"):
            return portal_disabled_response()
        if (method,path) not in {("POST","/api/vendor-menu/login"),("POST","/api/vendor-menu/logout"),("GET","/api/vendor-menu/status")}:
            return JSONResponse({"detail":"Not found"},status_code=404)
        if method=="POST" and request.headers.get("origin")!=ADMIN_ORIGIN:
            return JSONResponse({"detail":"Invalid origin"},status_code=403)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        return response
    portal = None
    scoped = False
    parts = path.split("/")
    if len(parts)==2 and parts[1] in PORTALS:
        portal=parts[1]
    elif len(parts)>=5 and parts[1]=="portal" and parts[2] in PORTALS:
        portal=parts[2]
        target="/"+"/".join(parts[3:])
        if (method,target) not in PORTAL_ROUTES[portal]:
            return JSONResponse({"detail":"Not found"},status_code=404)
        scoped=True
    if portal and not await run_in_threadpool(portal_enabled,portal):
        return portal_disabled_response(page=not scoped)
    public = (method,path) in PUBLIC_ROUTES or (portal in ("kiosk","employee","vendor") and (method=="GET" or (scoped and portal in ("kiosk","employee") and method=="POST")))
    if not public:
        if not (await run_in_threadpool(authenticated, request) or (scoped and portal=="vendor" and method=="PUT" and target=="/api/menu" and await run_in_threadpool(vendor_menu_authenticated,request))):
            if method == "GET" and path in ("/", "/admin", "/admin/manage", "/hr"):
                return RedirectResponse("/login", status_code=303)
            return JSONResponse({"detail":"Authentication required"}, status_code=401)
        if method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin") != ADMIN_ORIGIN:
            return JSONResponse({"detail":"Invalid request origin"}, status_code=403)
    request.state.submission_portal=portal
    if scoped:
        request.scope["path"]=target
        request.scope["raw_path"]=target.encode()
    response = await call_next(request)
    if portal or not public or path.startswith("/api/auth/") or path == "/login":
        response.headers["Cache-Control"] = "no-store"
    return response

class AdminLogin(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=256)

class PasswordChange(BaseModel):
    current: str = Field(max_length=256)
    replacement: str = Field(min_length=12,max_length=256)

@app.get("/login", response_class=HTMLResponse)
def login_page():
    return HTMLResponse(Path("/app/website/login.html").read_text(), headers={"Cache-Control":"no-store"})

@app.post("/api/auth/login")
def admin_login(value: AdminLogin, request: Request):
    if request.headers.get("origin") != ADMIN_ORIGIN:
        raise HTTPException(403,"Invalid request origin")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482017)")
        conn.execute("DELETE FROM admin_attempts WHERE attempted_at < now()-interval '5 minutes'")
        if conn.execute("SELECT count(*) FROM admin_attempts").fetchone()[0] >= 10:
            return JSONResponse({"detail":"Try again in five minutes"},status_code=429)
        row = conn.execute("SELECT password_hash FROM admin_account WHERE id=1").fetchone()
        valid = False
        if row:
            try:
                valid = password_hasher.verify(row[0],value.password) and hmac.compare_digest(value.username.encode(),b"admin")
            except VerificationError:
                pass
        if not valid:
            conn.execute("INSERT INTO admin_attempts DEFAULT VALUES")
            return JSONResponse({"detail":"Invalid credentials"},status_code=401)
        conn.execute("DELETE FROM admin_attempts")
        conn.execute("DELETE FROM admin_sessions WHERE expires_at<=now()")
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO admin_sessions(token_hash,expires_at) VALUES (%s,now()+interval '8 hours')",(token_digest(token),))
    response = JSONResponse({"ok":True})
    response.set_cookie(ADMIN_COOKIE,token,max_age=28800,secure=True,httponly=True,samesite="strict",path="/")
    return response

@app.post("/api/auth/logout")
def admin_logout(request: Request):
    with db() as conn:
        conn.execute("DELETE FROM admin_sessions WHERE token_hash=%s",(token_digest(request.cookies.get(ADMIN_COOKIE,"")),))
    response=JSONResponse({"ok":True})
    response.delete_cookie(ADMIN_COOKIE,path="/",secure=True,httponly=True,samesite="strict")
    return response

@app.post("/api/auth/password")
def admin_password(value: PasswordChange):
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482017)")
        row=conn.execute("SELECT password_hash FROM admin_account WHERE id=1").fetchone()
        try:
            valid=bool(row and password_hasher.verify(row[0],value.current))
        except VerificationError:
            valid=False
        if not valid:
            raise HTTPException(403,"Invalid current password")
        conn.execute("UPDATE admin_account SET password_hash=%s WHERE id=1",(password_hasher.hash(value.replacement),))
        conn.execute("DELETE FROM admin_sessions")
    return {"ok":True}


HR_COOKIE = "dining_hr"

def hr_identity(request):
    token=request.cookies.get(HR_COOKIE,"")
    if not token or len(token)>128:
        return None
    with db() as conn:
        return conn.execute("SELECT a.username,a.showrooms FROM hr_sessions s JOIN hr_accounts a ON a.username=s.username WHERE s.token_hash=%s AND s.expires_at>now() AND a.enabled",(token_digest(token),)).fetchone()

class HRAccount(BaseModel):
    showrooms: list[str] = Field(min_length=1,max_length=100)
    enabled: StrictBool = True
    password: str | None = Field(default=None,min_length=12,max_length=256)

@app.get("/api/admin/hr-accounts")
def hr_accounts():
    with db() as conn:
        rows=conn.execute("SELECT username,showrooms,enabled FROM hr_accounts ORDER BY username").fetchall()
    return {"accounts":[dict(zip(("username","showrooms","enabled"),r)) for r in rows],"showrooms":active_showroom_codes()}

@app.put("/api/admin/hr-accounts/{username}")
def save_hr_account(username: str,value: HRAccount):
    import re
    username=username.lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,64}",username) or username=="admin":
        raise HTTPException(422,"Invalid HR username")
    codes=sorted(set(value.showrooms))
    if not set(codes)<=set(active_showroom_codes()):
        raise HTTPException(422,"Select registered showrooms from attendance registry")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482018)")
        row=conn.execute("SELECT password_hash FROM hr_accounts WHERE username=%s",(username,)).fetchone()
        if not row and not value.password:
            raise HTTPException(422,"Initial password required")
        digest=password_hasher.hash(value.password) if value.password else row[0]
        conn.execute("INSERT INTO hr_accounts(username,password_hash,showrooms,enabled) VALUES (%s,%s,%s,%s) ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash,showrooms=excluded.showrooms,enabled=excluded.enabled",(username,digest,codes,value.enabled))
        conn.execute("DELETE FROM hr_sessions WHERE username=%s",(username,))
        conn.execute("INSERT INTO hr_audit(username,action) VALUES (%s,'account saved')",(username,))
    return {"ok":True}

@app.get("/hr/login",response_class=HTMLResponse)
def hr_login_page():
    return HTMLResponse(Path("/app/website/hr-login.html").read_text(),headers={"Cache-Control":"no-store"})

@app.post("/api/hr/login")
def hr_login(value: AdminLogin,request: Request):
    if request.headers.get("origin")!=ADMIN_ORIGIN:
        raise HTTPException(403,"Invalid origin")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482018)")
        conn.execute("DELETE FROM hr_attempts WHERE attempted_at<now()-interval '5 minutes'")
        if conn.execute("SELECT count(*) FROM hr_attempts").fetchone()[0]>=20:
            return JSONResponse({"detail":"Try again later"},status_code=429)
        row=conn.execute("SELECT username,password_hash,enabled FROM hr_accounts WHERE username=%s",(value.username.lower(),)).fetchone()
        try:
            valid=bool(row and password_hasher.verify(row[1],value.password) and row[2])
        except VerificationError:
            valid=False
        if not valid:
            conn.execute("INSERT INTO hr_attempts DEFAULT VALUES")
            return JSONResponse({"detail":"Invalid credentials"},status_code=401)
        token=secrets.token_urlsafe(32)
        conn.execute("DELETE FROM hr_sessions WHERE expires_at<=now()")
        conn.execute("INSERT INTO hr_sessions VALUES (%s,%s,now()+interval '8 hours')",(token_digest(token),row[0]))
    response=JSONResponse({"ok":True})
    response.set_cookie(HR_COOKIE,token,max_age=28800,secure=True,httponly=True,samesite="strict",path="/")
    return response

@app.get("/api/hr/me")
def hr_me(request: Request):
    identity=request.state.hr
    return {"username":identity[0],"showrooms":identity[1]}

@app.post("/api/hr/logout")
def hr_logout(request: Request):
    with db() as conn:
        conn.execute("DELETE FROM hr_sessions WHERE token_hash=%s",(token_digest(request.cookies.get(HR_COOKIE,"")),))
    response=JSONResponse({"ok":True})
    response.delete_cookie(HR_COOKIE,path="/",secure=True,httponly=True,samesite="strict")
    return response

@app.post("/api/hr/password")
def hr_password(value: PasswordChange,request: Request):
    username=request.state.hr[0]
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482018)")
        row=conn.execute("SELECT password_hash FROM hr_accounts WHERE username=%s AND enabled",(username,)).fetchone()
        try:
            valid=bool(row and password_hasher.verify(row[0],value.current))
        except VerificationError:
            valid=False
        if not valid:
            raise HTTPException(403,"Invalid current password")
        conn.execute("UPDATE hr_accounts SET password_hash=%s WHERE username=%s",(password_hasher.hash(value.replacement),username))
        conn.execute("DELETE FROM hr_sessions WHERE username=%s",(username,))
    return {"ok":True}

@app.get("/api/hr/attendance")
def hr_attendance(request: Request,day: str=""):
    data=attendance_all(day)
    counts={k:v for k,v in data.get("counts",{}).items() if k in request.state.hr[1]}
    return {"date":data.get("date"),"counts":counts,"total":sum(counts.values()) if counts and all(v is not None for v in counts.values()) else None,"stale":data.get("stale",True),"status":data.get("status"),"received_at":data.get("received_at")}


class KioskRegistration(BaseModel):
    showroom: str = Field(min_length=1,max_length=12)

@app.post("/api/admin/kiosks")
def register_kiosk(value: KioskRegistration):
    if value.showroom not in active_showroom_codes():
        raise HTTPException(422,"Unknown showroom")
    token=secrets.token_urlsafe(32)
    with db() as conn:
        row=conn.execute("INSERT INTO kiosk_credentials(token_hash,showroom) VALUES (%s,%s) RETURNING id",(token_digest(token),value.showroom)).fetchone()
    return {"id":row[0],"token":token}


def showroom_registry():
    with db() as conn:
        for code in essl.snapshot().get("counts",{}):
            conn.execute("INSERT INTO dining_showrooms(code,name) VALUES (%s,%s) ON CONFLICT DO NOTHING",(code,code))
        rows=conn.execute("SELECT code,name,active,kind FROM dining_showrooms ORDER BY code").fetchall()
    return [dict(zip(("code","name","active","kind"),r)) for r in rows]

def active_showroom_codes():
    return [r["code"] for r in showroom_registry() if r["active"]]

class ShowroomProfile(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    active: StrictBool = True
    kind: Literal["showroom","office","other"]="showroom"

@app.get("/api/admin/showrooms")
def admin_showrooms():
    return {"showrooms":showroom_registry()}

@app.put("/api/admin/showrooms/{code}")
def save_showroom(code: str,value: ShowroomProfile):
    import re
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,11}",code) or code=="ALL" or not value.name.strip():
        raise HTTPException(422,"Invalid showroom profile")
    with db() as conn:
        conn.execute("INSERT INTO dining_showrooms(code,name,active,kind) VALUES (%s,%s,%s,%s) ON CONFLICT(code) DO UPDATE SET name=excluded.name,active=excluded.active,kind=excluded.kind,updated_at=now()",(code,value.name.strip(),value.active,value.kind))
    return {"ok":True}

@app.get("/api/admin/showroom-overview")
def showroom_overview(day: Date,showroom: str="*"):
    registry=showroom_registry()
    codes=[r["code"] for r in registry]
    if showroom!="*" and showroom not in codes:
        raise HTTPException(404,"Unknown showroom")
    scope=codes if showroom=="*" else [showroom]
    attendance=attendance_all(str(day))
    live=attendance.get("date")==str(day) and attendance.get("status")=="live" and not attendance.get("stale",True)
    with db() as conn:
        requests=conn.execute("SELECT showroom,count(*) FILTER (WHERE breakfast),count(*) FILTER (WHERE lunch),count(*) FILTER (WHERE evening_snacks),count(*) FILTER (WHERE dinner) FROM submissions WHERE meal_date=%s AND showroom=ANY(%s) AND created_at>COALESCE((SELECT reset_at FROM counter_resets WHERE meal_date=%s),'-infinity'::timestamptz) GROUP BY showroom",(day,scope,day)).fetchall()
        consumed=conn.execute("SELECT showroom,meal,count(*) FROM meal_consumption WHERE service_date=%s AND showroom=ANY(%s) GROUP BY showroom,meal",(day,scope)).fetchall()
        unassigned=conn.execute("SELECT (SELECT count(*) FROM submissions WHERE meal_date=%s AND showroom IS NULL),(SELECT count(*) FROM meal_consumption WHERE service_date=%s AND showroom IS NULL)",(day,day)).fetchone()
    req={r[0]:dict(zip(MENU_FIELDS,r[1:])) for r in requests}
    con={}
    for code,meal,n in consumed:
        con.setdefault(code,dict.fromkeys(MENU_FIELDS,0))[meal]=n
    return {"date":str(day),"showrooms":[dict(r,attendance=attendance.get("counts",{}).get(r["code"]) if live else None,requested=req.get(r["code"]),consumed=con.get(r["code"])) for r in registry if r["code"] in scope],"unassigned":{"request_records":unassigned[0],"consumption_records":unassigned[1]} if showroom=="*" else None}

@app.get("/api/admin/dashboard-trends")
def dashboard_trends(day: Date, showroom: str="*", days: int=Query(7, ge=1, le=30)):
    codes=[r["code"] for r in showroom_registry()]
    if showroom!="*" and showroom not in codes:
        raise HTTPException(404,"Unknown showroom")
    scope=codes if showroom=="*" else [showroom]
    start=day-timedelta(days=days-1)
    with db() as conn:
        requests=conn.execute("""SELECT s.meal_date, sum(s.breakfast::int+s.lunch::int+s.evening_snacks::int+s.dinner::int)
            FROM submissions s LEFT JOIN counter_resets r ON r.meal_date=s.meal_date
            WHERE s.meal_date BETWEEN %s AND %s AND s.showroom=ANY(%s)
            AND s.created_at>COALESCE(r.reset_at,'-infinity'::timestamptz)
            GROUP BY s.meal_date""",(start,day,scope)).fetchall()
        consumed=conn.execute("""SELECT service_date,count(*) FROM meal_consumption
            WHERE service_date BETWEEN %s AND %s AND showroom=ANY(%s) GROUP BY service_date""",(start,day,scope)).fetchall()
    req,con=dict(requests),dict(consumed)
    return {"date":str(day),"showroom":showroom,"days":[{"date":str(d),"requested":req.get(d),"consumed":con.get(d)} for d in (start+timedelta(days=i) for i in range(days))]}

@app.get("/api/admin/kiosks")
def list_kiosks():
    with db() as conn:
        rows=conn.execute("SELECT id,showroom,enabled FROM kiosk_credentials ORDER BY id").fetchall()
    return {"kiosks":[dict(zip(("id","showroom","enabled"),r)) for r in rows],"showrooms":active_showroom_codes()}

@app.delete("/api/admin/kiosks/{id}")
def revoke_kiosk(id: int):
    with db() as conn:
        conn.execute("UPDATE kiosk_credentials SET enabled=false WHERE id=%s",(id,))
    return {"ok":True}

class KioskPair(BaseModel):
    token: str = Field(min_length=32,max_length=128)

@app.post("/api/kiosk/pair")
def pair_kiosk(value: KioskPair,request: Request):
    if request.headers.get("origin")!=ADMIN_ORIGIN:
        raise HTTPException(403,"Invalid origin")
    with db() as conn:
        row=conn.execute("UPDATE kiosk_credentials SET paired=true WHERE token_hash=%s AND enabled AND NOT paired RETURNING showroom",(token_digest(value.token),)).fetchone()
    if not row:
        raise HTTPException(403,"Invalid or used pairing token")
    response=JSONResponse({"showroom":row[0]})
    response.set_cookie("dining_kiosk",value.token,secure=True,httponly=True,samesite="strict",path="/",max_age=31536000)
    return response

def verified_showroom(conn,request):
    if getattr(request.state,"submission_portal",None)!="kiosk":
        return None
    token=request.cookies.get("dining_kiosk","")
    if not token or len(token)>128:
        return None
    row=conn.execute("SELECT showroom FROM kiosk_credentials WHERE token_hash=%s AND enabled AND paired FOR SHARE",(token_digest(token),)).fetchone()
    return row[0] if row else None


class Reconciliation(BaseModel):
    device_id: UUID
    start_day: Date
    end_day: Date
    expected_requests: int = Field(ge=0,strict=True)
    expected_consumption: int = Field(ge=0,strict=True)
    confirm: Literal["CONFIRM PVM ORIGIN"]

@app.get("/api/admin/reconciliation")
def reconciliation_candidates():
    with db() as conn:
        rows=conn.execute("""SELECT device_id,min(day),max(day),sum(requests),sum(consumption) FROM (
          SELECT device_id,meal_date AS day,count(*) AS requests,0 AS consumption FROM submissions WHERE showroom IS NULL GROUP BY device_id,meal_date
          UNION ALL SELECT device_id,service_date,0,count(*) FROM meal_consumption WHERE showroom IS NULL GROUP BY device_id,service_date
        ) x GROUP BY device_id ORDER BY max(day) DESC""").fetchall()
    return {"devices":[{"device_id":str(r[0]),"start_day":str(r[1]),"end_day":str(r[2]),"requests":int(r[3]),"consumption":int(r[4])} for r in rows]}

@app.post("/api/admin/reconciliation")
def reconcile_pvm(value: Reconciliation):
    if value.start_day>value.end_day or value.end_day>today()+timedelta(days=1):
        raise HTTPException(422,"Invalid date range")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        args=(value.device_id,value.start_day,value.end_day)
        req=conn.execute("SELECT id FROM submissions WHERE showroom IS NULL AND device_id=%s AND meal_date BETWEEN %s AND %s",args).fetchall()
        con=conn.execute("SELECT id FROM meal_consumption WHERE showroom IS NULL AND device_id=%s AND service_date BETWEEN %s AND %s",args).fetchall()
        if (len(req),len(con))!=(value.expected_requests,value.expected_consumption):
            raise HTTPException(409,"Candidate counts changed; refresh and review")
        if not req and not con:
            return {"requests":0,"consumption":0}
        audit=conn.execute("INSERT INTO showroom_reconciliation(device_id,showroom,start_day,end_day,requests,consumption) VALUES (%s,'PVM',%s,%s,%s,%s) RETURNING id",(*args,len(req),len(con))).fetchone()[0]
        for kind,table,rows in (("request","submissions",req),("consumption","meal_consumption",con)):
            ids=[r[0] for r in rows]
            if ids:
                conn.execute("INSERT INTO showroom_reconciliation_rows(audit_id,kind,event_id) SELECT %s,%s,unnest(%s::uuid[])",(audit,kind,ids))
                conn.execute("UPDATE "+table+" SET showroom='PVM' WHERE showroom IS NULL AND id=ANY(%s)",(ids,))
    return {"requests":len(req),"consumption":len(con),"audit_id":audit}

@app.get("/api/admin/reconciliation/audit")
def reconciliation_audit():
    with db() as conn:
        rows=conn.execute("SELECT id,device_id,showroom,start_day,end_day,requests,consumption,changed_at,actor FROM showroom_reconciliation ORDER BY id DESC LIMIT 100").fetchall()
    return {"events":[dict(zip(("id","device_id","showroom","start_day","end_day","requests","consumption","changed_at","actor"),r)) for r in rows]}

@app.get("/api/hr/meals")
def hr_meals(request: Request,day: Date,showroom: str="*"):
    allowed=request.state.hr[1]
    if showroom!="*" and showroom not in allowed:
        raise HTTPException(403,"Showroom not assigned")
    scope=allowed if showroom=="*" else [showroom]
    with db() as conn:
        row=conn.execute("SELECT count(*) FILTER (WHERE breakfast),count(*) FILTER (WHERE lunch),count(*) FILTER (WHERE evening_snacks),count(*) FILTER (WHERE dinner) FROM submissions WHERE meal_date=%s AND showroom=ANY(%s) AND created_at>COALESCE((SELECT reset_at FROM counter_resets WHERE meal_date=%s),'-infinity'::timestamptz)",(day,scope,day)).fetchone()
        consumed=dict(conn.execute("SELECT meal,count(*) FROM meal_consumption WHERE service_date=%s AND showroom=ANY(%s) GROUP BY meal",(day,scope)).fetchall())
        events=conn.execute("SELECT created_at,showroom,breakfast,lunch,evening_snacks,dinner FROM submissions WHERE meal_date=%s AND showroom=ANY(%s) ORDER BY created_at DESC LIMIT 100",(day,scope)).fetchall()
        coverage=conn.execute("SELECT EXISTS(SELECT 1 FROM submissions WHERE meal_date=%s AND showroom=ANY(%s)), EXISTS(SELECT 1 FROM meal_consumption WHERE service_date=%s AND showroom=ANY(%s))",(day,scope,day,scope)).fetchone()
    return {"date":str(day),"showroom":showroom,"requested":dict(zip(MENU_FIELDS,row)) if coverage[0] else None,"consumed":{k:consumed.get(k,0) for k in MENU_FIELDS} if coverage[1] else None,"events":[{"time":e[0].isoformat(),"showroom":e[1],"meals":[k for k,v in zip(MENU_FIELDS,e[2:]) if v]} for e in events],"partial":True}

@app.on_event('startup')
def migrate_reset():
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS hr_accounts (username text PRIMARY KEY,password_hash text NOT NULL,showrooms text[] NOT NULL,enabled boolean NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS hr_sessions (token_hash text PRIMARY KEY,username text NOT NULL REFERENCES hr_accounts(username),expires_at timestamptz NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS hr_attempts (attempted_at timestamptz NOT NULL DEFAULT now())")
        conn.execute("CREATE TABLE IF NOT EXISTS hr_audit (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,username text NOT NULL,action text NOT NULL,changed_at timestamptz NOT NULL DEFAULT now())")
        conn.execute("CREATE TABLE IF NOT EXISTS portal_settings (portal text PRIMARY KEY, enabled boolean NOT NULL DEFAULT true)")
        conn.execute("CREATE TABLE IF NOT EXISTS portal_audit (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, portal text NOT NULL, previous_enabled boolean NOT NULL, enabled boolean NOT NULL, actor text NOT NULL, changed_at timestamptz NOT NULL DEFAULT clock_timestamp())")
        for portal in PORTALS:
            conn.execute("INSERT INTO portal_settings(portal) VALUES (%s) ON CONFLICT DO NOTHING",(portal,))
        conn.execute("CREATE TABLE IF NOT EXISTS admin_account (id integer PRIMARY KEY CHECK(id=1), password_hash text NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS vendor_menu_account (id integer PRIMARY KEY CHECK(id=1), password_hash text NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS vendor_menu_sessions (token_hash text PRIMARY KEY, expires_at timestamptz NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS vendor_menu_attempts (attempted_at timestamptz NOT NULL DEFAULT now())")
        conn.execute("CREATE TABLE IF NOT EXISTS admin_sessions (token_hash text PRIMARY KEY, expires_at timestamptz NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS admin_attempts (attempted_at timestamptz NOT NULL DEFAULT now())")
        conn.execute("SELECT pg_advisory_xact_lock(482017)")
        if not conn.execute("SELECT 1 FROM admin_account WHERE id=1").fetchone():
            initial=os.environ.get("DINING_ADMIN_HASH_B64","")
            if not initial:
                raise RuntimeError("Admin bootstrap password required")
            conn.execute("INSERT INTO admin_account VALUES (1,%s)",(base64.b64decode(initial,validate=True).decode(),))
        conn.execute("CREATE TABLE IF NOT EXISTS collection_settings (id integer PRIMARY KEY CHECK(id=1), cutoff text NOT NULL)")
        conn.execute("INSERT INTO collection_settings VALUES (1,'16:30') ON CONFLICT DO NOTHING")
        conn.execute("ALTER TABLE collection_settings ADD COLUMN IF NOT EXISTS confirmation_sound boolean NOT NULL DEFAULT false")
        conn.execute("CREATE TABLE IF NOT EXISTS meal_cutoffs (meal text PRIMARY KEY, cutoff text NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS meal_consumption_cutoffs (meal text PRIMARY KEY, cutoff text NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS showroom_meal_windows (showroom text NOT NULL, meal text NOT NULL, requirement_cutoff text NOT NULL, consumption_cutoff text NOT NULL, PRIMARY KEY(showroom,meal), CHECK(requirement_cutoff<consumption_cutoff))")
        conn.execute('CREATE TABLE IF NOT EXISTS counter_resets (meal_date date PRIMARY KEY, reset_at timestamptz NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS reset_events (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, meal_date date NOT NULL, created_at timestamptz NOT NULL)')
        conn.execute('CREATE INDEX IF NOT EXISTS reset_events_date_time ON reset_events(meal_date,created_at DESC)')
        conn.execute('CREATE INDEX IF NOT EXISTS submissions_date_time ON submissions(meal_date,created_at DESC)')
        conn.execute("CREATE TABLE IF NOT EXISTS daily_menus (meal_date date PRIMARY KEY, breakfast text NOT NULL, lunch text NOT NULL, evening_snacks text NOT NULL, dinner text NOT NULL, updated_at timestamptz NOT NULL DEFAULT clock_timestamp())")
        conn.execute("CREATE TABLE IF NOT EXISTS dining_announcements (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, message text NOT NULL, showroom text NOT NULL, starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL, revoked boolean NOT NULL DEFAULT false, CHECK(ends_at>starts_at))")
        conn.execute("ALTER TABLE daily_menus ADD COLUMN IF NOT EXISTS classifications jsonb NOT NULL DEFAULT '{}'::jsonb")
        conn.execute("ALTER TABLE daily_menus ADD COLUMN IF NOT EXISTS allergens jsonb NOT NULL DEFAULT '{}'::jsonb")
        conn.execute("ALTER TABLE daily_menus ADD COLUMN IF NOT EXISTS items jsonb")
        conn.execute("CREATE TABLE IF NOT EXISTS forecast_events (event_date date PRIMARY KEY, name text NOT NULL, adjustment_percent integer NOT NULL CHECK(adjustment_percent BETWEEN -100 AND 300))")
        conn.execute("CREATE TABLE IF NOT EXISTS meal_consumption (id uuid PRIMARY KEY, device_id uuid NOT NULL, service_date date NOT NULL, meal text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp())")
        conn.execute("CREATE INDEX IF NOT EXISTS meal_consumption_date ON meal_consumption(service_date,meal)")
        conn.execute("CREATE TABLE IF NOT EXISTS consumption_corrections (id uuid PRIMARY KEY REFERENCES meal_consumption(id), reason text NOT NULL, actor text NOT NULL DEFAULT 'admin', changed_at timestamptz NOT NULL DEFAULT clock_timestamp())")
        conn.execute("CREATE TABLE IF NOT EXISTS kiosk_credentials (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,token_hash text UNIQUE NOT NULL,showroom text NOT NULL,enabled boolean NOT NULL DEFAULT true,paired boolean NOT NULL DEFAULT false)")
        conn.execute("ALTER TABLE submissions ADD COLUMN IF NOT EXISTS showroom text")
        conn.execute("ALTER TABLE meal_consumption ADD COLUMN IF NOT EXISTS showroom text")
        conn.execute("CREATE INDEX IF NOT EXISTS submissions_showroom_date ON submissions(showroom,meal_date)")
        conn.execute("CREATE INDEX IF NOT EXISTS consumption_showroom_date ON meal_consumption(showroom,service_date)")
        conn.execute("CREATE TABLE IF NOT EXISTS showroom_reconciliation (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,device_id uuid NOT NULL,showroom text NOT NULL,start_day date NOT NULL,end_day date NOT NULL,requests bigint NOT NULL,consumption bigint NOT NULL,changed_at timestamptz NOT NULL DEFAULT now(),actor text NOT NULL DEFAULT 'admin')")
        conn.execute("CREATE TABLE IF NOT EXISTS showroom_reconciliation_rows (audit_id bigint REFERENCES showroom_reconciliation(id),kind text NOT NULL,event_id uuid NOT NULL,PRIMARY KEY(kind,event_id))")
        conn.execute("CREATE TABLE IF NOT EXISTS dining_showrooms (code text PRIMARY KEY,name text NOT NULL,active boolean NOT NULL DEFAULT true,kind text NOT NULL DEFAULT 'showroom',updated_at timestamptz NOT NULL DEFAULT now())")
        conn.execute("INSERT INTO dining_showrooms(code,name) SELECT code,code FROM (SELECT unnest(showrooms) AS code FROM hr_accounts UNION SELECT showroom FROM kiosk_credentials UNION SELECT showroom FROM submissions WHERE showroom IS NOT NULL UNION SELECT showroom FROM meal_consumption WHERE showroom IS NOT NULL) x WHERE code IS NOT NULL ON CONFLICT DO NOTHING")
def db():
    return psycopg.connect(os.environ["DATABASE_URL"])
def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()
class Announcement(BaseModel):
    message: str = Field(min_length=1,max_length=500)
    showroom: str = Field(pattern=r"^(ALL|[A-Z][A-Z0-9]{1,11})$")
    starts_at: datetime
    ends_at: datetime

@app.get("/api/announcements")
def active_announcements(showroom: str = Query(pattern=r"^[A-Z][A-Z0-9]{1,11}$")):
    with db() as conn:
        rows=conn.execute("SELECT id,message,showroom,starts_at,ends_at FROM dining_announcements WHERE NOT revoked AND showroom IN ('ALL',%s) AND starts_at<=now() AND ends_at>now() ORDER BY starts_at DESC,id DESC LIMIT 20",(showroom,)).fetchall()
    return {"announcements":[dict(zip(("id","message","showroom","starts_at","ends_at"),row)) for row in rows]}

@app.get("/api/admin/announcements")
def list_announcements():
    with db() as conn:
        rows=conn.execute("SELECT id,message,showroom,starts_at,ends_at,revoked FROM dining_announcements ORDER BY id DESC LIMIT 100").fetchall()
    return {"announcements":[dict(zip(("id","message","showroom","starts_at","ends_at","revoked"),row)) for row in rows]}

@app.post("/api/admin/announcements")
def create_announcement(value: Announcement, request: Request):
    if request.headers.get("x-dining-confirm")!="save-announcement":
        raise HTTPException(400,"Confirmation required")
    if not value.message.strip() or value.starts_at.utcoffset() is None or value.ends_at.utcoffset() is None or value.ends_at<=value.starts_at:
        raise HTTPException(422,"Invalid message or publication window")
    with db() as conn:
        row=conn.execute("INSERT INTO dining_announcements(message,showroom,starts_at,ends_at) VALUES (%s,%s,%s,%s) RETURNING id",(value.message.strip(),value.showroom,value.starts_at,value.ends_at)).fetchone()
    return {"id":row[0]}

@app.delete("/api/admin/announcements/{announcement_id}")
def revoke_announcement(announcement_id: int, request: Request):
    if request.headers.get("x-dining-confirm")!="revoke-announcement":
        raise HTTPException(400,"Confirmation required")
    with db() as conn:
        row=conn.execute("UPDATE dining_announcements SET revoked=true WHERE id=%s RETURNING id",(announcement_id,)).fetchone()
        if not row: raise HTTPException(404,"Announcement not found")
    return {"revoked":True}

class Consumption(BaseModel):
    id: UUID
    device_id: UUID
    service_date: Date
    meal: Literal["breakfast","lunch","evening_snacks","dinner"]

@app.post("/api/consumption")
def record_consumption(s: Consumption,request: Request):
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        existing=conn.execute("SELECT device_id,service_date,meal FROM meal_consumption WHERE id=%s",(s.id,)).fetchone()
        if existing:
            if existing!=(s.device_id,s.service_date,s.meal):
                raise HTTPException(409,"Consumption ID conflict")
        else:
            showroom=verified_showroom(conn,request)
            windows=effective_meal_windows(conn,showroom)
            now=datetime.now(ZoneInfo("Asia/Kolkata"))
            if s.service_date!=now.date() or meal_state(s.service_date,now,windows[s.meal])!="consumption":
                raise HTTPException(409,{"code":"consumption_window_closed","meal":s.meal})
            conn.execute("INSERT INTO meal_consumption(id,device_id,service_date,meal,showroom) VALUES (%s,%s,%s,%s,%s)",(s.id,s.device_id,s.service_date,s.meal,showroom))
    return {"recorded":True,"date":str(s.service_date)}

@app.get("/api/consumption/counts")
def consumption_counts(day: Date | None = None):
    target=day or today()
    with db() as conn:
        rows=conn.execute("SELECT meal,count(*) FROM meal_consumption WHERE service_date=%s GROUP BY meal",(target,)).fetchall()
    counts=dict(rows)
    return {"date":str(target),"counts":{k:counts.get(k,0) for k in MENU_FIELDS}}

class Submission(BaseModel):
    id: UUID
    device_id: UUID
    meal_date: Date | None = None
    collection_token: str | None = None
    breakfast: StrictBool
    lunch: StrictBool
    evening_snacks: StrictBool
    dinner: StrictBool

@app.get("/health")
def health():
    with db() as conn:
        conn.execute("SELECT 1")
    return {"status":"ok"}

@app.post("/api/submissions")
def submit(s: Submission,request: Request):
    values = (s.device_id,s.breakfast,s.lunch,s.evening_snacks,s.dinner)
    if not any(values[1:]):
        raise HTTPException(422,"Select at least one meal")
    with db() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(482016)')
        existing=conn.execute("SELECT meal_date FROM submissions WHERE id=%s",(s.id,)).fetchone()
        target=existing[0] if existing else today()
        if s.meal_date is not None:
            if not s.collection_token or not hmac.compare_digest(s.collection_token, collection_token(s.meal_date)):
                raise HTTPException(422,"Invalid collection date token")
            if existing and existing[0]!=s.meal_date:
                raise HTTPException(409,"Submission date conflict")
            if not existing and not today()-timedelta(days=1)<=s.meal_date<=today()+timedelta(days=1):
                raise HTTPException(422,"Collection date expired")
            target=s.meal_date
        showroom=verified_showroom(conn,request)
        if not existing:
            windows=effective_meal_windows(conn,showroom)
            now=datetime.now(ZoneInfo("Asia/Kolkata"))
            kiosk=getattr(request.state,"submission_portal",None)=="kiosk"
            cutoff=conn.execute("SELECT cutoff FROM collection_settings WHERE id=1").fetchone()[0] if kiosk else None
            today_closed=kiosk and target==now.date() and now.strftime("%H:%M")>=advance_cutoff(cutoff)
            rejected=[k for k in MENU_FIELDS if getattr(s,k) and
                      (today_closed or meal_state(target,now,windows[k])!="requirement")]
            if rejected:
                raise HTTPException(409,{"code":"meal_cutoff_passed","meals":rejected})
        conn.execute("INSERT INTO submissions(id,meal_date,device_id,breakfast,lunch,evening_snacks,dinner,created_at,showroom) VALUES (%s,%s,%s,%s,%s,%s,%s,clock_timestamp(),%s) ON CONFLICT(id) DO NOTHING",(s.id,target,*values,showroom))
        row=conn.execute("SELECT device_id,breakfast,lunch,evening_snacks,dinner FROM submissions WHERE id=%s",(s.id,)).fetchone()
        if row != values:
            raise HTTPException(409,"Submission ID conflict")
    return {"recorded":True,"date":str(target)}

@app.get("/api/counts")
def counts(day: Date | None = None):
    date=day or today()
    if date>today()+timedelta(days=1):
        raise HTTPException(422,'Future dates are not available')
    with db() as conn:
        row=conn.execute("SELECT count(*) FILTER (WHERE breakfast),count(*) FILTER (WHERE lunch),count(*) FILTER (WHERE evening_snacks),count(*) FILTER (WHERE dinner),count(*) FROM submissions WHERE meal_date=%s AND created_at > COALESCE((SELECT reset_at FROM counter_resets WHERE meal_date=%s), '-infinity'::timestamptz)",(date,date)).fetchone()
    return dict(zip(("breakfast","lunch","evening_snacks","dinner","submissions"),row)) | {"date":str(date)}

@app.get("/",response_class=HTMLResponse)
def index():
    return HTMLResponse(Path("/app/website/index.html").read_text(), headers={"Cache-Control":"no-store"})

@app.get("/admin/manage", response_class=HTMLResponse)
def management():
    return HTMLResponse(Path("/app/website/management.html").read_text(), headers={"Cache-Control":"no-store"})


@app.get("/assets/dashboard.css")
def dashboard_css():
    from fastapi.responses import FileResponse
    return FileResponse("/app/website/dashboard.css", media_type="text/css")


@app.get("/assets/dashboard.js")
def dashboard_js():
    from fastapi.responses import FileResponse
    return FileResponse("/app/website/dashboard.js", media_type="application/javascript")


def dashboard_snapshot(day, showroom, days):
    from backend.dashboard import read_snapshot
    if day < Date(2000,1,1) or day > today()+timedelta(days=1):
        raise HTTPException(422,"Reporting date out of range")
    registry=showroom_registry()
    if showroom!="*" and showroom not in [r["code"] for r in registry]:
        raise HTTPException(404,"Unknown showroom")
    attendance=attendance_all(str(day))
    with db() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return read_snapshot(conn,registry,day,showroom,days,attendance)


@app.get("/api/admin/dashboard")
def dashboard(day: Date, showroom: str="*", days: int=Query(7,ge=1,le=30)):
    return dashboard_snapshot(day,showroom,days)


@app.get("/api/admin/dashboard.xlsx")
def dashboard_xlsx(day: Date, showroom: str="*", days: int=Query(7,ge=1,le=30)):
    from backend.dashboard import workbook
    from fastapi.responses import Response
    snapshot=dashboard_snapshot(day,showroom,days)
    import re
    scope="all" if showroom=="*" else re.sub(r"[^A-Za-z0-9_-]","_",showroom)[:30]
    return Response(workbook(snapshot),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":f'attachment; filename="dining-{day}-{scope}.xlsx"' })


@app.get("/kiosk", response_class=HTMLResponse)
def kiosk():
    return HTMLResponse(Path("/app/website/kiosk.html").read_text(), headers={"Cache-Control":"no-store"})

@app.get("/employee", response_class=HTMLResponse)
def employee():
    return HTMLResponse(Path("/app/website/employee.html").read_text(), headers={"Cache-Control":"no-store"})

@app.post("/api/counts/reset")
def reset_counts(request: Request):
    if request.headers.get("x-dining-confirm") != "reset-today":
        raise HTTPException(400, "Explicit reset confirmation required")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        conn.execute("INSERT INTO counter_resets(meal_date,reset_at) VALUES (%s,clock_timestamp()) ON CONFLICT(meal_date) DO UPDATE SET reset_at=EXCLUDED.reset_at",(today(),))
        conn.execute("INSERT INTO reset_events(meal_date,created_at) SELECT meal_date,reset_at FROM counter_resets WHERE meal_date=%s",(today(),))
    return {"reset":True}

@app.get("/api/timeline")
def timeline(limit: int = Query(20, ge=1, le=200), day: Date | None = None):
    date=day or today()
    if date>today()+timedelta(days=1):
        raise HTTPException(422,'Future dates are not available')
    with db() as conn:
        rows=conn.execute("""
            SELECT event_id,kind,created_at,breakfast,lunch,evening_snacks,dinner
            FROM (
                SELECT 'meal:' || id::text AS event_id,'meal' AS kind,created_at,breakfast,lunch,evening_snacks,dinner
                FROM submissions WHERE meal_date=%s
                UNION ALL
                SELECT 'reset:' || id::text,'reset',created_at,false,false,false,false
                FROM reset_events WHERE meal_date=%s
                UNION ALL
                SELECT 'reset:legacy','reset',reset_at,false,false,false,false
                FROM counter_resets c WHERE meal_date=%s AND NOT EXISTS
                    (SELECT 1 FROM reset_events e WHERE e.meal_date=c.meal_date AND e.created_at=c.reset_at)
            ) events ORDER BY created_at DESC,event_id DESC LIMIT %s
        """,(date,date,date,limit+1)).fetchall()
    return {"date":str(date),"has_more":len(rows)>limit,"events":[
        {"id":r[0],"kind":r[1],"time":r[2].astimezone(ZoneInfo("Asia/Kolkata")).isoformat(),
         "meals":[name for name,selected in zip(("Breakfast","Lunch","Evening Snacks","Dinner"),r[3:]) if selected]}
        for r in rows[:limit]]}


@app.get("/vendor", response_class=HTMLResponse)
def vendor():
    return HTMLResponse(Path("/app/website/vendor.html").read_text(), headers={"Cache-Control":"no-store"})

MENU_FIELDS=("breakfast","lunch","evening_snacks","dinner")
def forecast_meals(rows):
    result={}
    for i,key in enumerate(MENU_FIELDS):
        values=[int(row[i+1]) for row in rows]
        n=len(values)
        result[key]={"estimate":(2*sum(values)+n)//(2*n) if n>=3 else None,
                     "average":round(sum(values)/n,2) if n else None,
                     "minimum":min(values) if n else None,"maximum":max(values) if n else None}
    return result

def forecast_sample(rows, current):
    target=current+timedelta(days=1)
    matching=[row for row in rows if row[0].weekday()==target.weekday()]
    if len(matching)>=3:
        return matching, "same_weekday_mean_56", current-timedelta(days=56)
    return [row for row in rows if row[0]>=current-timedelta(days=14)], "observed_day_mean_14", current-timedelta(days=14)

class ForecastEvent(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    adjustment_percent: int = Field(ge=-100,le=300,strict=True)

@app.put("/api/admin/forecast-event")
def save_forecast_event(day: Date, value: ForecastEvent, request: Request):
    if request.headers.get("x-dining-confirm")!="save-forecast-event":
        raise HTTPException(400,"Confirmation required")
    if not value.name.strip():
        raise HTTPException(422,"Event name required")
    with db() as conn:
        conn.execute("INSERT INTO forecast_events(event_date,name,adjustment_percent) VALUES (%s,%s,%s) ON CONFLICT(event_date) DO UPDATE SET name=EXCLUDED.name,adjustment_percent=EXCLUDED.adjustment_percent",(day,value.name.strip(),value.adjustment_percent))
    return {"saved":True}

@app.get("/api/admin/forecast-event")
def get_forecast_event(day: Date):
    with db() as conn:
        row=conn.execute("SELECT name,adjustment_percent FROM forecast_events WHERE event_date=%s",(day,)).fetchone()
    return {"event":dict(zip(("name","adjustment_percent"),row)) if row else None}

@app.delete("/api/admin/forecast-event")
def delete_forecast_event(day: Date, request: Request):
    if request.headers.get("x-dining-confirm")!="delete-forecast-event":
        raise HTTPException(400,"Confirmation required")
    with db() as conn:
        conn.execute("DELETE FROM forecast_events WHERE event_date=%s",(day,))
    return {"deleted":True}

@app.get("/api/forecast")
def demand_forecast():
    current=today()
    start=current-timedelta(days=56)
    with db() as conn:
        rows=conn.execute("""SELECT s.meal_date,
            count(*) FILTER (WHERE s.breakfast),count(*) FILTER (WHERE s.lunch),
            count(*) FILTER (WHERE s.evening_snacks),count(*) FILTER (WHERE s.dinner)
            FROM submissions s LEFT JOIN counter_resets r ON r.meal_date=s.meal_date
            WHERE s.meal_date >= %s AND s.meal_date < %s
            AND r.meal_date IS NULL
            GROUP BY s.meal_date ORDER BY s.meal_date""",(start,current)).fetchall()
        event=conn.execute("SELECT name,adjustment_percent FROM forecast_events WHERE event_date=%s",(current+timedelta(days=1),)).fetchone()
    rows,method,start=forecast_sample(rows,current)
    meals=forecast_meals(rows)
    for meal in meals.values():
        base=meal["estimate"]
        meal["adjusted_estimate"]=(base*(100+(event[1] if event else 0))+50)//100 if base is not None else None
    return {"target_date":str(current+timedelta(days=1)),"window_start":str(start),
            "window_end":str(current-timedelta(days=1)),"sample_days":len(rows),
            "observed_dates":[str(row[0]) for row in rows],"minimum_sample_days":3,
            "scope":"all_recorded_requests","method":method,"meals":meals,"event":dict(zip(("name","adjustment_percent"),event)) if event else None}

class MenuClassification(BaseModel):
    breakfast: Literal["unclassified","vegetarian","non_vegetarian","mixed"] = "unclassified"
    lunch: Literal["unclassified","vegetarian","non_vegetarian","mixed"] = "unclassified"
    evening_snacks: Literal["unclassified","vegetarian","non_vegetarian","mixed"] = "unclassified"
    dinner: Literal["unclassified","vegetarian","non_vegetarian","mixed"] = "unclassified"

class MenuAllergens(BaseModel):
    breakfast: str = Field(default="",max_length=500)
    lunch: str = Field(default="",max_length=500)
    evening_snacks: str = Field(default="",max_length=500)
    dinner: str = Field(default="",max_length=500)

class FoodItem(BaseModel):
    name: str = Field(min_length=1,max_length=500)
    nonveg: StrictBool | None = False
    special: StrictBool = False
    allergen: str = Field(default="",max_length=500)

class MenuItems(BaseModel):
    breakfast: list[FoodItem] = Field(max_length=30)
    lunch: list[FoodItem] = Field(max_length=30)
    evening_snacks: list[FoodItem] = Field(max_length=30)
    dinner: list[FoodItem] = Field(max_length=30)

class DailyMenu(BaseModel):
    items: MenuItems | None = None
    allergens: MenuAllergens | None = None
    classifications: MenuClassification | None = None
    breakfast: str = Field(default="",max_length=500)
    lunch: str = Field(default="",max_length=500)
    evening_snacks: str = Field(default="",max_length=500)
    dinner: str = Field(default="",max_length=500)

def legacy_items(values,classes,allergens):
    return {k:[{"name":v,"nonveg":{"vegetarian":False,"non_vegetarian":True}.get(classes.get(k)),"allergen":allergens.get(k,""),"special":False}] if v else [] for k,v in zip(MENU_FIELDS,values)}

@app.get("/api/menu")
def get_menu(day: Date | None = None):
    date=day or today()
    with db() as conn:
        row=conn.execute("SELECT breakfast,lunch,evening_snacks,dinner,classifications,allergens,items FROM daily_menus WHERE meal_date=%s",(date,)).fetchone()
    values=row[:4] if row else ("","","","")
    classes=MenuClassification(**(row[4] if row else {})).model_dump()
    allergens=MenuAllergens(**(row[5] if row else {})).model_dump()
    return {"date":str(date),"menu":dict(zip(MENU_FIELDS,values)),"classifications":classes,"allergens":allergens,"items":row[6] if row and row[6] is not None else legacy_items(values,classes,allergens)}

@app.put("/api/menu")
def save_menu(menu: DailyMenu, request: Request, day: Date | None = None):
    if request.headers.get("x-dining-confirm") != "save-menu":
        raise HTTPException(400,"Explicit menu save required")
    date=day or today()
    values=tuple(getattr(menu,key).strip() for key in MENU_FIELDS)
    classes=menu.classifications.model_dump() if menu.classifications else MenuClassification().model_dump()
    allergens=menu.allergens.model_dump() if menu.allergens else MenuAllergens().model_dump()
    items=menu.items.model_dump() if menu.items else legacy_items(values,classes,allergens)
    if menu.items is not None:
        for entries in items.values():
            for item in entries:
                item["name"]=item["name"].strip()
                item["allergen"]=item["allergen"].strip()
                if not item["name"]:
                    raise HTTPException(422,"Food item name required")
        values=tuple(", ".join(i["name"] for i in items[k])[:500] for k in MENU_FIELDS)
        classes={}
        allergens={}
        for k in MENU_FIELDS:
            kinds={i["nonveg"] for i in items[k]}
            classes[k]="unclassified" if not kinds or None in kinds else "mixed" if len(kinds)>1 else "non_vegetarian" if True in kinds else "vegetarian"
            allergens[k]="; ".join(i["name"]+": "+i["allergen"] for i in items[k] if i["allergen"])[:500]
    with db() as conn:
        from psycopg.types.json import Jsonb
        conn.execute("""INSERT INTO daily_menus(meal_date,breakfast,lunch,evening_snacks,dinner,classifications,allergens,items)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(meal_date) DO UPDATE SET
            breakfast=EXCLUDED.breakfast,lunch=EXCLUDED.lunch,evening_snacks=EXCLUDED.evening_snacks,
            dinner=EXCLUDED.dinner,classifications=EXCLUDED.classifications,allergens=EXCLUDED.allergens,items=EXCLUDED.items,updated_at=clock_timestamp()""",(date,*values,Jsonb(classes),Jsonb(allergens),Jsonb(items)))
    return {"date":str(date),"menu":dict(zip(MENU_FIELDS,values)),"classifications":classes,"allergens":allergens,"items":items}

@app.get("/assets/design-system.css")
def design_system():
    from fastapi.responses import FileResponse
    return FileResponse("/app/website/design-system.css", media_type="text/css", headers={"Cache-Control":"no-cache"})


@app.get("/hr", response_class=HTMLResponse)
def hr():
    return HTMLResponse(Path("/app/website/hr.html").read_text(), headers={"Cache-Control":"no-store"})


def closed_meals(day, now, cutoffs):
    return [k for k in MENU_FIELDS if cutoffs.get(k) and
            now >= datetime.fromisoformat(str(day)+"T"+cutoffs[k]+":00+05:30")]

def collection_token(day):
    return hmac.new(os.environ["DATABASE_URL"].encode(), ("dining-collection:"+str(day)).encode(), hashlib.sha256).hexdigest()

def effective_meal_windows(conn,showroom=None):
    # One statement gives a consistent snapshot across global and showroom settings.
    rows=conn.execute("""SELECT 'requirement',meal,cutoff,NULL::text FROM meal_cutoffs
        UNION ALL SELECT 'expiry',meal,cutoff,NULL::text FROM meal_consumption_cutoffs
        UNION ALL SELECT 'override',meal,requirement_cutoff,consumption_cutoff FROM showroom_meal_windows WHERE showroom=%s""",(showroom,)).fetchall()
    requirements={meal:start for kind,meal,start,end in rows if kind=="requirement"}
    expiries={meal:start for kind,meal,start,end in rows if kind=="expiry"}
    overrides={meal:(start,end) for kind,meal,start,end in rows if kind=="override"}
    return resolve_windows(requirements,expiries,overrides)


def window_payload(windows):
    return {"meal_cutoffs":{k:v[0] for k,v in windows.items()},
            "consumption_cutoffs":{k:v[1] for k,v in windows.items()}}


@app.get("/api/collection")
def collection(request: Request):
    with db() as conn:
        configured,confirmation_sound=conn.execute("SELECT cutoff,confirmation_sound FROM collection_settings WHERE id=1").fetchone()
        showroom=verified_showroom(conn,request)
        windows=effective_meal_windows(conn,showroom)
        now=datetime.now(ZoneInfo("Asia/Kolkata"))
    cutoff=advance_cutoff(configured)
    advance=now.strftime("%H:%M")>=cutoff
    day=now.date()+timedelta(days=int(advance))
    return {"date":str(day),"today":str(now.date()),"tomorrow":str(now.date()+timedelta(days=1)),"advance":advance,"server_time":now.isoformat(),"confirmation_sound":confirmation_sound,"cutoff":cutoff,"configured_cutoff":configured,"showroom":showroom,**window_payload(windows),"token":collection_token(day)}

class Cutoff(BaseModel):
    cutoff: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")

@app.get("/admin")
def admin():
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/", status_code=307, headers={"Cache-Control":"no-store"})

@app.put("/api/admin/cutoff")
def update_cutoff(value: Cutoff, request: Request):
    if request.headers.get("x-dining-confirm")!="save-cutoff":
        raise HTTPException(400,"Confirmation required")
    if value.cutoff>advance_cutoff(value.cutoff):
        raise HTTPException(422,"Advance collection must start by 16:30 IST")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        conn.execute("UPDATE collection_settings SET cutoff=%s WHERE id=1",(value.cutoff,))
    return {"cutoff":value.cutoff}

class ConfirmationSound(BaseModel):
    enabled: StrictBool

@app.put("/api/admin/confirmation-sound")
def update_confirmation_sound(value: ConfirmationSound, request: Request):
    if request.headers.get("x-dining-confirm")!="save-confirmation-sound":
        raise HTTPException(400,"Confirmation required")
    with db() as conn:
        conn.execute("UPDATE collection_settings SET confirmation_sound=%s WHERE id=1",(value.enabled,))
    return {"enabled":value.enabled}

class MealCutoffs(BaseModel):
    breakfast: str | None = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    lunch: str | None = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    evening_snacks: str | None = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    dinner: str | None = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")

@app.put("/api/admin/meal-cutoffs")
def update_meal_cutoffs(value: MealCutoffs, request: Request):
    if request.headers.get("x-dining-confirm")!="save-meal-cutoffs":
        raise HTTPException(400,"Confirmation required")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        windows=effective_meal_windows(conn)
        for key in MENU_FIELDS:
            proposed=getattr(value,key) or DEFAULT_WINDOWS[key][0]
            if proposed>=windows[key][1]:
                raise HTTPException(422,f"{key}: requirement cutoff must precede consumption cutoff")
        for key in MENU_FIELDS:
            cutoff=getattr(value,key)
            if cutoff is None:
                conn.execute("DELETE FROM meal_cutoffs WHERE meal=%s",(key,))
            else:
                conn.execute("INSERT INTO meal_cutoffs(meal,cutoff) VALUES (%s,%s) ON CONFLICT(meal) DO UPDATE SET cutoff=EXCLUDED.cutoff",(key,cutoff))
    return {"meal_cutoffs":{k:getattr(value,k) or DEFAULT_WINDOWS[k][0] for k in MENU_FIELDS}}


class MealWindow(BaseModel):
    requirement: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    consumption: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")


class MealWindows(BaseModel):
    breakfast: MealWindow
    lunch: MealWindow
    evening_snacks: MealWindow
    dinner: MealWindow


def validate_window_scope(conn,scope):
    if scope!="global" and not conn.execute("SELECT 1 FROM dining_showrooms WHERE code=%s",(scope,)).fetchone():
        raise HTTPException(404,"Unknown showroom")


@app.get("/api/admin/meal-windows/{scope}")
def get_meal_windows(scope: str):
    with db() as conn:
        validate_window_scope(conn,scope)
        windows=effective_meal_windows(conn,None if scope=="global" else scope)
        overridden=scope!="global" and bool(conn.execute("SELECT 1 FROM showroom_meal_windows WHERE showroom=%s LIMIT 1",(scope,)).fetchone())
    return {"scope":scope,"overridden":overridden,**window_payload(windows)}


@app.put("/api/admin/meal-windows/{scope}")
def save_meal_windows(scope: str,value: MealWindows,request: Request):
    if request.headers.get("x-dining-confirm")!="save-meal-windows":
        raise HTTPException(400,"Confirmation required")
    windows={k:(getattr(value,k).requirement,getattr(value,k).consumption) for k in MENU_FIELDS}
    if any(start>=end for start,end in windows.values()):
        raise HTTPException(422,"Requirement cutoff must precede consumption cutoff")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        validate_window_scope(conn,scope)
        for k,(start,end) in windows.items():
            if scope=="global":
                conn.execute("INSERT INTO meal_cutoffs(meal,cutoff) VALUES (%s,%s) ON CONFLICT(meal) DO UPDATE SET cutoff=EXCLUDED.cutoff",(k,start))
                conn.execute("INSERT INTO meal_consumption_cutoffs(meal,cutoff) VALUES (%s,%s) ON CONFLICT(meal) DO UPDATE SET cutoff=EXCLUDED.cutoff",(k,end))
            else:
                conn.execute("INSERT INTO showroom_meal_windows(showroom,meal,requirement_cutoff,consumption_cutoff) VALUES (%s,%s,%s,%s) ON CONFLICT(showroom,meal) DO UPDATE SET requirement_cutoff=EXCLUDED.requirement_cutoff,consumption_cutoff=EXCLUDED.consumption_cutoff",(scope,k,start,end))
    return {"scope":scope,"overridden":scope!="global",**window_payload(windows)}


@app.delete("/api/admin/meal-windows/{scope}")
def reset_showroom_meal_windows(scope: str,request: Request):
    if scope=="global" or request.headers.get("x-dining-confirm")!="reset-meal-windows":
        raise HTTPException(400,"Showroom and confirmation required")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        validate_window_scope(conn,scope)
        conn.execute("DELETE FROM showroom_meal_windows WHERE showroom=%s",(scope,))
        windows=effective_meal_windows(conn)
    return {"scope":scope,"overridden":False,**window_payload(windows)}


class ConsumptionCorrection(BaseModel):
    id: UUID
    showroom: str = Field(min_length=1,max_length=12)
    service_date: Date
    meal: Literal["breakfast","lunch","evening_snacks","dinner"]
    reason: str = Field(min_length=3,max_length=500)


@app.post("/api/admin/consumption-correction")
def correct_missed_consumption(value: ConsumptionCorrection,request: Request):
    # Explicit, audited late-entry path; never changes or deletes existing records.
    if request.headers.get("x-dining-confirm")!="correct-consumption" or len(value.reason.strip())<3:
        raise HTTPException(400,"Confirmation and reason required")
    if value.service_date>today() or value.showroom=="global":
        raise HTTPException(422,"Historical service date and showroom required")
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482016)")
        validate_window_scope(conn,value.showroom)
        existing=conn.execute("SELECT c.service_date,c.meal,c.showroom,a.reason FROM meal_consumption c LEFT JOIN consumption_corrections a ON a.id=c.id WHERE c.id=%s",(value.id,)).fetchone()
        wanted=(value.service_date,value.meal,value.showroom,value.reason.strip())
        if existing:
            if existing!=wanted:
                raise HTTPException(409,"Correction ID conflict")
        else:
            now=datetime.now(ZoneInfo("Asia/Kolkata"))
            windows=effective_meal_windows(conn,value.showroom)
            if meal_state(value.service_date,now,windows[value.meal])!="expired":
                raise HTTPException(422,"Use the normal consumption window until it closes")
            conn.execute("INSERT INTO meal_consumption(id,device_id,service_date,meal,showroom) VALUES (%s,%s,%s,%s,%s)",(value.id,value.id,value.service_date,value.meal,value.showroom))
            conn.execute("INSERT INTO consumption_corrections(id,reason) VALUES (%s,%s)",(value.id,value.reason.strip()))
    return {"recorded":True,"id":str(value.id)}


@app.get("/api/admin/consumption-corrections")
def list_consumption_corrections():
    with db() as conn:
        rows=conn.execute("SELECT c.id,c.service_date,c.meal,c.showroom,a.reason,a.actor,a.changed_at FROM consumption_corrections a JOIN meal_consumption c ON c.id=a.id ORDER BY a.changed_at DESC LIMIT 100").fetchall()
    return {"events":[dict(zip(("id","service_date","meal","showroom","reason","actor","changed_at"),row)) for row in rows]}


from backend import essl
import threading
_attendance_stop=threading.Event()
_attendance_thread=None

@app.on_event("startup")
def start_attendance():
    global _attendance_thread
    _attendance_stop.clear()
    _attendance_thread=threading.Thread(target=essl.run,args=(_attendance_stop,),daemon=True)
    _attendance_thread.start()

@app.on_event("shutdown")
def stop_attendance():
    _attendance_stop.set()

@app.get("/api/attendance/pvm")
def read_attendance():
    return essl.snapshot()

@app.get("/api/attendance")
def attendance_all(day: str = ""):
    from datetime import date, datetime
    from zoneinfo import ZoneInfo
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    try:
        selected = date.fromisoformat(day) if day else today
    except ValueError:
        return {"status": "invalid", "counts": {}, "total": None}
    if selected > today or selected.year < 2000:
        return {"status": "invalid", "counts": {}, "total": None}
    if selected != today:
        essl.refresh(selected)
    return essl.snapshot(selected)


# DIN-MNU-002: independent menu-only vendor credential.
VENDOR_MENU_COOKIE="dining_vendor_menu"

def vendor_menu_authenticated(request):
    token=request.cookies.get(VENDOR_MENU_COOKIE,"")
    if not token or len(token)>128:
        return False
    with db() as conn:
        return conn.execute("SELECT 1 FROM vendor_menu_sessions WHERE token_hash=%s AND expires_at>now()",(token_digest(token),)).fetchone() is not None

class VendorMenuPassword(BaseModel):
    password: str = Field(min_length=12,max_length=256)

@app.put("/api/admin/vendor-menu-password")
def set_vendor_menu_password(value: VendorMenuPassword):
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482027)")
        conn.execute("INSERT INTO vendor_menu_account(id,password_hash) VALUES (1,%s) ON CONFLICT(id) DO UPDATE SET password_hash=excluded.password_hash",(password_hasher.hash(value.password),))
        conn.execute("DELETE FROM vendor_menu_sessions")
        conn.execute("DELETE FROM vendor_menu_attempts")
    return {"ok":True}

@app.get("/api/vendor-menu/status")
def vendor_menu_status(request: Request):
    return {"authorized":vendor_menu_authenticated(request) or authenticated(request)}

@app.post("/api/vendor-menu/login")
def vendor_menu_login(value: VendorMenuPassword):
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(482027)")
        conn.execute("DELETE FROM vendor_menu_attempts WHERE attempted_at<now()-interval '5 minutes'")
        if conn.execute("SELECT count(*) FROM vendor_menu_attempts").fetchone()[0]>=10:
            return JSONResponse({"detail":"Try again in five minutes"},status_code=429)
        row=conn.execute("SELECT password_hash FROM vendor_menu_account WHERE id=1").fetchone()
        try:
            valid=bool(row and password_hasher.verify(row[0],value.password))
        except VerificationError:
            valid=False
        if not valid:
            conn.execute("INSERT INTO vendor_menu_attempts DEFAULT VALUES")
            return JSONResponse({"detail":"Invalid vendor menu password"},status_code=401)
        token=secrets.token_urlsafe(32)
        conn.execute("DELETE FROM vendor_menu_sessions WHERE expires_at<=now()")
        conn.execute("INSERT INTO vendor_menu_sessions VALUES (%s,now()+interval '8 hours')",(token_digest(token),))
    response=JSONResponse({"ok":True})
    response.set_cookie(VENDOR_MENU_COOKIE,token,max_age=28800,secure=True,httponly=True,samesite="strict",path="/")
    return response

@app.post("/api/vendor-menu/logout")
def vendor_menu_logout(request: Request):
    with db() as conn:
        conn.execute("DELETE FROM vendor_menu_sessions WHERE token_hash=%s",(token_digest(request.cookies.get(VENDOR_MENU_COOKIE,"")),))
    response=JSONResponse({"ok":True})
    response.delete_cookie(VENDOR_MENU_COOKIE,path="/",secure=True,httponly=True,samesite="strict")
    return response

