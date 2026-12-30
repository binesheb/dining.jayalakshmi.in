"""Read-only admin reporting. The legacy operational write paths are unchanged."""
from datetime import timedelta, datetime
from io import BytesIO
import re
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree.ElementTree import Element, SubElement, tostring
from zoneinfo import ZoneInfo

MEALS = ("breakfast", "lunch", "evening_snacks", "dinner")
LABELS = ("Breakfast", "Lunch", "Evening snacks", "Dinner")
IST = ZoneInfo("Asia/Kolkata")


def aggregate(rows):
    """Sum recorded data, not inferred attendance or unassigned events."""
    known = [row for row in rows if row is not None]
    return {"meals": {k: sum(r[k] for r in known) for k in MEALS} if known else None,
            "total": sum(sum(r.values()) for r in known) if known else None,
            "covered": len(known), "locations": len(rows)}


def read_snapshot(conn, registry, day, showroom, days, attendance):
    locations = [r for r in registry if showroom == "*" or r["code"] == showroom]
    codes = [r["code"] for r in locations]
    start = day - timedelta(days=days-1)
    # The caller uses a repeatable-read, read-only database transaction.
    request_rows = conn.execute("""SELECT s.meal_date,s.showroom,
        count(*) FILTER (WHERE breakfast),count(*) FILTER (WHERE lunch),
        count(*) FILTER (WHERE evening_snacks),count(*) FILTER (WHERE dinner)
        FROM submissions s LEFT JOIN counter_resets r ON r.meal_date=s.meal_date
        WHERE s.meal_date BETWEEN %s AND %s AND s.showroom=ANY(%s)
        AND s.created_at>COALESCE(r.reset_at,'-infinity'::timestamptz)
        GROUP BY s.meal_date,s.showroom""", (start,day,codes)).fetchall()
    consumption_rows = conn.execute("""SELECT service_date,showroom,meal,count(*)
        FROM meal_consumption WHERE service_date BETWEEN %s AND %s AND showroom=ANY(%s)
        GROUP BY service_date,showroom,meal""", (start,day,codes)).fetchall()
    requested = {(d,code):dict(zip(MEALS,values)) for d,code,*values in request_rows}
    consumed = {}
    for d,code,meal,n in consumption_rows:
        if meal in MEALS:
            consumed.setdefault((d,code),dict.fromkeys(MEALS,0))[meal] = n
    live = (attendance.get("date")==str(day) and attendance.get("status")=="live"
            and not attendance.get("stale",True))
    rows = [dict(r, requested=requested.get((day,r["code"])),
                 consumed=consumed.get((day,r["code"])),
                 attendance=attendance.get("counts",{}).get(r["code"]) if live else None)
            for r in locations]
    trends = []
    for i in range(days):
        d = start + timedelta(days=i)
        trends.append({"date":str(d),
                       "requested":aggregate([requested.get((d,c)) for c in codes]),
                       "consumed":aggregate([consumed.get((d,c)) for c in codes])})
    unassigned = None
    if showroom == "*":
        q,c = conn.execute("""SELECT
            (SELECT count(*) FROM submissions WHERE meal_date=%s AND showroom IS NULL
            AND created_at>COALESCE((SELECT reset_at FROM counter_resets WHERE meal_date=%s),'-infinity'::timestamptz)),
            (SELECT count(*) FROM meal_consumption WHERE service_date=%s AND showroom IS NULL)""",
            (day,day,day)).fetchone()
        unassigned = {"request_records":q,"consumption_records":c}
    events = conn.execute("""SELECT kind,showroom,created_at,meals FROM (
        SELECT 'Request' AS kind,showroom,created_at,
            array_remove(ARRAY[CASE WHEN breakfast THEN 'Breakfast' END,
              CASE WHEN lunch THEN 'Lunch' END,CASE WHEN evening_snacks THEN 'Evening snacks' END,
              CASE WHEN dinner THEN 'Dinner' END],NULL) AS meals,id::text AS event_id
        FROM submissions WHERE meal_date=%s AND showroom=ANY(%s)
          AND created_at>COALESCE((SELECT reset_at FROM counter_resets WHERE meal_date=%s),'-infinity'::timestamptz)
        UNION ALL
        SELECT 'Consumption',showroom,created_at,ARRAY[meal],id::text
        FROM meal_consumption WHERE service_date=%s AND showroom=ANY(%s)
        UNION ALL
        SELECT 'Counter reset',NULL,created_at,ARRAY[]::text[],id::text
        FROM reset_events WHERE meal_date=%s AND %s
        ) e ORDER BY created_at DESC,kind,event_id DESC LIMIT 30""",
        (day,codes,day,day,codes,day,showroom=="*")).fetchall()
    kiosks = conn.execute("""SELECT showroom,count(*) FILTER (WHERE enabled AND paired),
        count(*) FILTER (WHERE enabled AND NOT paired),count(*) FILTER (WHERE NOT enabled)
        FROM kiosk_credentials WHERE showroom=ANY(%s) GROUP BY showroom ORDER BY showroom""",(codes,)).fetchall()
    # Standalone vendor migration is optional. Never present the global legacy menu as a showroom-specific one.
    vendor_ready = conn.execute("""SELECT to_regclass('dining_vendor.organizations') IS NOT NULL
        AND to_regclass('dining_vendor.contracts') IS NOT NULL
        AND to_regclass('dining_vendor.assignments') IS NOT NULL
        AND to_regclass('dining_vendor.menus') IS NOT NULL""").fetchone()[0]
    vendor_menus = []
    if vendor_ready:
        vendor_menus = [dict(zip(("showroom","meal","vendor","items","published_at"),r))
            for r in conn.execute("""SELECT a.showroom_code,a.meal,o.display_name,m.items,m.published_at
                FROM dining_vendor.assignments a
                JOIN dining_vendor.organizations o ON o.id=a.vendor_id
                JOIN dining_vendor.contracts c ON c.id=a.contract_id AND c.vendor_id=a.vendor_id
                LEFT JOIN dining_vendor.menus m ON m.assignment_id=a.id AND m.service_date=%s
                    AND m.status='published'
                WHERE a.showroom_code=ANY(%s) AND a.validity @> %s::date
                    AND a.state='active' AND o.enabled AND c.state='active'
                ORDER BY a.showroom_code,a.meal""",(day,codes,day)).fetchall()]
    legacy = conn.execute("""SELECT breakfast,lunch,evening_snacks,dinner,items
        FROM daily_menus WHERE meal_date=%s""",(day,)).fetchone()
    legacy_menu = (legacy[4] if legacy[4] is not None else
        {k:[{"name":v}] if v else [] for k,v in zip(MEALS,legacy[:4])}) if legacy else None
    known_att = [r["attendance"] for r in rows if r["attendance"] is not None]
    return {"date":str(day),"showroom":showroom,"period":days,
            "as_of":datetime.now(IST).isoformat(),"registry":registry,
            "locations":rows,"requested":trends[-1]["requested"],"consumed":trends[-1]["consumed"],
            "attendance":{"total":sum(known_att) if known_att else None,
              "covered":len(known_att),"locations":len(rows),"status":attendance.get("status","unavailable"),
              "stale":not live,"received_at":attendance.get("received_at"),
              "unmapped":attendance.get("unmapped",[]) if showroom=="*" and live else []},
            "trends":trends,"unassigned":unassigned,
            "activity":[{"kind":k,"showroom":s,"time":t.astimezone(IST).isoformat(),
              "meals":m} for k,s,t,m in events],
            "kiosks":[dict(zip(("showroom","paired","awaiting_pairing","revoked"),r)) for r in kiosks],
            "vendor_foundation":vendor_ready,"vendor_menus":vendor_menus,"legacy_menu":legacy_menu}


