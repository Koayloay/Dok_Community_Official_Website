"""Public content queries, visibility rules and text rendering filters."""
import re
from datetime import datetime

from markupsafe import Markup, escape

from . import db as dbm

# One definition of "publicly visible" shared by pages, search and the sitemap.
VISIBLE = {
    "news": "status='published' AND published_at <= datetime('now','+3 hours')",
    "events": "status='published'",
    "announcements": "status='published' AND published_at <= datetime('now','+3 hours')",
    "projects": "status='published'",
    "football": "status='published'",
    "leaders": "status='published'",
    "elders": "status='published'",
    "media": "status='published'",
    "pages": "status='published'",
}


def vis(table):
    return VISIBLE[table]


def _rows(sql, args=()):
    return [dict(r) for r in dbm.q(sql, args)]


def news_list(limit=12, offset=0, category=None, featured=False):
    where = vis("news")
    args = []
    if category:
        where += " AND category=?"
        args.append(category)
    if featured:
        where += " AND featured=1"
    return _rows(f"SELECT * FROM news WHERE {where} ORDER BY published_at DESC LIMIT ? OFFSET ?", (*args, limit, offset))


def news_count(category=None):
    where = vis("news") + (" AND category=?" if category else "")
    return dbm.q(f"SELECT COUNT(*) c FROM news WHERE {where}", (category,) if category else (), one=True)["c"]


def news_categories():
    return [r["category"] for r in dbm.q(f"SELECT DISTINCT category FROM news WHERE {vis('news')} ORDER BY category")]


def events_upcoming(limit=6, featured=False):
    w = vis("events") + " AND date(COALESCE(NULLIF(ends_at,''),starts_at)) >= date('now','+3 hours')"
    if featured:
        w += " AND featured=1"
    return _rows(f"SELECT * FROM events WHERE {w} ORDER BY starts_at ASC LIMIT ?", (limit,))


def events_past(limit=12, offset=0):
    w = vis("events") + " AND date(COALESCE(NULLIF(ends_at,''),starts_at)) < date('now','+3 hours')"
    return _rows(f"SELECT * FROM events WHERE {w} ORDER BY starts_at DESC LIMIT ? OFFSET ?", (limit, offset))


def events_past_count():
    w = vis("events") + " AND date(COALESCE(NULLIF(ends_at,''),starts_at)) < date('now','+3 hours')"
    return dbm.q(f"SELECT COUNT(*) c FROM events WHERE {w}", one=True)["c"]


def announcements_active(limit=4):
    w = vis("announcements") + " AND (expires_on='' OR date(expires_on) >= date('now','+3 hours'))"
    return _rows(f"SELECT * FROM announcements WHERE {w} ORDER BY pinned DESC, published_at DESC LIMIT ?", (limit,))


def announcements_all(limit=12, offset=0):
    return _rows(f"SELECT * FROM announcements WHERE {vis('announcements')} ORDER BY pinned DESC, published_at DESC LIMIT ? OFFSET ?", (limit, offset))


def announcements_count():
    return dbm.q(f"SELECT COUNT(*) c FROM announcements WHERE {vis('announcements')}", one=True)["c"]


def projects():
    return dbm.cached("projects", lambda: _rows(f"SELECT * FROM projects WHERE {vis('projects')} ORDER BY sort_order, id"))


def leaders():
    return dbm.cached("leaders", lambda: _rows(f"SELECT * FROM leaders WHERE {vis('leaders')} ORDER BY sort_order, id"))


LEADERSHIP_BOARDS = [
    ("big", "Big Board", "The main leadership team of the Association."),
    ("women", "Women's Board", "The women's wing of the Association."),
    ("girls", "Girls' Board", "The girls' wing of the Association."),
    ("students", "Students' Board", "The students of the Association."),
]


def leadership_boards():
    people = leaders()
    return [dict(key=k, title=t, intro=i, members=[l for l in people if l.get("board", "big") == k]) for k, t, i in LEADERSHIP_BOARDS]


def elders():
    return dbm.cached("elders", lambda: _rows(f"SELECT * FROM elders WHERE {vis('elders')} ORDER BY sort_order, id"))


