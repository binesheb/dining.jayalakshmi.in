"""Run only against a disposable PostgreSQL database in the dashboard CI job."""
import os
from datetime import date,datetime,timezone
import psycopg
from backend.dashboard import read_snapshot
D=date(2026,12,30)
REG=[{"code":"COK","name":"Kochi","active":True,"kind":"showroom"},
     {"code":"PVM","name":"Palarivattom","active":True,"kind":"showroom"}]
with psycopg.connect(os.environ["DASHBOARD_TEST_DSN"]) as conn:
    conn.execute("""CREATE TABLE submissions(id uuid PRIMARY KEY,meal_date date,showroom text,
        created_at timestamptz,breakfast bool,lunch bool,evening_snacks bool,dinner bool);
        CREATE TABLE counter_resets(meal_date date PRIMARY KEY,reset_at timestamptz);
        CREATE TABLE reset_events(id bigint GENERATED ALWAYS AS IDENTITY,meal_date date,created_at timestamptz);
        CREATE TABLE meal_consumption(id uuid PRIMARY KEY,service_date date,showroom text,meal text,created_at timestamptz);
        CREATE TABLE kiosk_credentials(showroom text,enabled bool,paired bool);
        CREATE TABLE daily_menus(meal_date date,breakfast text,lunch text,evening_snacks text,dinner text,items jsonb);
        CREATE TABLE dining_showrooms(code text PRIMARY KEY,active bool DEFAULT true);
        INSERT INTO dining_showrooms(code) VALUES ('COK'),('PVM');
        INSERT INTO counter_resets VALUES ('2026-12-30','2026-12-30 06:00+00');
        INSERT INTO reset_events(meal_date,created_at) VALUES ('2026-12-30','2026-12-30 06:00+00');
        INSERT INTO submissions VALUES
        ('00000000-0000-0000-0000-000000000001','2026-12-30','COK','2026-12-30 05:00+00',true,true,true,true),
        ('00000000-0000-0000-0000-000000000002','2026-12-30','COK','2026-12-30 07:00+00',false,true,false,true),
        ('00000000-0000-0000-0000-000000000003','2026-12-30','PVM','2026-12-30 07:01+00',true,true,false,false),
        ('00000000-0000-0000-0000-000000000004','2026-12-30',NULL,'2026-12-30 07:02+00',true,true,true,true);
        INSERT INTO meal_consumption VALUES
        ('00000000-0000-0000-0000-000000000005','2026-12-30','COK','lunch','2026-12-30 07:30+00');
        INSERT INTO kiosk_credentials VALUES ('COK',true,true),('PVM',true,false);
        INSERT INTO daily_menus VALUES ('2026-12-30','Idli','Rice','','',NULL);""")
with psycopg.connect(os.environ["DASHBOARD_TEST_DSN"]) as conn:
    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    s=read_snapshot(conn,REG,D,"*",7,{"date":str(D),"status":"live","stale":False,"counts":{"COK":0,"PVM":3}})
    assert s["requested"]["total"]==4 and s["requested"]["covered"]==2
    assert s["consumed"]["total"]==1 and s["consumed"]["covered"]==1
    assert s["requested"]==s["trends"][-1]["requested"]
    assert s["unassigned"]["request_records"]==1 and len(s["activity"])==4
    assert s["legacy_menu"]["breakfast"]==[{"name":"Idli"}]
    assert not s["vendor_foundation"]
    scoped=read_snapshot(conn,REG,D,"COK",7,{})
    assert scoped["requested"]["total"]==2 and scoped["unassigned"] is None
    assert all(e["showroom"]=="COK" for e in scoped["activity"])
    assert len(scoped["kiosks"])==1 and scoped["attendance"]["total"] is None
# Exercise optional vendor schema and published-only filtering.
from pathlib import Path
with psycopg.connect(os.environ["DASHBOARD_TEST_DSN"],autocommit=True) as conn:
    conn.execute(Path("migrations/multi_vendor/001_foundation.sql").read_text())
    conn.execute("""INSERT INTO dining_vendor.organizations(id,display_name) VALUES ('11111111-1111-1111-1111-111111111111','Vendor A');
      INSERT INTO dining_vendor.contracts(id,vendor_id,reference,validity,state) VALUES
      ('22222222-2222-2222-2222-222222222222','11111111-1111-1111-1111-111111111111','test','[2026-01-01,2027-01-01)','active');
      INSERT INTO dining_vendor.assignments(id,contract_id,vendor_id,contract_validity,showroom_code,meal,validity,state) VALUES
      ('33333333-3333-3333-3333-333333333333','22222222-2222-2222-2222-222222222222','11111111-1111-1111-1111-111111111111','[2026-01-01,2027-01-01)','COK','lunch','[2026-01-01,2027-01-01)','active');
      INSERT INTO dining_vendor.menus(id,assignment_id,vendor_id,showroom_code,meal,assignment_validity,service_date,revision,status,items,created_by,published_by,published_at) VALUES
      ('44444444-4444-4444-4444-444444444444','33333333-3333-3333-3333-333333333333','11111111-1111-1111-1111-111111111111','COK','lunch','[2026-01-01,2027-01-01)','2026-12-30',1,'published','[{"name":"Rice"}]','admin','admin',now()),
      ('55555555-5555-5555-5555-555555555555','33333333-3333-3333-3333-333333333333','11111111-1111-1111-1111-111111111111','COK','lunch','[2026-01-01,2027-01-01)','2026-12-30',2,'draft','[{"name":"Unpublished"}]','vendor',NULL,NULL);""")
with psycopg.connect(os.environ["DASHBOARD_TEST_DSN"]) as conn:
    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    s=read_snapshot(conn,REG,D,"COK",7,{})
    assert s["vendor_foundation"] and len(s["vendor_menus"])==1
    assert s["vendor_menus"][0]["items"]==[{"name":"Rice"}]
    assert not read_snapshot(conn,REG,D,"PVM",7,{})["vendor_menus"]
print("PostgreSQL reconciliation, scope, optional vendor schema and publication tests passed")
