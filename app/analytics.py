"""Privacy-conscious first-party analytics.

No cookies, no raw IP addresses, no fingerprints that persist beyond a day.
Do-Not-Track is honoured. Admin, API and static requests are never recorded.
"""
import re
from urllib.parse import urlparse

from flask import g, request

from . import db as dbm
from .security import visitor_hash

BOT = re.compile(r"bot|crawl|spider|slurp|bing|facebookexternalhit|preview|monitor|curl|wget|python-requests|headless", re.I)
SEARCH_HOSTS = ("google.", "bing.", "duckduckgo.", "yahoo.", "yandex.", "baidu.")
SOCIAL_HOSTS = ("facebook.", "fb.", "instagram.", "t.co", "twitter.", "x.com", "whatsapp.", "youtube.", "linkedin.", "tiktok.")


def device_of(ua):
    ua = ua or ""
    if re.search(r"ipad|tablet|(android(?!.*mobile))", ua, re.I):
        return "tablet"
    if re.search(r"mobi|iphone|android", ua, re.I):
        return "mobile"
    return "desktop"


def source_of(referrer, utm, own_host):
    if utm:
        return utm.lower()[:40]
    if not referrer:
        return "direct"
    host = (urlparse(referrer).netloc or "").lower().replace("www.", "")
    if not host or host == own_host.lower().replace("www.", ""):
        return "internal"
    if any(h in host for h in SEARCH_HOSTS):
        return "search engines"
    if any(h in host for h in SOCIAL_HOSTS):
        return "social media"
    return host[:60]


def track(response):
    """after_request hook: record one anonymous hit per successful public page view."""
    try:
        if request.method != "GET" or response.status_code != 200 or not response.mimetype == "text/html":
            return
        p = request.path
        if p.startswith(("/admin", "/api", "/static", "/media")) or g.get("no_track"):
            return
        if request.headers.get("DNT") == "1" or request.headers.get("Sec-GPC") == "1":
            return
        ua = request.headers.get("User-Agent", "")
        if not ua or BOT.search(ua) or request.headers.get("Purpose") == "prefetch":
            return
        if g.get("user") is not None:  # never count staff browsing
            return
        if dbm.get_setting("analytics_enabled") != "1":
            return
        dbm.execute(
            "INSERT INTO page_views(path,kind,ref,source,device,visitor) VALUES (?,?,?,?,?,?)",
            (p[:200], g.get("page_kind", "page"), str(g.get("page_ref", "")),
            source_of(request.referrer, request.args.get("utm_source", ""), request.host),
            device_of(ua), visitor_hash()))
    except Exception:
        pass


def summary(days=30):
    since = f"-{int(days)} days"
    q = dbm.q
    w = "WHERE day >= date('now', ?)"
    total = q(f"SELECT COUNT(*) c, COUNT(DISTINCT visitor) v FROM page_views {w}", (since,), one=True)
    daily = q(f"SELECT day, COUNT(*) c FROM page_views {w} GROUP BY day ORDER BY day", (since,))
    top_pages = q(f"SELECT path, COUNT(*) c FROM page_views {w} GROUP BY path ORDER BY c DESC LIMIT 10", (since,))
    news = q(f"SELECT n.title, COUNT(*) c FROM page_views p JOIN news n ON n.id=CAST(p.ref AS INTEGER) "
            f"WHERE p.kind='news' AND p.day >= date('now', ?) GROUP BY n.id ORDER BY c DESC LIMIT 10", (since,))
    events = q(f"SELECT e.title, COUNT(*) c FROM page_views p JOIN events e ON e.id=CAST(p.ref AS INTEGER) "
            f"WHERE p.kind='event' AND p.day >= date('now', ?) GROUP BY e.id ORDER BY c DESC LIMIT 10", (since,))
    sources = q(f"SELECT source, COUNT(*) c FROM page_views {w} GROUP BY source ORDER BY c DESC LIMIT 10", (since,))
    devices = q(f"SELECT device, COUNT(*) c FROM page_views {w} GROUP BY device ORDER BY c DESC", (since,))
    gallery = q(f"SELECT action, COUNT(*) c FROM engagement {w} GROUP BY action ORDER BY c DESC", (since,))
    gal_views = q(f"SELECT COUNT(*) c FROM page_views {w} AND kind='gallery'", (since,), one=True)["c"]
    return {"views": total["c"], "visitors": total["v"], "daily": [dict(r) for r in daily],
            "top_pages": top_pages, "news": news, "events": events, "sources": sources,
            "devices": devices, "gallery": gallery, "gallery_views": gal_views, "days": days}
