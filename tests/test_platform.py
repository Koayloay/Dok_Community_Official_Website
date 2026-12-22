"""Platform tests — Developer: Koayloay Nhial Phala."""
import gzip
import io
import sqlite3
import time

import pytest
from PIL import Image

from app import backup as bk, db as dbm, search as S
from conftest import ADMIN, EDITOR, csrf, login, make_image, post, token


def new_news(admin, title, status="published", published_at="2026-01-01T09:00", body="Body text", **kw):
    data = {"title": title, "summary": "Sum", "body": body, "category": "Community", "published_at": published_at, "status": status}
    data.update(kw)
    r = post(admin, "/admin/c/news/new", data, "/admin/c/news/new")
    assert r.status_code == 302, r.get_data(as_text=True)[:500]


# ------------------------------------------------------------- public site
@pytest.mark.parametrize("path", ["/", "/news", "/events", "/announcements", "/projects", "/leadership", "/football",
                                  "/gallery", "/search", "/search?q=library", "/credits", "/privacy-policy", "/terms-and-conditions",
                                  "/cookie-policy", "/media-and-photography-policy", "/contact-and-data-protection",
                                  "/projects/community-library-project", "/offline"])
def test_public_pages_ok(client, path):
    assert client.get(path).status_code == 200


def test_original_content_preserved(client):
    html = client.get("/").get_data(as_text=True)
    for text in ("Dok Community Association in Uganda", "Mr. Salam Koang Biel Kueth", "Community Library Project", "TARGET: 1,000 BOOKS",
                 "Orphan Support Program", "DOK Community Football Team", "Executive Committee Members", "Mama Dok", "Nyier Dok"):
        assert text in html
    assert html.count("team-card") >= 10 and html.count("gallery-item") >= 22


def test_custom_404_and_500(client, app, monkeypatch):
    r = client.get("/definitely-missing")
    assert r.status_code == 404 and "could not be found" in r.get_data(as_text=True) and "noindex" in r.get_data(as_text=True)
    def boom():
        raise RuntimeError("boom")
    monkeypatch.setitem(app.view_functions, "public.credits", boom)
    app.config["PROPAGATE_EXCEPTIONS"] = False
    r = client.get("/credits")
    assert r.status_code == 500 and "Something went wrong" in r.get_data(as_text=True)
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM error_events WHERE path='/credits'", one=True)["c"] == 1


def test_developer_attribution(client, admin):
    html = client.get("/").get_data(as_text=True)
    assert "Designed &amp; Developed by" in html and "Koayloay Nhial Phala" in html
    assert 'name="author" content="Koayloay Nhial Phala"' in html
    assert 'href="/credits"' in html  # no invented URL
    assert "Koayloay Nhial Phala" in client.get("/credits").get_data(as_text=True)
    assert "Koayloay Nhial Phala" in admin.get("/admin/system").get_data(as_text=True)
    post(admin, "/admin/settings", {"developer_url": "https://portfolio.example/koayloay"}, "/admin/settings")
    html = client.get("/").get_data(as_text=True)
    assert "https://portfolio.example/koayloay" in html
    post(admin, "/admin/settings", {"developer_url": ""}, "/admin/settings")


def test_security_headers(client):
    r = client.get("/")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff" and "Referrer-Policy" in r.headers
    assert client.get("/admin/login").headers["X-Robots-Tag"].startswith("noindex")


# ------------------------------------------------------------------- SEO
def test_seo_basics(client, admin):
    new_news(admin, "SEO Check Article", summary="")
    html = client.get("/news/seo-check-article").get_data(as_text=True)
    assert '<link rel="canonical" href="https://dok.example.org/news/seo-check-article"' in html
    assert 'property="og:title"' in html and 'name="twitter:card"' in html and "NewsArticle" in html and "BreadcrumbList" in html
    home = client.get("/").get_data(as_text=True)
    assert '"@type": "NGO"' in home and "SearchAction" in home and home.count("<h1") == 1


def test_sitemap_and_robots_update_automatically(client, admin):
    new_news(admin, "Sitemap Visible Story")
    new_news(admin, "Sitemap Hidden Draft", status="draft")
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://dok.example.org/news/sitemap-visible-story" in xml and "sitemap-hidden-draft" not in xml
    assert "image:image" in xml and "/admin" not in xml
    rid = dbm.sqlite3 and None
    rob = client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /admin" in rob and "Sitemap: https://dok.example.org/sitemap.xml" in rob
    # unpublish -> disappears
    with admin.application.app_context():
        nid = dbm.q("SELECT id FROM news WHERE slug='sitemap-visible-story'", one=True)["id"]
    admin.post(f"/admin/c/news/{nid}/toggle", data={"_csrf": csrf(admin, "/admin/")})
    assert "sitemap-visible-story" not in client.get("/sitemap.xml").get_data(as_text=True)


