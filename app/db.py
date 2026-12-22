"""SQLite access layer, settings store, content-version cache and helpers."""
import re
import os
import sqlite3
import time
import unicodedata
from pathlib import Path

from flask import current_app, g

SCHEMA = Path(__file__).with_name("schema.sql")

DEFAULT_SETTINGS = {
    # Identity (association-owned information)
    "site_name": "Dok Community Association in Uganda",
    "site_short_name": "DOK Community",
    "tagline": "Association · Uganda",
    "site_description": "Dok Community Association in Uganda – promoting unity, culture, education, and development in Kampala.",
    "site_url": "",
    "contact_email": "dokcommunityassociationinugand@gmail.com",
    "contact_phone": "+256 91852083",
    "whatsapp_number": "25691852083",
    "address": "Kampala, Uganda",
    "facebook_url": "",
    "youtube_url": "",
    "x_url": "",
    # Homepage content
    "hero_eyebrow": "Kampala, Uganda",
    "hero_desc": "A non-profit community organization dedicated to promoting unity, supporting vulnerable members, preserving culture, and advancing education and development among the Dok community.",
    "hero_welcome": "a home for every Dok person in Kampala and beyond. We are united by culture, driven by purpose, and committed to one another.",
    "about_p1": "Dok Community Association in Uganda (DCAU) is a non-profit community organization based in Kampala dedicated to promoting unity, supporting vulnerable members, preserving culture, and advancing education and development among the Dok community.",
    "about_p2": "We are a registered, non-sectional, non-political, and non-partisan association — committed to serving all members equally under the rule of law and democratic principles.",
    "vision": "To be the leading association in Uganda by promoting peace, unity, and discipline.\nTo build a united, empowered, and prosperous Dok community.",
    "mission": "To promote and uphold peace, unity, and discipline\nTo support vulnerable members of the community\nTo preserve and promote the cultural heritage of the Dok people\nTo advance education and development opportunities",
    "programs_intro": "Our programs are designed to empower, support, and uplift every member of the Dok community in Uganda.",
    "leadership_intro": "Our elected leaders are committed to transparency, accountability, and serving the Dok community with integrity.",
    "gallery_intro": "Moments from our community gatherings, programs, and celebrations.",
    "contact_intro": "We'd love to hear from you — reach out to Dok Community Association in Uganda.",
    "footer_text": "Promoting unity, culture, education, and development for the Dok community in Uganda. Based in Kampala.",
    "footer_copyright": "Dok Community Association in Uganda. All rights reserved.",
    "donate_intro": "To make a donation, please contact us directly. We accept:",
    # Football section
    "fb_title": "DOK Community Football Team",
    "fb_intro": "The Dok Community Association proudly backs our own football team — young men from the Dok community playing, training, and competing together in Kampala. More than a squad, it's a home for talent, discipline, and unity.",
    "fb_stat1_num": "11+", "fb_stat1_label": "Active Players",
    "fb_stat2_num": "1", "fb_stat2_label": "Recent Trophy Win",
    "fb_stat3_num": "2026", "fb_stat3_label": "Season",
    "fb_split_title": "Football, built on community",
    "fb_split_p1": "Our football team grew out of the same spirit that drives everything the Dok Community Association does — bringing people together and giving young people a positive outlet to grow. Training sessions, matches, and tournaments have become a rallying point for the whole community.",
    "fb_split_p2": "Whether it's a friendly match on a dusty pitch or a competitive tournament final under lights, the squad plays with pride, representing where they come from every time they step out.",
    "fb_coach_name": "Sebit",
    "fb_coach_role": "Team Manager & Coach",
    "fb_coach_bio": "Leads training, matchday preparation, and player development for the DOK Community football team, building on the same values of discipline and unity that anchor the wider Association.",
    "fb_trophy_title": "Champions on the day that mattered",
    "fb_trophy_text": "Our community football team recently lifted silverware after a hard-fought campaign, capping off a season of dedication with a well-earned trophy. Wins like this are a reminder of what the Dok community can achieve when it stands together — on and off the pitch.",
    # Images (paths relative to the uploads directory)
    "img_logo": "", "img_hero": "", "img_about": "", "img_fb_split": "",
    "img_fb_coach": "", "img_fb_trophy": "", "img_og_default": "",
    # SEO / verification
    "allow_indexing": "1",
    "google_verification": "",
    "bing_verification": "",
    "ga4_id": "",
    "default_og_image": "",
    # Developer credit (URL is blank until the official one is supplied)
    "developer_url": "",
    # Operations
    "maintenance_mode": "0",
    "maintenance_message": "We are carrying out scheduled maintenance and will be back shortly. Thank you for your patience.",
    "content_version": "1",
    "show_newsletter": "1",
    "analytics_enabled": "1",
}


