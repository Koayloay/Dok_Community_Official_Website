"""Internal website search (SQLite FTS5).

The index is rebuilt from *published, public* rows only, so unpublished content,
users, subscribers, feedback and private data can never be returned.
"""
import re

from markupsafe import Markup, escape

from . import content as C
from . import db as dbm

KINDS = {
    "news": "News", "event": "Events", "announcement": "Announcements", "project": "Projects",
    "leader": "Leadership", "elder": "Elders", "football": "Football", "photo": "Photos", "video": "Videos", "page": "Pages",
}
PAGE_SIZE = 8


def reindex(conn=None):
    """Rebuild the whole index (cheap at community-site scale)."""
    db = conn or dbm.get_db()
    db.execute("DELETE FROM search_index")
    rows = []
    add = lambda *a: rows.append(a)
    s = {r["key"]: r["value"] for r in db.execute("SELECT key,value FROM settings")}

    def fetch(table):
        return db.execute(f"SELECT * FROM {table} WHERE {C.vis(table)}").fetchall()

    for r in fetch("news"):
        add(r["title"], f"{r['summary']} {r['body']}", "news", f"/news/{r['slug']}", r["category"], r["published_at"], r["cover"], r["published_at"])
    for r in fetch("events"):
        add(r["title"], f"{r['summary']} {r['body']} {r['location']}", "event", f"/events/{r['slug']}", "Event", r["starts_at"], r["cover"], "1970-01-01")
    for r in fetch("announcements"):
        add(r["title"], r["body"], "announcement", f"/announcements/{r['slug']}", "Announcement", r["published_at"], "", r["published_at"])
    for r in fetch("projects"):
        add(r["title"], f"{r['summary']} {r['body']} {r['badge']} {r['bullets']}", "project", f"/projects/{r['slug']}", "Project", "", r["cover"], "1970-01-01")
    for r in fetch("leaders"):
        add(r["name"], f"{r['role']} {r['bio']} {r['term']}", "leader", f"/leadership#leader-{r['id']}", r["role"], "", r["photo"], "1970-01-01")
    for r in fetch("elders"):
        add(r["name"], f"{r['title']} {r['bio']}", "elder", f"/elders#elder-{r['id']}", "Community Elder", "", r["photo"], "1970-01-01")
    for r in fetch("football"):
        add(r["title"], f"{r['summary']} {r['body']}", "football", f"/football/{r['slug']}", r["kind"], r["match_date"], r["cover"], "1970-01-01")
    for r in fetch("media"):
        kind = "video" if r["kind"] == "video" else "photo"
        add(r["title"], f"{r['caption']} {r['alt']} {r['category']}", kind, ("/football" if r["category"] == "pitch" else "/gallery") + f"#media-{r['id']}", r["category"],
            r["created_at"], r["file"] if kind == "photo" else r["poster"], "1970-01-01")
    for r in fetch("pages"):
        add(r["title"], f"{r['summary']} {r['body']}", "page", f"/{r['slug']}", "Page", "", "", "1970-01-01")
    # core public site information
    add("About Dok Community Association", f"{s.get('about_p1','')} {s.get('about_p2','')}", "page", "/#about", "Page", "", "", "1970-01-01")
    add("Vision, Mission and Values", f"{s.get('vision','')} {s.get('mission','')}", "page", "/#about", "Page", "", "", "1970-01-01")
    add("Contact Dok Community Association", f"{s.get('address','')} {s.get('contact_email','')} {s.get('contact_phone','')} donate mobile money bank transfer",
        "page", "/#contact", "Page", "", "", "1970-01-01")
    db.executemany("INSERT INTO search_index(title,body,kind,url,category,date,image,visible_from) VALUES (?,?,?,?,?,?,?,?)", rows)
    db.commit()
    return len(rows)


def _terms(q):
    return [t for t in re.findall(r"[\w']+", q.lower(), flags=re.UNICODE) if t][:8]


def _match(terms):
    return " AND ".join('"' + t.replace('"', "") + '"*' for t in terms)


def search(q, kind="", page=1, per=PAGE_SIZE):
    terms = _terms(q)
    if not terms:
        return {"results": [], "total": 0, "counts": {}, "terms": []}
    m = _match(terms)
    base = "FROM search_index WHERE search_index MATCH ? AND visible_from <= datetime('now','+3 hours')"
    counts = {r["kind"]: r["c"] for r in dbm.q(f"SELECT kind, COUNT(*) c {base} GROUP BY kind", (m,))}
    where = base + (" AND kind=?" if kind in KINDS else "")
    args = (m, kind) if kind in KINDS else (m,)
    total = dbm.q(f"SELECT COUNT(*) c {where}", args, one=True)["c"]
    rows = dbm.q(
        f"SELECT title, body, kind, url, category, date, image, bm25(search_index, 8.0, 1.0) rank {where} "
        "ORDER BY rank LIMIT ? OFFSET ?", (*args, per, (max(page, 1) - 1) * per))
    results = []
    for r in rows:
        results.append({
            "title": highlight(r["title"], terms), "snippet": snippet(r["body"], terms), "kind": r["kind"],
            "kind_label": KINDS.get(r["kind"], r["kind"]), "url": r["url"], "category": r["category"],
            "date": C.fmt_date(r["date"]) if r["date"] else "", "image": r["image"],
        })
    return {"results": results, "total": total, "counts": counts, "terms": terms}


def suggest(q, limit=6):
    terms = _terms(q)
    if not terms:
        return []
    rows = dbm.q(
        "SELECT title, kind, url FROM search_index WHERE search_index MATCH ? AND visible_from <= datetime('now','+3 hours') "
        "ORDER BY bm25(search_index, 10.0, 1.0) LIMIT ?", (_match(terms), limit))
    return [{"title": r["title"], "kind": KINDS.get(r["kind"], r["kind"]), "url": r["url"]} for r in rows]


def highlight(text, terms):
    """Escape first, then wrap matched terms — output is safe HTML."""
    safe = str(escape(text or ""))
    for t in sorted(set(terms), key=len, reverse=True):
        safe = re.sub(f"({re.escape(str(escape(t)))})", r"<mark>\1</mark>", safe, flags=re.I) if "<mark>" not in safe else _hl_outside(safe, t)
    return Markup(safe)


def _hl_outside(safe, term):
    parts = re.split(r"(<mark>.*?</mark>)", safe)
    pat = re.compile(f"({re.escape(str(escape(term)))})", re.I)
    return "".join(p if p.startswith("<mark>") else pat.sub(r"<mark>\1</mark>", p) for p in parts)


def snippet(body, terms, width=180):
    text = re.sub(r"\s+", " ", re.sub(r"^[#\-\s]+", "", body or "", flags=re.M)).strip()
    low = text.lower()
    pos = min((low.find(t) for t in terms if low.find(t) >= 0), default=0)
    start = max(0, pos - width // 3)
    chunk = text[start:start + width]
    if start > 0:
        chunk = "…" + chunk.split(" ", 1)[-1]
    if start + width < len(text):
        chunk = chunk.rsplit(" ", 1)[0] + "…"
    return highlight(chunk, terms)
