import unittest
from datetime import date,datetime,timezone
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from backend.dashboard import aggregate, read_snapshot, workbook, MEALS

DAY=date(2026,12,30)
REGISTRY=[{"code":"PVM","name":"=Palarivattom","active":True,"kind":"showroom"},
          {"code":"COK","name":"Kochi","active":True,"kind":"showroom"}]

class Result:
    def __init__(self,values):self.values=values
    def fetchall(self):return self.values
    def fetchone(self):return self.values[0] if self.values else None

class Fixture:
    def execute(self,sql,params=()):
        if "count(*) FILTER (WHERE breakfast)" in sql:
            start,end,codes=params
            return Result([(DAY,"PVM",0,4,0,2)] if "PVM" in codes else [])
        if "GROUP BY service_date,showroom,meal" in sql:
            start,end,codes=params
            return Result([(DAY,"PVM","lunch",3)] if "PVM" in codes else [])
        if "showroom IS NULL" in sql:return Result([(2,1)])
        if "ORDER BY created_at DESC,kind,event_id" in sql:
            return Result([("Request","PVM",datetime(2026,12,30,6,tzinfo=timezone.utc),["Lunch"])] if "PVM" in params[1] else [])
        if "FROM kiosk_credentials" in sql:return Result([("PVM",1,0,0)] if "PVM" in params[0] else [])
        if "to_regclass" in sql:return Result([(False,)])
        if "FROM daily_menus" in sql:return Result([])
        raise AssertionError(sql)

class DashboardTests(unittest.TestCase):
    def snapshot(self,scope="*",stale=False):
        return read_snapshot(Fixture(),REGISTRY,DAY,scope,7,{"date":str(DAY),"status":"live",
            "stale":stale,"received_at":"2026-12-30T12:00:00+05:30","counts":{"PVM":5,"COK":0},
            "unmapped":[{"count":1}]})
    def test_totals_and_trends_reconcile(self):
        s=self.snapshot()
        self.assertEqual(s["requested"]["total"],6)
        self.assertEqual(s["requested"]["meals"]["breakfast"],0)
        self.assertEqual(s["requested"]["covered"],1)
        self.assertEqual(s["consumed"]["total"],3)
        self.assertEqual(s["trends"][-1]["requested"],s["requested"])
        self.assertEqual(s["trends"][-1]["consumed"],s["consumed"])
        self.assertIsNone(s["trends"][0]["requested"]["total"])
        self.assertIsNone(s["locations"][1]["requested"])
        self.assertEqual(s["attendance"]["total"],5)
        self.assertEqual(s["attendance"]["covered"],2)
        self.assertEqual(s["unassigned"],{"request_records":2,"consumption_records":1})
    def test_no_cross_location_data_or_unassigned(self):
        s=self.snapshot("COK")
        self.assertEqual([r["code"] for r in s["locations"]],["COK"])
        self.assertIsNone(s["requested"]["total"])
        self.assertEqual(s["attendance"]["total"],0)
        self.assertIsNone(s["unassigned"])
        self.assertEqual(s["activity"],[])
        self.assertEqual(s["attendance"]["unmapped"],[])
    def test_stale_attendance(self):
        self.assertIsNone(self.snapshot(stale=True)["attendance"]["total"])
    def test_aggregate_missing_and_zero(self):
        self.assertIsNone(aggregate([None])["total"])
        self.assertEqual(aggregate([dict.fromkeys(MEALS,0),None])["total"],0)
    def test_xlsx_cells_not_formulas(self):
        s=self.snapshot()
        data=workbook(s)
        ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            root=ET.fromstring(z.read("xl/worksheets/sheet2.xml"))
            self.assertEqual(root.findall(".//m:f",ns),[])
            self.assertTrue(any(e.text=="=Palarivattom" for e in root.findall(".//m:t",ns)))
            self.assertTrue(any(e.text=="0" for e in root.findall(".//m:v",ns)))
        try:from openpyxl import load_workbook
        except ImportError:return
        wb=load_workbook(BytesIO(data))
        self.assertEqual(wb.sheetnames,["Summary","Showrooms","Trends"])
        self.assertEqual(wb["Showrooms"]["C2"].data_type,"s")
        self.assertEqual(wb["Showrooms"]["F2"].value,0)
        self.assertIsNone(wb["Showrooms"]["F6"].value)

if __name__=="__main__":unittest.main()