def _journal_mode():
    """WAL (default, fastest). Set DOK_SQLITE_JOURNAL=DELETE on hosts whose file system dislikes WAL files."""
    m = os.environ.get("DOK_SQLITE_JOURNAL", "WAL").strip().upper()
    return m if m in ("WAL", "DELETE", "TRUNCATE") else "WAL"


def connect(path):
    conn = sqlite3.connect(str(path), timeout=15, detect_types=0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = " + _journal_mode())
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_schema(conn):
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    # Upgrade: databases made before the three leadership boards existed get the new column once.
    cols = [r[1] for r in conn.execute("PRAGMA table_info(leaders)")]
    if "board" not in cols:
        conn.execute("ALTER TABLE leaders ADD COLUMN board TEXT NOT NULL DEFAULT 'big' CHECK (board IN ('big','women','girls','students'))")
        conn.execute("UPDATE leaders SET board='women' WHERE role IN ('Women Chairlady','Deputy Finance for Women')")
        conn.execute("UPDATE leaders SET sort_order=7 WHERE role='Women Chairlady'")
        conn.execute("UPDATE leaders SET sort_order=8 WHERE role='Deputy Finance for Women'")
        conn.execute("UPDATE leaders SET sort_order=9 WHERE role='Executive Committee'")
    # Upgrade: widen the allowed board names to include the Students' Board (SQLite needs the table rebuilt for that).
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='leaders'").fetchone()[0]
    if "'students'" not in sql:
        import re as _re
        create = _re.search(r"CREATE TABLE IF NOT EXISTS leaders \(.*?\n\);", SCHEMA.read_text(encoding="utf-8"), _re.S).group(0)
        create = create.replace("IF NOT EXISTS leaders", "leaders__new")
        old_cols = [r[1] for r in conn.execute("PRAGMA table_info(leaders)")]
        conn.commit()
        conn.execute("PRAGMA foreign_keys=OFF")
        try:
            conn.execute("BEGIN")
            conn.execute("DROP TABLE IF EXISTS leaders__new")
            conn.execute(create)
            new_cols = [r[1] for r in conn.execute("PRAGMA table_info(leaders__new)")]
            keep = ",".join(c for c in old_cols if c in new_cols)
            conn.execute(f"INSERT INTO leaders__new({keep}) SELECT {keep} FROM leaders")
            conn.execute("DROP TABLE leaders")
            conn.execute("ALTER TABLE leaders__new RENAME TO leaders")
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.execute("PRAGMA foreign_keys=ON")
    for k, v in DEFAULT_SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", (k, v))
    conn.commit()


def q(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


# --- settings -------------------------------------------------------------
def all_settings():
    rows = get_db().execute("SELECT key,value FROM settings").fetchall()
    d = dict(DEFAULT_SETTINGS)
    d.update({r["key"]: r["value"] for r in rows})
    return d


def get_setting(key, default=""):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if row is None:
        return DEFAULT_SETTINGS.get(key, default)
    return row["value"]


def set_setting(key, value):
    get_db().execute(
        "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    get_db().commit()


# --- content version / tiny cache ------------------------------------------
# Public queries are cached per process and keyed by a version number stored in
# the database, so every worker invalidates together when content changes.
_CACHE = {}
_CACHE_TTL = 300


def content_version():
    row = get_db().execute("SELECT value FROM settings WHERE key='content_version'").fetchone()
    return row["value"] if row else "1"


def bump_content_version():
    db = get_db()
    db.execute(
        "INSERT INTO settings(key,value) VALUES('content_version','1') "
        "ON CONFLICT(key) DO UPDATE SET value=CAST(value AS INTEGER)+1"
    )
    db.commit()


def cached(name, fn, ttl=_CACHE_TTL):
    key = (name, content_version())
    hit = _CACHE.get(key)
    now = time.time()
    if hit and now - hit[0] < ttl:
        return hit[1]
    val = fn()
    if len(_CACHE) > 400:
        _CACHE.clear()
    _CACHE[key] = (now, val)
    return val


# --- slugs -------------------------------------------------------------------
def slugify(text, fallback="item"):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:80] or fallback


def unique_slug(table, text, exclude_id=None):
    assert table in {"news", "events", "announcements", "projects", "football", "pages"}
    base = slugify(text)
    slug, n = base, 2
    while True:
        row = get_db().execute(
            f"SELECT id FROM {table} WHERE slug=?", (slug,)
        ).fetchone()
        if row is None or (exclude_id is not None and row["id"] == exclude_id):
            return slug
        slug = f"{base}-{n}"
        n += 1
