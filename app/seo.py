"""SEO: meta tags, canonical URLs, Open Graph, JSON-LD, sitemap and robots.txt."""
import json
from urllib.parse import urlencode

from flask import current_app, request, url_for

from . import content as C
from . import db as dbm
from .config import DEVELOPER_NAME

# Static pages whose SEO can be managed in the admin dashboard.
STATIC_PAGES = {
    "home": ("Home", "/"),
    "news": ("News", "/news"),
    "events": ("Events", "/events"),
    "announcements": ("Announcements", "/announcements"),
    "projects": ("Projects", "/projects"),
    "leadership": ("Leadership", "/leadership"),
    "elders": ("Community Elders", "/elders"),
    "football": ("Football", "/football"),
    "gallery": ("Gallery", "/gallery"),
    "search": ("Search", "/search"),
    "credits": ("Website credits", "/credits"),
}

DEFAULTS = {
    "home": ("Dok Community Association in Uganda", None),
    "news": ("Community News", "News and updates from Dok Community Association in Uganda."),
    "events": ("Community Events", "Upcoming and past events organised by Dok Community Association in Kampala, Uganda."),
    "announcements": ("Community Announcements", "Official announcements for members of the Dok community in Uganda."),
    "projects": ("Community Projects", "Education, welfare, youth and sports projects run by Dok Community Association."),
    "leadership": ("Our Leadership", "Meet the elected leaders of Dok Community Association in Uganda."),
    "elders": ("Our Community Elders", "The elders of Dok Community Association in Uganda."),
    "football": ("DOK Community Football Team", "Match news, results and updates from the DOK Community football team in Kampala."),
    "gallery": ("Photo & Video Gallery", "Photographs and videos from Dok community gatherings, programs and celebrations."),
    "search": ("Search", "Search news, events, projects, leadership and media."),
    "credits": ("Website Credits", "Developer and author attribution for the Dok Community Association website."),
}


def site_url():
    cfg = current_app.config.get("SITE_URL")
    if cfg:
        return cfg
    v = dbm.get_setting("site_url").rstrip("/")
    return v or request.url_root.rstrip("/")


def abs_url(path):
    if not path:
        return ""
    if path.startswith("http"):
        return path
    return site_url() + path


def override(scope, ref):
    r = dbm.q("SELECT * FROM seo_meta WHERE scope=? AND ref=?", (scope, str(ref)), one=True)
    return dict(r) if r else {}


def truncate(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def build_meta(scope, ref, title, description, path, image="", og_type="website", extra_ld=None,
            crumbs=None, noindex=False, published=None, modified=None, canonical_params=None):
    s = dbm.all_settings()
    ov = override(scope, ref)
    site_name = s["site_name"]
    t = ov.get("title") or title
    full_title = t if t.strip().lower() == site_name.strip().lower() else f"{t} | {site_name}"
    desc = truncate(ov.get("description") or description or s["site_description"], 160)
    img = ov.get("og_image") or image or s.get("img_og_default") or s.get("img_hero") or ""
    img_url = abs_url(url_for("public.uploads", path=img)) if img else ""
    indexable = s["allow_indexing"] == "1" and not (noindex or ov.get("noindex"))
    canon = abs_url(path) + (("?" + urlencode(canonical_params)) if canonical_params else "")
    ld = []
    if scope == "page" and ref == "home":
        ld += [organization_ld(s), website_ld(s)]
    if crumbs:
        ld.append(breadcrumb_ld(crumbs))
    ld += extra_ld or []
    return {
        "title": full_title, "description": desc, "canonical": canon, "image": img_url,
        "og_type": og_type, "robots": "index, follow, max-image-preview:large" if indexable else "noindex, follow",
        "jsonld": [json.dumps(x, ensure_ascii=False).replace("</", "<\\/") for x in ld],
        "published": published, "modified": modified, "site_name": site_name,
    }


def organization_ld(s):
    logo = abs_url(url_for("public.uploads", path=s["img_logo"])) if s.get("img_logo") else ""
    same_as = [u for u in (s.get("facebook_url"), s.get("youtube_url"), s.get("x_url")) if u]
    d = {"@context": "https://schema.org", "@type": "NGO", "name": s["site_name"], "alternateName": "DCAU",
         "url": site_url() + "/", "description": s["site_description"],
         "address": {"@type": "PostalAddress", "addressLocality": "Kampala", "addressCountry": "UG"},
         "email": s["contact_email"], "telephone": s["contact_phone"]}
    if logo:
        d["logo"] = logo
    if same_as:
        d["sameAs"] = same_as
    return d


def website_ld(s):
    return {"@context": "https://schema.org", "@type": "WebSite", "name": s["site_name"], "url": site_url() + "/",
            "potentialAction": {"@type": "SearchAction", "target": site_url() + "/search?q={search_term_string}",
                                "query-input": "required name=search_term_string"},
            "creator": {"@type": "Person", "name": DEVELOPER_NAME}}


def breadcrumb_ld(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": name, "item": abs_url(path)}
        for i, (name, path) in enumerate(crumbs)]}


