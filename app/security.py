"""Authentication, CSRF, rate limiting, spam protection and security headers."""
import hashlib
import hmac
import secrets
import time
from functools import wraps
from urllib.parse import urlparse

from flask import (abort, current_app, flash, g, redirect, request, session,
                url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from . import db as dbm

MIN_PASSWORD = 10
IDLE_TIMEOUT = 2 * 60 * 60  # seconds
_DUMMY_HASH = generate_password_hash("not-a-real-password")


# --- pseudonymous identifiers (never store raw IPs) -------------------------
def client_ip():
    if current_app.config.get("TRUSTED_PROXY"):
        fwd = request.headers.get("X-Forwarded-For", "")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.remote_addr or "0.0.0.0"


def ip_hash():
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, client_ip().encode(), hashlib.sha256).hexdigest()[:24]


def visitor_hash():
    """Daily-rotating anonymous visitor id for analytics (no cookie, no IP kept)."""
    day = time.strftime("%Y-%m-%d", time.gmtime())
    raw = f"{day}|{client_ip()}|{request.headers.get('User-Agent', '')}"
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, raw.encode(), hashlib.sha256).hexdigest()[:20]


# --- CSRF -------------------------------------------------------------------
def csrf_token():
    tok = session.get("_csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["_csrf"] = tok
    return tok


PUBLIC_FORM_ENDPOINTS = {"public.subscribe", "public.feedback", "public.event_register"}


def check_csrf():
    sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf", "")
    if not expected or not sent or not hmac.compare_digest(sent, expected):
        log_security("csrf_failed", detail=request.path)
        if request.endpoint in PUBLIC_FORM_ENDPOINTS:      # visitors get a friendly retry, not an error page
            flash("Your page had been open for a while. Nothing was sent yet — please try again.", "error")
            abort(redirect(safe_next(request.form.get("next")) or "/"))
        abort(400, "Security token missing or expired. Please reload the page and try again.")


# --- password handling --------------------------------------------------------
def hash_password(pw):
    return generate_password_hash(pw, method="scrypt")


def password_problem(pw):
    if len(pw) < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters."
    if pw.lower() == pw or pw.upper() == pw or not any(c.isdigit() for c in pw):
        return "Use upper and lower case letters and at least one number."
    return None


# --- logs ----------------------------------------------------------------------
def log_security(kind, email="", detail=""):
    try:
        dbm.execute(
            "INSERT INTO security_events(kind,email,ip_hash,detail) VALUES (?,?,?,?)",
            (kind, email[:200], ip_hash(), detail[:500]),
        )
    except Exception:  # logging must never break a request
        pass


def log_activity(action, target="", detail=""):
    u = g.get("user")
    try:
        dbm.execute(
            "INSERT INTO activity_log(user_id,user_email,action,target,detail) VALUES (?,?,?,?,?)",
            (u["id"] if u else None, u["email"] if u else "", action, target[:200], detail[:500]),
        )
    except Exception:
        pass


# --- login throttling ----------------------------------------------------------
def too_many_failures(email):
    ih = ip_hash()
    ip_fails = dbm.q(
        "SELECT COUNT(*) c FROM security_events WHERE kind='login_failed' AND ip_hash=? "
        "AND ts > datetime('now','-15 minutes')", (ih,), one=True)["c"]
    em_fails = dbm.q(
        "SELECT COUNT(*) c FROM security_events WHERE kind='login_failed' AND email=? "
        "AND ts > datetime('now','-15 minutes')", (email.lower(),), one=True)["c"]
    return ip_fails >= 10 or em_fails >= 5


def authenticate(email, password):
    email = (email or "").strip().lower()
    if too_many_failures(email):
        log_security("login_blocked", email)
        return None, "Too many failed attempts. Please wait 15 minutes and try again."
    user = dbm.q("SELECT * FROM users WHERE email=? AND active=1", (email,), one=True)
    ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password or "")
    if not (user and ok):
        log_security("login_failed", email)
        return None, "Incorrect e-mail or password."
    return user, None


def login_user(user):
    session.clear()
    session["uid"] = user["id"]
    session["seen"] = int(time.time())
    session.permanent = True
    csrf_token()
    dbm.execute("UPDATE users SET last_login=datetime('now') WHERE id=?", (user["id"],))
    log_security("login_ok", user["email"])


def logout_user():
    session.clear()


def load_user():
    g.user = None
    uid = session.get("uid")
    if not uid:
        return
    now = int(time.time())
    if now - session.get("seen", 0) > IDLE_TIMEOUT:
        session.clear()
        return
    user = dbm.q("SELECT * FROM users WHERE id=? AND active=1", (uid,), one=True)
    if user is None:
        session.clear()
        return
    g.user = user
    if now - session.get("seen", 0) > 60:
        session["seen"] = now


def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if g.get("user") is None:
                return redirect(url_for("admin.login", next=request.path))
            if role == "admin" and g.user["role"] != "admin":
                log_security("forbidden", g.user["email"], request.path)
                abort(403)
            return fn(*a, **kw)
        return wrapper
    return deco


def safe_next(target):
    """Only allow same-site relative redirects."""
    if not target:
        return None
    p = urlparse(target)
    if p.scheme or p.netloc or not target.startswith("/") or target.startswith("//"):
        return None
    return target


# --- spam protection for public forms ---------------------------------------------
def form_timestamp():
    return str(int(time.time()))


def spam_check(form, limit_key, per_hour=6):
    """Honeypot + minimum fill time + per-IP rate limit. Returns an error or None."""
    # Honeypot field, hidden from humans. It must NOT have a name that browsers autofill (such as "website"),
    # otherwise a real visitor's autofill fills it in and the message is wrongly rejected.
    if form.get("hp_extra_note"):
        log_security("spam_honeypot", detail=limit_key)
        return "We could not send that. Please refresh the page and try again."
    try:
        started = int(form.get("_ts", "0"))
    except ValueError:
        started = 0
    if started and time.time() - started < 1:
        log_security("spam_too_fast", detail=limit_key)
        return "That was very quick! Please check your details and press the button once more."
    n = dbm.q(
        "SELECT COUNT(*) c FROM security_events WHERE kind=? AND ip_hash=? AND ts > datetime('now','-1 hour')",
        ("form:" + limit_key, ip_hash()), one=True)["c"]
    if n >= per_hour:
        return "Too many messages were sent from your connection in the last hour. Please try again a little later."
    return None


def count_submission(limit_key):
    """Count a SUCCESSFUL submission towards the hourly limit (mistakes and validation errors are free)."""
    log_security("form:" + limit_key)


# --- response headers -----------------------------------------------------------------
def apply_headers(resp):
    s = current_app.config
    ga = ""
    try:
        ga_id = dbm.get_setting("ga4_id")
        if ga_id:
            ga = " https://www.googletagmanager.com https://www.google-analytics.com"
    except Exception:
        ga_id = ""
    csp = (
        "default-src 'self'; "
        f"script-src 'self'{ga}; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
        "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
        f"img-src 'self' data: https:; media-src 'self'; "
        f"connect-src 'self'{ga}; "
        "frame-src https://www.google.com https://www.youtube-nocookie.com; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
    )
    resp.headers.setdefault("Content-Security-Policy", csp)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if s.get("SECURE_COOKIES"):
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.path.startswith(("/admin", "/api/admin")):
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return resp