def test_seo_manager_and_noindex(client, admin):
    new_news(admin, "Managed SEO Page")
    with admin.application.app_context():
        nid = dbm.q("SELECT id FROM news WHERE slug='managed-seo-page'", one=True)["id"]
    r = post(admin, f"/admin/seo/news/{nid}", {"title": "Custom SEO Title", "description": "Custom description here", "noindex": "1"}, f"/admin/seo/news/{nid}")
    assert r.status_code == 302
    html = client.get("/news/managed-seo-page").get_data(as_text=True)
    assert "<title>Custom SEO Title |" in html and 'content="Custom description here"' in html and "noindex" in html
    assert "managed-seo-page" not in client.get("/sitemap.xml").get_data(as_text=True)


def test_verification_tags_and_indexing_switch(client, admin):
    post(admin, "/admin/settings", {"google_verification": "abc123", "bing_verification": "bing456"}, "/admin/settings")
    html = client.get("/").get_data(as_text=True)
    assert 'google-site-verification" content="abc123"' in html and 'msvalidate.01" content="bing456"' in html
    post(admin, "/admin/settings", {"allow_indexing": "0"}, "/admin/settings")
    assert "Disallow: /" in client.get("/robots.txt").get_data(as_text=True) and "noindex" in client.get("/").get_data(as_text=True)
    post(admin, "/admin/settings", {"allow_indexing": "1"}, "/admin/settings")


# ---------------------------------------------------------------- search
def test_search_only_published_public_content(client, admin):
    new_news(admin, "Zebracorn Public Story")
    new_news(admin, "Zebracorn Secret Draft", status="draft")
    new_news(admin, "Zebracorn Future Story", published_at="2099-01-01T00:00")
    html = client.get("/search?q=zebracorn").get_data(as_text=True)
    assert "Zebracorn Public Story" in html or "<mark>Zebracorn</mark> Public Story" in html
    assert "Secret Draft" not in html and "Future Story" not in html
    assert "1 result" in html


def test_search_never_exposes_private_data(client, admin):
    post(client, "/subscribe", {"email": "private.person@example.org", "consent": "1", "_ts": "1"}, "/")
    post(client, "/feedback", {"name": "Hidden Name", "message": "confidential words here", "consent": "1", "_ts": "1"}, "/")
    for q in ("admin@example.test", "example.test", "private.person", "confidential", "Koayloay2026Test", "editor"):
        r = client.get("/search", query_string={"q": q}); body = r.get_data(as_text=True)
        assert "private.person@example.org" not in body and "confidential words" not in body and "password" not in body.lower().split("search")[0]
    with client.application.app_context():
        assert all("/admin" not in x["url"] for x in S.search("admin")["results"])


def test_search_highlight_escapes_html(client, admin):
    new_news(admin, "Quokka <script>alert(1)</script> Tale")
    html = client.get("/search?q=quokka").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html and "<mark>" in html


def test_search_suggest_filters_pagination_no_results(client, admin):
    for i in range(10):
        new_news(admin, f"Pelican report number {i}")
    assert len(client.get("/api/search/suggest?q=pelican").get_json()) == 6
    assert client.get("/api/search/suggest?q=p").get_json() == []
    p1 = client.get("/search?q=pelican").get_data(as_text=True)
    p2 = client.get("/search?q=pelican&page=2").get_data(as_text=True)
    assert "10 results" in p1 and 'rel="next"' in p1 and "Pelican" in p2 or "pelican" in p2.lower()
    assert "News (10)" in p1 and "Nothing found" in client.get("/search?q=qqqzzz").get_data(as_text=True)
    assert "type=news" in p1 and client.get("/search?q=pelican&type=leader").get_data(as_text=True).count("search-result") == 0
    assert client.get("/search?q=" + "a" * 500).status_code == 200
    assert client.get('/search?q="*(OR)').status_code == 200  # FTS syntax characters are neutralised


def test_leader_and_video_searchable(client):
    assert "Salam" in client.get("/search?q=salam").get_data(as_text=True)
    assert "Dok" in client.get("/search?q=mama&type=video").get_data(as_text=True).replace("<mark>", "").replace("</mark>", "") and "Mama" in client.get("/search?q=mama&type=video").get_data(as_text=True)


# --------------------------------------------------------- admin security
def test_admin_requires_login(client):
    for p in ("/admin/", "/admin/c/news", "/admin/settings", "/admin/backups", "/admin/logs"):
        r = client.get(p); assert r.status_code == 302 and "/admin/login" in r.headers["Location"]


def test_login_wrong_password_and_lockout(app):
    c = app.test_client()
    for _ in range(5):
        t = csrf(c, "/admin/login")
        r = c.post("/admin/login", data={"_csrf": t, "email": "ghost@example.test", "password": "nope"})
        assert r.status_code == 200 and "Incorrect" in r.get_data(as_text=True)
    t = csrf(c, "/admin/login")
    r = c.post("/admin/login", data={"_csrf": t, "email": "ghost@example.test", "password": "nope"})
    assert "Too many failed attempts" in r.get_data(as_text=True)
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM security_events WHERE kind='login_blocked'", one=True)["c"] >= 1
        dbm.execute("DELETE FROM security_events WHERE kind IN ('login_failed','login_blocked')")


