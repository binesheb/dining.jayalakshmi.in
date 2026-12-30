"""Standalone service; intentionally not registered in production routes."""
import hashlib
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
ROLES = {
    "requirements": {"vendor_manager", "requirements_viewer"},
    "menu_read": {"vendor_manager", "menu_editor", "requirements_viewer"},
    "menu_write": {"vendor_manager", "menu_editor"},
    "publish": {"vendor_manager", "menu_editor"},
}

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def create_identity(conn, subject, username, password):
    username = username.strip().lower()
    if not 3 <= len(username) <= 100 or not 12 <= len(password) <= 256:
        raise ValueError("Invalid credentials")
    conn.execute("INSERT INTO dining_vendor.identities(subject,username,password_hash) VALUES (%s,%s,%s)", (subject,username,hasher.hash(password)))

def login(conn, username, password):
    username = username.strip().lower()
    if not 3 <= len(username) <= 100 or not 1 <= len(password) <= 256:
        return None
    conn.execute("SELECT pg_advisory_xact_lock(482037)")
    conn.execute("DELETE FROM dining_vendor.login_attempts WHERE attempted_at < now()-interval '5 minutes'")
    if conn.execute("SELECT count(*) FROM dining_vendor.login_attempts").fetchone()[0] >= 100:
        return None
    if conn.execute("SELECT count(*) FROM dining_vendor.login_attempts WHERE username=%s",(username,)).fetchone()[0] >= 10:
        return None
    row = conn.execute("SELECT subject,password_hash,enabled FROM dining_vendor.identities WHERE username=%s",(username,)).fetchone()
    try:
        valid = hasher.verify(row[1] if row else DUMMY_HASH,password)
    except (VerificationError, InvalidHashError):
        valid = False
    if not row or not row[2] or not valid:
        conn.execute("INSERT INTO dining_vendor.login_attempts(username) VALUES (%s)",(username,))
        return None
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM dining_vendor.sessions WHERE expires_at<=now()")
    conn.execute("INSERT INTO dining_vendor.sessions VALUES (%s,%s,now()+interval '8 hours')",(digest(token),row[0]))
    return token

def subject_for(conn, token):
    if not isinstance(token,str) or not 1 <= len(token) <= 128:
        return None
    row = conn.execute("SELECT i.subject FROM dining_vendor.sessions s JOIN dining_vendor.identities i ON i.subject=s.subject WHERE s.token_hash=%s AND s.expires_at>now() AND i.enabled",(digest(token),)).fetchone()
    return row[0] if row else None

def logout(conn, token):
    if not isinstance(token,str) or not 1 <= len(token) <= 128:
        return
    conn.execute("DELETE FROM dining_vendor.sessions WHERE token_hash=%s",(digest(token),))

def revoke(conn, subject):
    conn.execute("DELETE FROM dining_vendor.sessions WHERE subject=%s",(subject,))

def authorize(conn, token, vendor_id, showroom, meal, day, action):
    subject = subject_for(conn,token)
    if not subject or action not in ROLES:
        return False
    row = conn.execute("""SELECT m.role FROM dining_vendor.memberships m
      JOIN dining_vendor.organizations v ON v.id=m.vendor_id
      JOIN dining_vendor.assignments a ON a.vendor_id=v.id
      JOIN dining_vendor.contracts c ON c.id=a.contract_id AND c.vendor_id=v.id
      JOIN public.dining_showrooms sh ON sh.code=a.showroom_code
      WHERE m.identity_subject=%s AND m.vendor_id=%s AND m.enabled AND v.enabled
      AND a.showroom_code=%s AND a.meal=%s AND a.validity @> %s::date
      AND c.validity @> %s::date AND a.state='active' AND c.state='active' AND sh.active""",
      (subject,vendor_id,showroom,meal,day,day)).fetchone()
    return bool(row and row[0] in ROLES[action])
