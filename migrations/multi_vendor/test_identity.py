import os
import sys
from datetime import date
from pathlib import Path
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"backend"))
from vendor_identity import create_identity, login, authorize, logout, revoke, subject_for

A="00000000-0000-0000-0000-000000000001"
B="00000000-0000-0000-0000-000000000002"
C="10000000-0000-0000-0000-000000000001"
D="20000000-0000-0000-0000-000000000001"
day=date(2030,3,1)
password="synthetic-only-password"
with psycopg.connect("") as conn:
    conn.execute("INSERT INTO dining_vendor.organizations(id,display_name) VALUES (%s,'A'),(%s,'B')",(A,B))
    conn.execute("INSERT INTO dining_vendor.contracts(id,vendor_id,reference,validity,state) VALUES (%s,%s,'A','[2030-01-01,2031-01-01)','active')",(C,A))
    conn.execute("INSERT INTO dining_vendor.assignments VALUES (%s,%s,%s,'[2030-01-01,2031-01-01)','COK','lunch','[2030-01-01,2031-01-01)','active')",(D,C,A))
    create_identity(conn,"alice","Alice",password)
    create_identity(conn,"bob","Bob",password)
    conn.execute("INSERT INTO dining_vendor.memberships(id,vendor_id,identity_subject,role) VALUES (gen_random_uuid(),%s,'alice','menu_editor'),(gen_random_uuid(),%s,'bob','requirements_viewer')",(A,A))
    assert login(conn,"alice","wrong") is None
    token=login(conn,"ALICE",password)
    assert token and subject_for(conn,token)=="alice"
    assert authorize(conn,token,A,"COK","lunch",day,"publish")
    assert not authorize(conn,token,B,"COK","lunch",day,"publish")
    assert not authorize(conn,token,A,"PVM","lunch",day,"publish")
    assert not authorize(conn,token,A,"COK","dinner",day,"publish")
    assert not authorize(conn,token,A,"COK","lunch",date(2031,1,1),"publish")
    assert not authorize(conn,token,A,"COK","lunch",day,"attendance")
    bob=login(conn,"bob",password)
    assert authorize(conn,bob,A,"COK","lunch",day,"requirements")
    assert not authorize(conn,bob,A,"COK","lunch",day,"publish")
    conn.execute("UPDATE dining_vendor.memberships SET enabled=false WHERE identity_subject='alice'")
    assert not authorize(conn,token,A,"COK","lunch",day,"publish")
    logout(conn,bob)
    assert subject_for(conn,bob) is None
    revoke(conn,"alice")
    assert subject_for(conn,token) is None
    conn.rollback()
print("DIN-VND-003 synthetic identity checks passed")