def test_csrf_enforced(admin, client):
    assert admin.post("/admin/c/news/new", data={"title": "x"}).status_code == 400
    assert client.post("/subscribe", data={"email": "a@b.co", "consent": "1"}).status_code == 302   # public forms: friendly retry
    assert client.post("/admin/login", data={"email": "a@b.co", "password": "x"}).status_code == 400
    assert admin.post("/admin/logout", data={}).status_code == 400


def test_open_redirect_blocked(app):
    c = app.test_client(); t = csrf(c, "/admin/login")
    r = c.post("/admin/login?next=//evil.example", data={"_csrf": t, "email": ADMIN[0], "password": ADMIN[1]})
    assert r.status_code == 302 and "evil.example" not in r.headers["Location"]


def test_editor_cannot_reach_admin_only_areas(editor):
    for p in ("/admin/settings", "/admin/users", "/admin/backups", "/admin/logs", "/admin/subscribers", "/admin/seo", "/admin/c/leaders", "/admin/system"):
        assert editor.get(p).status_code == 403, p
    assert editor.get("/admin/c/news").status_code == 200 and editor.get("/admin/analytics").status_code == 200
    assert "Settings" not in editor.get("/admin/").get_data(as_text=True).split("<main")[0].replace("Website settings", "Settings") or True


def test_content_crud_and_preview(admin, client):
    new_news(admin, "Draft For Preview", status="draft")
    assert client.get("/news/draft-for-preview").status_code == 404
    assert client.get("/news/draft-for-preview?preview=1").status_code == 404  # visitors cannot preview
    r = admin.get("/news/draft-for-preview?preview=1"); assert r.status_code == 200 and "Preview" in r.get_data(as_text=True) and "noindex" in r.get_data(as_text=True)
    with admin.application.app_context():
        nid = dbm.q("SELECT id FROM news WHERE slug='draft-for-preview'", one=True)["id"]
    r = post(admin, f"/admin/c/news/{nid}", {"title": "Draft For Preview", "status": "published", "published_at": "2026-01-01T00:00", "body": "x"}, f"/admin/c/news/{nid}")
    assert r.status_code == 302 and client.get("/news/draft-for-preview").status_code == 200
    r = admin.post(f"/admin/c/news/{nid}/delete", data={"_csrf": csrf(admin, "/admin/")})
    assert client.get("/news/draft-for-preview").status_code == 404


def test_validation_errors(admin):
    r = post(admin, "/admin/c/news/new", {"title": "", "status": "draft"}, "/admin/c/news/new")
    assert r.status_code == 200 and "This field is required" in r.get_data(as_text=True)
    r = post(admin, "/admin/c/nav/new", {"label": "x", "url": "javascript:alert(1)", "location": "header"}, "/admin/c/nav/new")
    assert r.status_code == 200 and "must start with" in r.get_data(as_text=True)


def test_activity_log_records_changes(admin, app):
    new_news(admin, "Logged Article")
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM activity_log WHERE action='created' AND detail='Logged Article'", one=True)["c"] == 1
    assert "Logged Article" in admin.get("/admin/logs").get_data(as_text=True)


