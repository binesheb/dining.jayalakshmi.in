"""API-handler regression with an in-memory query double (requires backend dependencies)."""
import unittest
from datetime import datetime, date
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend import main

DAY=date(2026,12,30)


class Clock(datetime):
    current=datetime.fromisoformat("2026-12-30T07:00:00+05:30")

    @classmethod
    def now(cls,tz=None):
        return cls.current.astimezone(tz)


class Result:
    def __init__(self, rows=()):
        self.rows=list(rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class Connection:
    def __init__(self):
        self.consumption={}
        self.submissions={}
        self.settings=[]
        self.credential="PVM"

    def __enter__(self):
        return self

    def __exit__(self,*args):
        return False

    def execute(self,sql,params=()):
        if "pg_advisory_xact_lock" in sql:
            return Result()
        if sql.startswith("SELECT showroom FROM kiosk_credentials"):
            return Result([(self.credential,)] if self.credential else [])
        if sql.startswith("SELECT 'requirement'"):
            return Result(self.settings if params[0]=="PVM" else [r for r in self.settings if r[0]!="override"])
        if sql.startswith("SELECT device_id,service_date,meal FROM"):
            return Result([self.consumption[params[0]][:3]] if params[0] in self.consumption else [])
        if sql.startswith("INSERT INTO meal_consumption"):
            self.consumption[params[0]]=params[1:]
            return Result()
        if sql.startswith("SELECT cutoff FROM collection_settings"):
            return Result([("18:30",)])
        if sql.startswith("SELECT meal_date FROM submissions"):
            return Result([(self.submissions[params[0]][0],)] if params[0] in self.submissions else [])
        if sql.startswith("INSERT INTO submissions"):
            self.submissions.setdefault(params[0],params[1:])
            return Result()
        if sql.startswith("SELECT device_id,breakfast,lunch,evening_snacks,dinner FROM submissions"):
            return Result([self.submissions[params[0]][1:6]])
        raise AssertionError(sql)


class APITest(unittest.TestCase):
    def setUp(self):
        self.conn=Connection()
        self.request=SimpleNamespace(state=SimpleNamespace(submission_portal="kiosk"),cookies={"dining_kiosk":"synthetic"})
        self.patches=[patch.object(main,"db",return_value=self.conn),patch.object(main,"datetime",Clock),patch.object(main,"collection_token",return_value="synthetic")]
        for p in self.patches:
            p.start();self.addCleanup(p.stop)
        self.at("07:00")

    def at(self,t):
        Clock.current=datetime.fromisoformat(f"{DAY}T{t}:00+05:30")

    def consume(self,meal="breakfast",day=DAY):
        return main.Consumption(id=uuid4(),device_id=uuid4(),meal=meal,service_date=day)

    def submit(self,day=DAY,**meals):
        selection=dict.fromkeys(main.MENU_FIELDS,False);selection.update(meals)
        return main.Submission(id=uuid4(),device_id=uuid4(),meal_date=day,collection_token="synthetic",**selection)

    def test_expiry_and_idempotent_retry(self):
        value=self.consume()
        self.assertTrue(main.record_consumption(value,self.request)["recorded"])
        self.at("10:30")
        with self.assertRaises(HTTPException) as err:
            main.record_consumption(self.consume(),self.request)
        self.assertEqual(err.exception.detail["code"],"consumption_window_closed")
        self.assertTrue(main.record_consumption(value,self.request)["recorded"])
        self.assertEqual(len(self.conn.consumption),1)
        self.assertEqual(self.conn.consumption[value.id][-1],"PVM")

    def test_before_start_and_previous_date(self):
        self.at("06:59")
        with self.assertRaises(HTTPException):
            main.record_consumption(self.consume(),self.request)
        self.at("15:00")
        with self.assertRaises(HTTPException):
            main.record_consumption(self.consume(day=date(2026,12,29)),self.request)
        self.assertFalse(self.conn.consumption)

    def test_showroom_override_is_resolved_from_credential(self):
        self.conn.settings=[("override","breakfast","08:00","11:00")]
        with self.assertRaises(HTTPException):
            main.record_consumption(self.consume(),self.request)
        self.at("10:45")
        self.assertTrue(main.record_consumption(self.consume(),self.request)["recorded"])
        self.conn.credential=None
        with self.assertRaises(HTTPException):
            main.record_consumption(self.consume(),self.request)

    def test_requirement_and_consumption_are_independent(self):
        self.at("06:59");value=self.submit(breakfast=True)
        self.assertTrue(main.submit(value,self.request)["recorded"])
        self.assertFalse(self.conn.consumption)
        self.at("07:00")
        with self.assertRaises(HTTPException):
            main.submit(self.submit(breakfast=True,lunch=True),self.request)
        self.assertEqual(len(self.conn.submissions),1)
        self.assertTrue(main.submit(value,self.request)["recorded"])
        self.at("16:30")
        with self.assertRaises(HTTPException):
            main.submit(self.submit(dinner=True),self.request)
        self.assertTrue(main.submit(self.submit(date(2026,12,31),breakfast=True),self.request)["recorded"])
        self.assertTrue(main.record_consumption(self.consume("evening_snacks"),self.request)["recorded"])

    def test_admin_scope_and_validation(self):
        client=TestClient(main.app)
        path="/api/admin/meal-windows/global"
        body={k:{"requirement":"12:00","consumption":"10:00"} for k in main.MENU_FIELDS}
        with patch.object(main,"authenticated",return_value=False):
            self.assertEqual(client.put(path,json=body).status_code,401)
            self.assertEqual(client.post("/api/admin/consumption-correction",json={}).status_code,401)
            self.assertEqual(client.put("/portal/kiosk"+path,json=body).status_code,404)
        with patch.object(main,"authenticated",return_value=True):
            self.assertEqual(client.put(path,json=body,headers={"origin":"https://example.test"}).status_code,403)
            self.assertEqual(client.put(path,json=body,headers={"origin":main.ADMIN_ORIGIN,"X-Dining-Confirm":"save-meal-windows"}).status_code,422)


if __name__=="__main__":
    unittest.main()