def workbook(snapshot):
    """Small standards-based XLSX, with inline strings (never formulas) and numeric cells."""
    sheets = []
    def sheet(name, rows):
        root = Element("worksheet", xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main")
        data = SubElement(root,"sheetData")
        for i, values in enumerate(rows,1):
            row = SubElement(data,"row",r=str(i))
            for j,value in enumerate(values):
                if value is None:
                    continue
                ref = chr(65+j)+str(i)
                if type(value) in (int,float):
                    SubElement(SubElement(row,"c",r=ref),"v").text=str(value)
                else:
                    cell=SubElement(row,"c",r=ref,t="inlineStr")
                    SubElement(SubElement(cell,"is"),"t",{"{http://www.w3.org/XML/1998/namespace}space":"preserve"}).text=re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]","",str(value))
        sheets.append((name,tostring(root,encoding="utf-8",xml_declaration=True)))
    s=snapshot
    scope=s["showroom"]
    updated=s["as_of"]
    metadata=[["Date",s["date"]],["Scope",scope],["Generated IST",updated],
              ["Counts","Recorded attributed events only; blank = no records/unavailable, not zero."],
              ["Attendance source","HRONE read-only"],["Attendance received",s["attendance"]["received_at"]],
              ["Attendance status","unavailable/stale" if s["attendance"]["stale"] else "live"]]
    if s["unassigned"] is not None:
        metadata.extend([["Unassigned request records",s["unassigned"]["request_records"]],
                         ["Unassigned consumption records",s["unassigned"]["consumption_records"]]])
    for k in ("requested","consumed","attendance"):
        a=s[k];metadata.append([k,a["total"],a["covered"],a["locations"]])
    sheet("Summary",metadata)
    rows=[["Date","Code","Location","Attendance","Meal","Requested","Consumed"]]
    for r in s["locations"]:
        rows.extend([[s["date"],r["code"],r["name"],r["attendance"],label,
                      (r["requested"] or {}).get(k),(r["consumed"] or {}).get(k)]
                     for k,label in zip(MEALS,LABELS)])
    sheet("Showrooms",rows)
    sheet("Trends",[["Date","Requested","Consumed","Request coverage","Consumption coverage","Locations"]]+
          [[r["date"],r["requested"]["total"],r["consumed"]["total"],r["requested"]["covered"],
            r["consumed"]["covered"],r["requested"]["locations"]] for r in s["trends"]])
    out=BytesIO()
    pkg="http://schemas.openxmlformats.org/package/2006/relationships"
    rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    types=Element("Types",xmlns="http://schemas.openxmlformats.org/package/2006/content-types")
    SubElement(types,"Default",Extension="rels",ContentType="application/vnd.openxmlformats-package.relationships+xml")
    SubElement(types,"Default",Extension="xml",ContentType="application/xml")
    SubElement(types,"Override",PartName="/xl/workbook.xml",ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    package=Element("Relationships",xmlns=pkg)
    SubElement(package,"Relationship",Id="rId1",Type=rel+"/officeDocument",Target="xl/workbook.xml")
    wb=Element("workbook",xmlns=ns)
    ws=SubElement(wb,"sheets")
    links=Element("Relationships",xmlns=pkg)
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        for i,(name,data) in enumerate(sheets,1):
            path=f"worksheets/sheet{i}.xml"
            SubElement(ws,"sheet",name=name,sheetId=str(i),attrib={"{"+rel+"}id":f"rId{i}"})
            SubElement(links,"Relationship",Id=f"rId{i}",Type=rel+"/worksheet",Target=path)
            SubElement(types,"Override",PartName="/xl/"+path,ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
            z.writestr("xl/"+path,data)
        for path,tree in [("[Content_Types].xml",types),("_rels/.rels",package),("xl/workbook.xml",wb),("xl/_rels/workbook.xml.rels",links)]:
            z.writestr(path,tostring(tree,encoding="utf-8",xml_declaration=True))
    return out.getvalue()