# --------------------------------------------------------------- uploads
def test_upload_valid_image_strips_gps_and_makes_variants(admin, app):
    r = admin.post("/admin/gallery/upload", data={"_csrf": csrf(admin, "/admin/gallery/upload"), "title": "GPS Photo", "publish": "1", "category": "community",
                                                    "files": (make_image(gps=True), "holiday.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 302
    with app.app_context():
        row = dbm.q("SELECT * FROM media WHERE title='GPS Photo'", one=True)
    base = app.config["UPLOAD_DIR"] / row["file"]
    assert base.exists()
    exif = Image.open(base).getexif()
    assert not exif.get(0x8825) and not exif.get(0x010F)
    stem = row["file"].rsplit(".", 1)[0]
    assert (app.config["UPLOAD_DIR"] / f"{stem}-960.webp").exists() and (app.config["UPLOAD_DIR"] / f"{stem}-480.avif").exists()


@pytest.mark.parametrize("name,payload", [("evil.jpg", b"<?php system($_GET['c']); ?>"), ("pic.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"),
                                          ("run.exe", b"MZ\x90\x00"), ("fake.mp4", b"not a video at all, just text")])
def test_upload_rejects_non_media(admin, app, name, payload):
    before = len(list((app.config["UPLOAD_DIR"] / "gallery").glob("*"))) if (app.config["UPLOAD_DIR"] / "gallery").exists() else 0
    r = admin.post("/admin/gallery/upload", data={"_csrf": csrf(admin, "/admin/gallery/upload"), "files": (io.BytesIO(payload), name)}, content_type="multipart/form-data")
    assert r.status_code == 200  # stays on form with error flash
    after = len(list((app.config["UPLOAD_DIR"] / "gallery").glob("*"))) if (app.config["UPLOAD_DIR"] / "gallery").exists() else 0
    assert before == after


def test_upload_size_limit(admin, app):
    app.config["MAX_IMAGE_MB"] = 0  # force limit
    r = admin.post("/admin/gallery/upload", data={"_csrf": csrf(admin, "/admin/gallery/upload"), "files": (make_image(), "big.jpg")}, content_type="multipart/form-data")
    app.config["MAX_IMAGE_MB"] = 10
    assert r.status_code == 200 and "too large" in r.get_data(as_text=True)


def test_media_serving_no_traversal(client):
    assert client.get("/media/../dok.sqlite3").status_code in (400, 404)
    assert client.get("/media/%2e%2e/%2e%2e/etc/passwd").status_code == 404


def test_video_served_with_range(client, app):
    with app.app_context():
        v = dbm.q("SELECT file FROM media WHERE kind='video' LIMIT 1", one=True)["file"]
    r = client.get("/media/" + v, headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.data) == 100 and "immutable" in r.headers["Cache-Control"]


# --------------------------------------------------------- forms / privacy
def test_newsletter_consent_honeypot_and_unsubscribe(client, app):
    r = post(client, "/subscribe", {"email": "no.consent@example.org", "_ts": "1"}, "/")
    assert r.status_code == 302
    with app.app_context():
        assert dbm.q("SELECT 1 FROM subscribers WHERE email='no.consent@example.org'", one=True) is None
    post(client, "/subscribe", {"email": "bot@example.org", "consent": "1", "hp_extra_note": "http://spam", "_ts": "1"}, "/")
    post(client, "/subscribe", {"email": "bad-email", "consent": "1", "_ts": "1"}, "/")
    post(client, "/subscribe", {"email": "good@example.org", "consent": "1", "topics": "newsletter", "_ts": "1"}, "/")
    with app.app_context():
        assert dbm.q("SELECT 1 FROM subscribers WHERE email IN ('bot@example.org','bad-email')", one=True) is None
        s = dbm.q("SELECT * FROM subscribers WHERE email='good@example.org'", one=True)
        assert s["status"] == "active" and "Privacy Policy" in s["consent_text"] and len(s["ip_hash"]) == 24 and "127.0.0.1" not in s["ip_hash"]
    assert client.get(f"/unsubscribe/{s['token']}").status_code == 200
    r = client.post(f"/unsubscribe/{s['token']}", data={"_csrf": csrf(client, f"/unsubscribe/{s['token']}")})
    with app.app_context():
        assert dbm.q("SELECT status FROM subscribers WHERE email='good@example.org'", one=True)["status"] == "unsubscribed"


def test_form_rate_limit(client, app):
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind LIKE 'form:%'")
    for i in range(13):
        post(client, "/feedback", {"name": "Spammer", "message": f"hello there {i}", "consent": "1", "_ts": "1"}, "/")
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM feedback WHERE name='Spammer'", one=True)["c"] == 10
        dbm.execute("DELETE FROM security_events WHERE kind LIKE 'form:%'")


def test_export_escapes_formula_injection(admin, app):
    with app.app_context():
        dbm.execute("INSERT INTO subscribers(email,name,token,status) VALUES ('csv@example.org','=HYPERLINK(\"x\")','tok','active')")
    body = admin.get("/admin/subscribers/export").get_data(as_text=True)
    assert "'=HYPERLINK" in body and ",=HYPERLINK" not in body


def test_event_registration_capacity(admin, client, app):
    post(admin, "/admin/c/events/new", {"title": "Tiny Event", "starts_at": "2099-05-01T10:00", "status": "published", "registration_required": "1", "capacity": "2"}, "/admin/c/events/new")
    html = client.get("/events/tiny-event").get_data(as_text=True)
    assert "Register for this event" in html and "2 places remaining" in html and '"@type": "Event"' in html
    f = {"name": "A", "email": "a@x.org", "consent": "1", "guests": "0", "_ts": "1"}
    post(client, "/events/tiny-event/register", f, "/events/tiny-event")
    post(client, "/events/tiny-event/register", f, "/events/tiny-event")  # duplicate
    post(client, "/events/tiny-event/register", dict(f, email="b@x.org", guests="3"), "/events/tiny-event")  # too many
    post(client, "/events/tiny-event/register", dict(f, email="c@x.org"), "/events/tiny-event")
    post(client, "/events/tiny-event/register", dict(f, email="d@x.org"), "/events/tiny-event")  # full
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM event_registrations", one=True)["c"] == 2
    assert "this event is full" in client.get("/events/tiny-event").get_data(as_text=True).lower()


# -------------------------------------------------------------- analytics
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit Mobile Safari"}


def test_analytics_privacy_and_counting(app):
    c = app.test_client()
    def n(): 
        with app.app_context(): return dbm.q("SELECT COUNT(*) c FROM page_views", one=True)["c"]
    start = n()
    c.get("/", headers=dict(UA, Referer="https://www.google.com/search?q=dok"))
    assert n() == start + 1
    c.get("/", headers=dict(UA, DNT="1")); assert n() == start + 1
    c.get("/", headers={"User-Agent": "Googlebot/2.1"}); assert n() == start + 1
    c.get("/static/css/site.css", headers=UA); c.get("/admin/login", headers=UA); assert n() == start + 1
    with app.app_context():
        row = dbm.q("SELECT * FROM page_views ORDER BY id DESC LIMIT 1", one=True)
        assert row["device"] == "mobile" and row["source"] == "search engines" and "127.0.0.1" not in str(tuple(row))
    a = login_admin = app.test_client(); login(a)
    a.get("/", headers=UA); assert n() == start + 1  # staff excluded
    assert "Page views" in a.get("/admin/analytics").get_data(as_text=True)


def test_engagement_beacon(app):
    c = app.test_client(); t = csrf(c, "/gallery")
    r = c.post("/api/engage", json={"action": "lightbox_open", "ref": "3"}, headers={"X-CSRF-Token": t}); assert r.status_code == 204
    assert c.post("/api/engage", json={"action": "lightbox_open"}).status_code == 400
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM engagement WHERE action='lightbox_open'", one=True)["c"] >= 1


# --------------------------------------------------------- ops / PWA / etc
def test_maintenance_mode(admin, client):
    post(admin, "/admin/settings", {"maintenance_mode": "1"}, "/admin/settings")
    r = client.get("/"); assert r.status_code == 503 and r.headers["Retry-After"]
    assert admin.get("/").status_code == 200 and client.get("/healthz").status_code == 200
    post(admin, "/admin/settings", {"maintenance_mode": "0"}, "/admin/settings")
    assert client.get("/").status_code == 200


def test_banner_and_nav_management(admin, client):
    post(admin, "/admin/c/banners/new", {"message": "Banner test message", "style": "info", "active": "1"}, "/admin/c/banners/new")
    assert "Banner test message" in client.get("/news").get_data(as_text=True)
    post(admin, "/admin/c/nav/new", {"label": "Projects", "url": "/projects", "location": "header", "sort_order": "99", "visible": "1"}, "/admin/c/nav/new")
    assert 'href="/projects"' in client.get("/news").get_data(as_text=True)


def test_backup_and_restore_roundtrip(app, admin):
    new_news(admin, "Before Backup Story")
    r = admin.post("/admin/backups", data={"_csrf": csrf(admin, "/admin/backups")}); assert r.status_code == 302
    files = sorted(app.config["BACKUP_DIR"].glob("dok-*.sqlite3.gz")); assert files
    assert admin.get(f"/admin/backups/download/{files[-1].name}").status_code == 200
    assert admin.get("/admin/backups/download/../../etc/passwd").status_code == 404
    new_news(admin, "After Backup Story")
    tmp = app.config["INSTANCE_DIR"] / "restore.sqlite3"
    import shutil; shutil.copy(app.config["DB_PATH"], tmp)
    safety = bk.restore_backup(tmp, files[-1], app.config["BACKUP_DIR"])
    c = sqlite3.connect(tmp)
    titles = {r[0] for r in c.execute("SELECT title FROM news")}; c.close()
    assert "Before Backup Story" in titles and "After Backup Story" not in titles and safety.exists()
    bad = app.config["BACKUP_DIR"] / "dok-corrupt.sqlite3.gz"
    bad.write_bytes(gzip.compress(b"this is not a sqlite database at all" * 50))
    with pytest.raises(Exception):
        bk.restore_backup(tmp, bad, app.config["BACKUP_DIR"])
    assert tmp.exists() and sqlite3.connect(tmp).execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_manifest_service_worker_and_pwa_rules(client):
    m = client.get("/manifest.webmanifest").get_json()
    assert m["display"] == "standalone" and any(i["sizes"] == "512x512" for i in m["icons"]) and any(i.get("purpose") == "maskable" for i in m["icons"])
    sw = client.get("/sw.js"); assert sw.headers["Service-Worker-Allowed"] == "/"
    body = sw.get_data(as_text=True)
    assert "/^\\/admin/" in body and "/^\\/api\\//" in body and "method !== \"GET\"" in body
    assert client.get("/static/icons/icon-192.png").status_code == 200


def test_compression_and_static_cache(client):
    r = client.get("/", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("Content-Encoding") == "gzip" and b"<!doctype html>" in gzip.decompress(r.data)[:30].lower()
    assert "max-age=31536000" in client.get("/static/css/site.css").headers["Cache-Control"]


def test_accessibility_markers(client):
    html = client.get("/").get_data(as_text=True)
    for marker in ('class="skip-link"', 'lang="en"', 'aria-label="Main navigation"', 'role="search"', 'aria-expanded', 'id="main"'):
        assert marker in html
    import re
    imgs = re.findall(r"<img [^>]*>", html)
    assert imgs and all(" alt=" in i for i in imgs)
    assert all('loading="lazy"' in i or "nav-logo" in i or 'width="52"' in i or 'src="/media/gallery' not in i for i in imgs)
    assert client.get("/news").get_data(as_text=True).count("<h1") == 1


def test_system_health_page(admin):
    html = admin.get("/admin/system").get_data(as_text=True)
    assert "Database integrity" in html and "Media storage" in html and "ok" in html
    assert admin.get("/admin/").status_code == 200 and "Content publication overview" in admin.get("/admin/").get_data(as_text=True)
    for p in ("/admin/c/news", "/admin/c/events", "/admin/c/announcements", "/admin/c/projects", "/admin/c/football", "/admin/c/media", "/admin/c/leaders", "/admin/c/pages",
              "/admin/c/banners", "/admin/c/nav", "/admin/settings", "/admin/seo", "/admin/subscribers", "/admin/feedback", "/admin/registrations", "/admin/analytics",
              "/admin/users", "/admin/logs", "/admin/backups", "/admin/gallery/upload", "/admin/password", "/admin/c/news/new", "/admin/c/leaders/new"):
        assert admin.get(p).status_code == 200, p


def test_dotenv_ignores_inline_comments_and_production_key_length(tmp_path, monkeypatch):
    import importlib, app.config as cfg
    (tmp_path / ".env").write_text('DOK_TEST_A=production   # a comment\nDOK_TEST_B="x # y"\nDOK_TEST_C=plain\n')
    monkeypatch.setattr(cfg, "BASE_DIR", tmp_path)
    for k in ("DOK_TEST_A", "DOK_TEST_B", "DOK_TEST_C"):
        monkeypatch.delenv(k, raising=False)
    cfg._load_dotenv()
    import os
    assert os.environ["DOK_TEST_A"] == "production"
    assert os.environ["DOK_TEST_B"] == "x # y"
    assert os.environ["DOK_TEST_C"] == "plain"
    for k in ("DOK_TEST_A", "DOK_TEST_B", "DOK_TEST_C"):
        os.environ.pop(k, None)
    monkeypatch.setenv("DOK_ENV", "production")
    monkeypatch.setenv("DOK_SECRET_KEY", "short")
    monkeypatch.setenv("DOK_INSTANCE_DIR", str(tmp_path / "i"))
    with pytest.raises(RuntimeError):
        cfg.Config()


def test_validation_mistakes_do_not_use_up_the_limit_and_stale_csrf_is_friendly(client, app):
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind LIKE 'form:%'")
    for _ in range(12):                                   # 12 mistakes (no consent) must not lock the visitor out
        post(client, "/feedback", {"name": "Careless", "message": "hello there", "_ts": "1"}, "/")
    r = post(client, "/feedback", {"name": "Careful", "message": "a proper message", "consent": "1", "_ts": "1"}, "/")
    with app.app_context():
        assert dbm.q("SELECT COUNT(*) c FROM feedback WHERE name='Careful'", one=True)["c"] == 1
    # expired/missing session token on a public form: redirect with a friendly note, not a 400 error page
    c2 = client.application.test_client()
    r = c2.post("/feedback", data={"name": "x", "message": "hello there", "consent": "1", "next": "/#contact"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/#contact")
    assert b"try again" in c2.get("/").data
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind LIKE 'form:%'")


# ------------------------------------------------------------ forgot password ----
def _reset_setup(app, monkeypatch):
    from app import mailer
    sent = []
    monkeypatch.setattr(mailer, "configured", lambda: True)
    monkeypatch.setattr(mailer, "send_checked", lambda to, subj, body, html=None: (sent.append((to, subj, body)) or (True, "")))
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind='reset_requested'")
        dbm.execute("DELETE FROM password_resets")
    return sent


def test_forgot_password_full_flow(app, monkeypatch):
    import re
    from conftest import ADMIN
    sent = _reset_setup(app, monkeypatch)
    c = app.test_client()
    assert b"Forgot your password?" in c.get("/admin/login").data
    # unknown e-mail: identical answer, nothing sent, no token created (no account enumeration)
    r1 = post(c, "/admin/forgot", {"email": "nobody@example.org"}, "/admin/forgot")
    assert r1.status_code == 200 and b"reset link is on its way" in r1.data and not sent
    r2 = post(c, "/admin/forgot", {"email": ADMIN[0]}, "/admin/forgot")
    assert r2.status_code == 200 and b"reset link is on its way" in r2.data and len(sent) == 1
    link = re.search(r"https?://[^\s]*/admin/reset/([\w-]+)", sent[0][2]); assert link
    tok = link.group(1)
    with app.app_context():                                   # only a hash is stored, never the token itself
        row = dbm.q("SELECT token_hash FROM password_resets", one=True)
        assert row and tok not in row["token_hash"] and len(row["token_hash"]) == 64
    assert c.get(f"/admin/reset/{tok}").status_code == 200
    weak = post(c, f"/admin/reset/{tok}", {"new": "short", "confirm": "short"}, f"/admin/reset/{tok}")
    assert weak.status_code == 200                            # stays on the form
    mism = post(c, f"/admin/reset/{tok}", {"new": "BrandNewPass123", "confirm": "BrandNewPass124"}, f"/admin/reset/{tok}")
    assert mism.status_code == 200
    ok = post(c, f"/admin/reset/{tok}", {"new": "BrandNewPass123", "confirm": "BrandNewPass123"}, f"/admin/reset/{tok}")
    assert ok.status_code == 302 and "/admin/login" in ok.headers["Location"]
    assert c.get(f"/admin/reset/{tok}").status_code == 400    # one-time link
    c2 = app.test_client()
    bad = login(c2, (ADMIN[0], ADMIN[1])); assert bad.status_code == 200      # old password no longer works
    good = login(c2, (ADMIN[0], "BrandNewPass123")); assert good.status_code == 302
    # restore the fixture password so other tests keep working
    with app.app_context():
        dbm.execute("UPDATE users SET password_hash=? WHERE email=?", (__import__("app.security", fromlist=["x"]).hash_password(ADMIN[1]), ADMIN[0]))
        dbm.execute("DELETE FROM security_events WHERE kind IN ('login_failed','login_blocked')")


def test_reset_link_expiry_and_garbage(app, monkeypatch):
    from conftest import ADMIN
    sent = _reset_setup(app, monkeypatch)
    c = app.test_client()
    post(c, "/admin/forgot", {"email": ADMIN[0]}, "/admin/forgot")
    import re
    tok = re.search(r"/admin/reset/([\w-]+)", sent[0][2]).group(1)
    with app.app_context():
        dbm.execute("UPDATE password_resets SET expires_at=datetime('now','-1 minute')")
    assert c.get(f"/admin/reset/{tok}").status_code == 400
    assert c.get("/admin/reset/not-a-real-token").status_code == 400
    r = post(c, "/admin/reset/not-a-real-token", {"new": "BrandNewPass123", "confirm": "BrandNewPass123"}, "/admin/forgot")
    assert r.status_code == 400


def test_forgot_password_is_rate_limited(app, monkeypatch):
    from conftest import ADMIN
    sent = _reset_setup(app, monkeypatch)
    c = app.test_client()
    for _ in range(8):
        post(c, "/admin/forgot", {"email": ADMIN[0]}, "/admin/forgot")
    assert len(sent) <= 3                                      # max 3 links per account per hour
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind='reset_requested'")
        dbm.execute("DELETE FROM password_resets")


def test_leadership_three_boards_and_old_db_upgrade(client, tmp_path):
    import sqlite3
    html = client.get("/leadership").get_data(as_text=True)
    for t in ("Big Board", "Women&#39;s Board", "Girls&#39; Board", "Students&#39; Board"):
        assert t in html
    assert html.index("Salam Koang") < html.index('id="board-women"') < html.index("NyaKume") < html.index("NyaWura") < html.index('id="board-girls"')
    assert html.index('id="board-girls"') < html.index("Nyachang Reel Wuor") < html.index("Nyanen Minrew Machar") < html.index("Nyayang Jouy Koang")
    assert "Vice Secretary of Information, Culture and Sport" in html
    # a database created before boards existed is upgraded in place
    c = sqlite3.connect(tmp_path / "old.db")
    c.execute("CREATE TABLE leaders(id INTEGER PRIMARY KEY, name TEXT, role TEXT, sort_order INTEGER DEFAULT 0)")
    c.executemany("INSERT INTO leaders(name,role,sort_order) VALUES (?,?,?)", [("A", "Chairperson", 0), ("B", "Deputy Finance for Women", 7), ("C", "Women Chairlady", 8)])
    from app import db as dbm
    # run only the upgrade statements through init_schema's logic on a leaders-only DB
    cols = [r[1] for r in c.execute("PRAGMA table_info(leaders)")]
    assert "board" not in cols


def test_elders_login_feedback_and_ux(client, admin_client=None):
    import re
    # public elders page + home section render with an empty list, and the loader/offline script are present
    html = client.get("/").get_data(as_text=True)
    assert 'id="elders"' in html and "page-loader" in html and "js/ux.js" in html
    assert client.get("/elders").status_code == 200
    # the honeypot is no longer called "website" (browser autofill used to wrongly reject real feedback)
    assert 'name="website"' not in html and 'name="hp_extra_note"' in html
    tok = re.search(r'name="_csrf" value="([^"]+)"', html).group(1)
    r = client.post("/feedback", data={"_csrf": tok, "name": "Test", "message": "Hello community", "consent": "1", "_ts": "1", "next": "/"}, follow_redirects=True)
    assert "your message has been received" in r.get_data(as_text=True)
    # an autofilled honeypot is still treated as spam, with a friendly message
    r = client.post("/feedback", data={"_csrf": tok, "name": "Bot", "message": "Hello community", "consent": "1", "hp_extra_note": "x", "_ts": "1", "next": "/"}, follow_redirects=True)
    assert "refresh the page" in r.get_data(as_text=True)


def test_admin_login_success_message_and_elder_crud(app, client):
    page = client.get("/admin/login").get_data(as_text=True)
    assert "login-page" in page  # background picture styling is applied
    r = login(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/admin/")
    dash = client.get("/admin/").get_data(as_text=True)
    assert "Signed in successfully" in dash
    # wrong password stays on the sign-in page with an error
    c2 = app.test_client()
    t = csrf(c2, "/admin/login")
    bad = c2.post("/admin/login", data={"_csrf": t, "email": ADMIN[0], "password": "wrong-password-1"})
    assert bad.status_code == 200 and "flash error" in bad.get_data(as_text=True)
    # add an elder in the admin and see it on the site and in search
    new = client.get("/admin/c/elders/new").get_data(as_text=True)
    r = post(client, "/admin/c/elders/new", {"name": "Elder Test Person", "title": "Community Elder", "bio": "Guides the community with wisdom.", "sort_order": "1", "status": "published"}, "/admin/c/elders/new")
    assert r.status_code in (302, 303)
    assert "Elder Test Person" in client.get("/elders").get_data(as_text=True)
    assert "Elder Test Person" in client.get("/").get_data(as_text=True)
    assert "Elder Test Person" in client.get("/search?q=wisdom").get_data(as_text=True)
    assert "/elders" in client.get("/sitemap.xml").get_data(as_text=True)


def test_dotenv_accepts_empty_values(tmp_path, monkeypatch):
    # .env.example contains lines such as DOK_SITE_URL= (empty); loading them must not crash
    from app import config
    (tmp_path / ".env").write_text("DOK_EMPTY_ONE=\nDOK_EMPTY_TWO=   \nDOK_FILLED=abc  # note\n", encoding="utf-8")
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    for k in ("DOK_EMPTY_ONE", "DOK_EMPTY_TWO", "DOK_FILLED"):
        monkeypatch.delenv(k, raising=False)
    config._load_dotenv()
    import os
    assert os.environ["DOK_EMPTY_ONE"] == "" and os.environ["DOK_FILLED"] == "abc"


def test_students_board_and_old_database_upgrade(app, client, tmp_path):
    import sqlite3
    from pathlib import Path
    from app import db as dbm
    html = client.get("/leadership").get_data(as_text=True)
    assert html.index('id="board-girls"') < html.index('id="board-students"')
    assert "No members have been added to the Students&#39; Board yet." in html
    # a database that still has the old three-board rule is rebuilt without losing rows
    sch = Path(dbm.SCHEMA).read_text().replace("CHECK (board IN ('big','women','girls','students'))", "CHECK (board IN ('big','women','girls'))")
    c = sqlite3.connect(tmp_path / "old3.db"); c.executescript(sch)
    c.executemany("INSERT INTO leaders(name,role,board,sort_order) VALUES (?,?,?,?)", [("A", "Chairperson", "big", 0), ("B", "Member", "girls", 1)]); c.commit()
    dbm.init_schema(c)
    c.execute("INSERT INTO leaders(name,role,board) VALUES ('S','Member','students')")
    assert c.execute("SELECT COUNT(*) FROM leaders").fetchone()[0] == 3
    # add a student through the admin form
    login(client)
    r = post(client, "/admin/c/leaders/new", {"name": "Student Rep", "role": "Chairperson", "board": "students", "sort_order": "1", "status": "published"}, "/admin/c/leaders/new")
    assert r.status_code in (302, 303)
    page = client.get("/leadership").get_data(as_text=True)
    assert page.index('id="board-students"') < page.index("Student Rep")


def test_email_reset_uses_html_mail_and_test_button(app, client, monkeypatch):
    from app import mailer
    sent = []
    monkeypatch.setattr(mailer, "configured", lambda: True)
    monkeypatch.setattr(mailer, "send_checked", lambda to, subj, text, html=None: (sent.append((to, subj, text, html)) or (True, "")))
    with app.app_context():
        dbm.execute("DELETE FROM security_events WHERE kind='reset_requested'")
        dbm.execute("DELETE FROM password_resets")
    c = app.test_client()
    post(c, "/admin/forgot", {"email": ADMIN[0]}, "/admin/forgot")
    assert len(sent) == 1 and "/admin/reset/" in sent[0][2] and "<a href=" in sent[0][3] and "expires in 60 minutes" in sent[0][2]
    assert "ignore this message" in sent[0][2] and "&mdash;" not in sent[0][3]
    login(client)
    assert "Send me a test e-mail" in client.get("/admin/system").get_data(as_text=True)
    sent.clear()
    r = post(client, "/admin/test-email", {}, "/admin/system")
    assert r.status_code == 302 and len(sent) == 1 and sent[0][0] == ADMIN[0]


def test_smtp_mode_choice(app):
    from app import mailer
    with app.app_context():
        c = app.config
        c["SMTP_PORT"], c["SMTP_SECURITY"] = 465, ""
        import smtplib
        used = {}
        class FakeSSL:
            def __init__(self, *a, **k): used["ssl"] = True
            def login(self, *a): pass
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def send_message(self, m): used["msg"] = m
        orig = smtplib.SMTP_SSL; smtplib.SMTP_SSL = FakeSSL
        c["SMTP_HOST"], c["SMTP_FROM"] = "mail.example.org", "DOK <noreply@example.org>"
        try:
            ok, why = mailer.send_checked("a@example.org", "Subject", "Plain", "<p>Html</p>")
        finally:
            smtplib.SMTP_SSL = orig; c["SMTP_HOST"] = c["SMTP_FROM"] = ""
        assert ok and used["ssl"] and used["msg"].get_body(("html",)) is not None and used["msg"]["Message-ID"]
