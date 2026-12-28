import os
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo
from uuid import UUID
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StrictBool
import psycopg
from pathlib import Path

app = FastAPI()
def db():
    return psycopg.connect(os.environ["DATABASE_URL"])
def authorize(key):
    expected = os.environ["DINING_API_KEY"]
    if not expected or not secrets.compare_digest(key or "", expected):
        raise HTTPException(401)
def today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()
class Submission(BaseModel):
    id: UUID
    device_id: UUID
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
def submit(s: Submission, x_api_key: str = Header(default="")):
    authorize(x_api_key)
    values = (s.device_id,s.breakfast,s.lunch,s.evening_snacks,s.dinner)
    if not any(values[1:]):
        raise HTTPException(422,"Select at least one meal")
    with db() as conn:
        conn.execute("INSERT INTO submissions(id,meal_date,device_id,breakfast,lunch,evening_snacks,dinner) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING",(s.id,today(),*values))
        row=conn.execute("SELECT device_id,breakfast,lunch,evening_snacks,dinner FROM submissions WHERE id=%s",(s.id,)).fetchone()
        if row != values:
            raise HTTPException(409,"Submission ID conflict")
    return {"recorded":True}

@app.get("/api/counts")
def counts(x_api_key: str = Header(default="")):
    authorize(x_api_key)
    date=today()
    with db() as conn:
        row=conn.execute("SELECT count(*) FILTER (WHERE breakfast),count(*) FILTER (WHERE lunch),count(*) FILTER (WHERE evening_snacks),count(*) FILTER (WHERE dinner),count(*) FROM submissions WHERE meal_date=%s",(date,)).fetchone()
    return dict(zip(("breakfast","lunch","evening_snacks","dinner","submissions"),row)) | {"date":str(date)}

@app.get("/",response_class=HTMLResponse)
def index():
    return Path("/app/website/index.html").read_text()

@app.get("/kiosk", response_class=HTMLResponse)
def kiosk():
    return HTMLResponse(Path("/app/website/kiosk.html").read_text(), headers={"Cache-Control":"no-store"})