def football_updates(limit=6, offset=0):
    return _rows(f"SELECT * FROM football WHERE {vis('football')} ORDER BY match_date DESC, id DESC LIMIT ? OFFSET ?", (limit, offset))


def football_count():
    return dbm.q(f"SELECT COUNT(*) c FROM football WHERE {vis('football')}", one=True)["c"]


def gallery(category=None):
    def load():
        return _rows(f"SELECT * FROM media WHERE {vis('media')} ORDER BY sort_order, id")
    items = [i for i in dbm.cached("gallery", load) if i["category"] != "pitch"]
    if category and category != "all":
        items = [i for i in items if i["category"] == category]
    return items


GALLERY_CATEGORIES = [("community", "Community"), ("leadership", "Leadership"), ("culture", "Culture"),
                    ("football", "Football"), ("video", "Videos")]


def pitch_photos():
    return dbm.cached("pitch", lambda: _rows(
        f"SELECT * FROM media WHERE {vis('media')} AND category='pitch' ORDER BY sort_order, id"))


def gallery_filter_key(item):
    return "video" if item["kind"] == "video" else item["category"]


def page(slug):
    r = dbm.q(f"SELECT * FROM pages WHERE slug=? AND {vis('pages')}", (slug,), one=True)
    return dict(r) if r else None


def nav(location):
    return dbm.cached("nav-" + location, lambda: _rows(
        "SELECT * FROM nav_items WHERE location=? AND visible=1 ORDER BY sort_order, id", (location,)))


def active_banner():
    r = dbm.q("SELECT * FROM banners WHERE active=1 AND (starts_on='' OR date(starts_on)<=date('now','+3 hours')) "
            "AND (ends_on='' OR date(ends_on)>=date('now','+3 hours')) ORDER BY id DESC LIMIT 1", one=True)
    return dict(r) if r else None


def related(table, item, limit=3):
    """Newest other published items (same category first for news)."""
    if table == "news":
        return _rows(f"SELECT * FROM news WHERE {vis('news')} AND id!=? ORDER BY (category=?) DESC, published_at DESC LIMIT ?",
                    (item["id"], item["category"], limit))
    if table == "events":
        return _rows(f"SELECT * FROM events WHERE {vis('events')} AND id!=? ORDER BY ABS(julianday(starts_at)-julianday(?)) LIMIT ?",
                    (item["id"], item["starts_at"], limit))
    return []


# --- text helpers -----------------------------------------------------------------------------
def render_text(text):
    """Safe lightweight formatting: paragraphs, '## ' headings, '- ' lists. Escapes everything."""
    out, para, items = [], [], []

    def flush_p():
        if para:
            out.append("<p>" + "<br>".join(escape(l) for l in para) + "</p>")
            para.clear()

    def flush_l():
        if items:
            out.append("<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in (text or "").replace("\r", "").split("\n"):
        s = line.strip()
        if not s:
            flush_p(); flush_l()
        elif s.startswith("## "):
            flush_p(); flush_l()
            out.append(f"<h2>{escape(s[3:])}</h2>")
        elif s.startswith("### "):
            flush_p(); flush_l()
            out.append(f"<h3>{escape(s[4:])}</h3>")
        elif s.startswith("- "):
            flush_p()
            items.append(s[2:])
        else:
            flush_l()
            para.append(s)
    flush_p(); flush_l()
    return Markup("".join(out))


def lines(text):
    return [l.strip() for l in (text or "").splitlines() if l.strip()]


def fmt_date(value, fmt="%d %B %Y"):
    d = parse_dt(value)
    return d.strftime(fmt).lstrip("0") if d else ""


def parse_dt(value):
    if not value:
        return None
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value[:19] if "%S" in f else value[:16] if "%H" in f else value[:10], f)
        except ValueError:
            continue
    return None


def iso(value):
    d = parse_dt(value)
    return d.strftime("%Y-%m-%dT%H:%M:%S") if d else ""


def excerpt(text, n=160):
    t = re.sub(r"\s+", " ", re.sub(r"^[#\-\s]+", "", text or "", flags=re.M)).strip()
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"