def article_ld(n, path):
    s = dbm.all_settings()
    d = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": truncate(n["title"], 110),
        "datePublished": C.iso(n["published_at"]), "dateModified": C.iso(n["updated_at"]),
        "mainEntityOfPage": abs_url(path), "description": n["summary"] or C.excerpt(n["body"]),
        "author": {"@type": "Organization", "name": n.get("author") or s["site_name"]},
        "publisher": {"@type": "Organization", "name": s["site_name"]}}
    if n.get("cover"):
        d["image"] = [abs_url(url_for("public.uploads", path=n["cover"]))]
    return d


def event_ld(e, path):
    s = dbm.all_settings()
    d = {"@context": "https://schema.org", "@type": "Event", "name": e["title"],
        "startDate": C.iso(e["starts_at"]), "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {"@type": "Place", "name": e["location"] or s["address"],
                    "address": {"@type": "PostalAddress", "addressLocality": "Kampala", "addressCountry": "UG"}},
        "description": e["summary"] or C.excerpt(e["body"]), "url": abs_url(path),
        "organizer": {"@type": "Organization", "name": s["site_name"], "url": site_url() + "/"}}
    if e.get("ends_at"):
        d["endDate"] = C.iso(e["ends_at"])
    if e.get("cover"):
        d["image"] = [abs_url(url_for("public.uploads", path=e["cover"]))]
    return d


# --- sitemap / robots -------------------------------------------------------------
def sitemap_entries():
    out = []
    now = dbm.q("SELECT datetime('now') d", one=True)["d"]

    def lm(v):
        return (v or now)[:10]

    for key, (_label, path) in STATIC_PAGES.items():
        if key in ("search", "credits"):
            continue
        if dbm.q("SELECT 1 FROM seo_meta WHERE scope='page' AND ref=? AND noindex=1", (key,), one=True):
            continue
        out.append({"loc": path, "lastmod": now[:10], "images": []})
    spec = [("news", "/news/", "published_at", "updated_at", "cover"), ("events", "/events/", "starts_at", "updated_at", "cover"),
            ("announcements", "/announcements/", "published_at", "updated_at", ""), ("projects", "/projects/", "updated_at", "updated_at", "cover"),
            ("football", "/football/", "match_date", "updated_at", "cover"), ("pages", "/", "updated_at", "updated_at", "")]
    for table, prefix, _d, upd, cover in spec:
        for r in dbm.q(f"SELECT * FROM {table} WHERE {C.vis(table)}"):
            if dbm.q("SELECT 1 FROM seo_meta WHERE scope=? AND ref=? AND noindex=1", (table, str(r["id"])), one=True):
                continue
            imgs = [r[cover]] if cover and r[cover] else []
            out.append({"loc": prefix + r["slug"], "lastmod": lm(r[upd]), "images": imgs})
    gal = [r["file"] for r in C.gallery() if r["kind"] == "photo"][:200]
    for e in out:
        if e["loc"] == "/gallery":
            e["images"] = gal
    return out


def sitemap_xml():
    base = site_url()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">']
    from xml.sax.saxutils import escape as esc
    for e in sitemap_entries():
        lines.append(f"<url><loc>{esc(base + e['loc'])}</loc><lastmod>{e['lastmod']}</lastmod>")
        for img in e["images"]:
            lines.append(f"<image:image><image:loc>{esc(base + url_for('public.uploads', path=img))}</image:loc></image:image>")
        lines.append("</url>")
    lines.append("</urlset>")
    return "\n".join(lines)


def robots_txt():
    if dbm.get_setting("allow_indexing") != "1":
        return "User-agent: *\nDisallow: /\n"
    return ("User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\nDisallow: /search\n"
            "Disallow: /unsubscribe\nDisallow: /confirm\n\n"
            f"Sitemap: {site_url()}/sitemap.xml\n")
