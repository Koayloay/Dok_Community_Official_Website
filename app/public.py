"""Public website routes."""
import re
import secrets
from math import ceil

from flask import (Blueprint, Response, abort, current_app, flash, g, jsonify, redirect,
                render_template, request, send_from_directory, url_for)

from . import content as C
from . import db as dbm
from . import mailer, search as S
from . import security, seo
from .config import DEVELOPER_NAME

bp = Blueprint("public", __name__)
PER_PAGE = 9
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")


def _page_no():
    try:
        return max(1, int(request.args.get("page", 1)))
    except ValueError:
        return 1


def _pager(total, per=PER_PAGE):
    pages = max(1, ceil(total / per))
    cur = min(_page_no(), pages)
    return {"page": cur, "pages": pages, "total": total, "per": per, "offset": (cur - 1) * per}


def _preview(table, slug):
    """Logged-in staff may preview drafts with ?preview=1 (never indexed or counted)."""
    if g.user and request.args.get("preview") == "1":
        g.no_track = True
        r = dbm.q(f"SELECT * FROM {table} WHERE slug=?", (slug,), one=True)
        return dict(r) if r else None
    return None


def _item(table, slug):
    r = _preview(table, slug)
    if r:
        return r, True
    r = dbm.q(f"SELECT * FROM {table} WHERE slug=? AND {C.vis(table)}", (slug,), one=True)
    if not r:
        abort(404)
    return dict(r), False


def _crumbs(*pairs):
    return [("Home", "/")] + list(pairs)


def render(template, scope, ref, title, desc, path, crumbs=None, **kw):
    meta_kw = {k: kw.pop(k) for k in ("image", "og_type", "extra_ld", "noindex", "published", "modified", "canonical_params") if k in kw}
    meta = seo.build_meta(scope, ref, title, desc, path, crumbs=crumbs, **meta_kw)
    return render_template(template, meta=meta, crumbs=crumbs, **kw)


def _seo_default(key):
    t, d = seo.DEFAULTS[key]
    return t, d


# ---------------------------------------------------------------- home ------
@bp.route("/")
def home():
    g.page_kind = "home"
    s = dbm.all_settings()
    ctx = dict(
        projects=C.projects(), leaders=C.leaders(), boards=C.leadership_boards(), elders=C.elders(), gallery_items=C.gallery(), news=C.news_list(3),
        featured_news=C.news_list(3, featured=True), events=C.events_upcoming(3), announcements=C.announcements_active(3),
        football_updates=C.football_updates(3), pitch=C.pitch_photos(), gallery_categories=C.GALLERY_CATEGORIES,
    )
    t, d = _seo_default("home")
    return render("home.html", "page", "home", t, s["site_description"], "/", **ctx)


# ---------------------------------------------------------------- news ------
@bp.route("/news")
def news_index():
    g.page_kind = "section"
    cat = request.args.get("category", "")
    p = _pager(C.news_count(cat or None))
    items = C.news_list(p["per"], p["offset"], cat or None)
    t, d = _seo_default("news")
    params = {"page": p["page"]} if p["page"] > 1 else None
    return render("news_index.html", "page", "news", t, d, "/news", crumbs=_crumbs(("News", "/news")),
                items=items, pager=p, category=cat, categories=C.news_categories(), canonical_params=params,
                noindex=bool(cat))


@bp.route("/news/<slug>")
def news_detail(slug):
    n, preview = _item("news", slug)
    if not preview:
        g.page_kind, g.page_ref = "news", n["id"]
    path = f"/news/{n['slug']}"
    img = n["cover"]
    return render("news_detail.html", "news", n["id"], n["title"], n["summary"] or C.excerpt(n["body"]), path,
                crumbs=_crumbs(("News", "/news"), (n["title"], path)), image=img, og_type="article",
                extra_ld=[seo.article_ld(n, path)], item=n, related=C.related("news", n), preview=preview,
                noindex=preview, published=C.iso(n["published_at"]), modified=C.iso(n["updated_at"]),
                share_url=seo.abs_url(path))


# -------------------------------------------------------------- events ------
@bp.route("/events")
def events_index():
    g.page_kind = "section"
    p = _pager(C.events_past_count())
    t, d = _seo_default("events")
    return render("events_index.html", "page", "events", t, d, "/events", crumbs=_crumbs(("Events", "/events")),
                upcoming=C.events_upcoming(50), past=C.events_past(p["per"], p["offset"]), pager=p,
                canonical_params={"page": p["page"]} if p["page"] > 1 else None)


@bp.route("/events/<slug>")
def event_detail(slug):
    e, preview = _item("events", slug)
    if not preview:
        g.page_kind, g.page_ref = "event", e["id"]
    path = f"/events/{e['slug']}"
    taken = dbm.q("SELECT COALESCE(SUM(1+guests),0) c FROM event_registrations WHERE event_id=?", (e["id"],), one=True)["c"]
    full = bool(e["capacity"]) and taken >= e["capacity"]
    ends = e["ends_at"] or e["starts_at"]
    past = (C.parse_dt(ends) or C.parse_dt(e["starts_at"])).date() < __import__("datetime").date.today()
    return render("event_detail.html", "events", e["id"], e["title"], e["summary"] or C.excerpt(e["body"]), path,
                crumbs=_crumbs(("Events", "/events"), (e["title"], path)), image=e["cover"],
                extra_ld=[seo.event_ld(e, path)], item=e, related=C.related("events", e), preview=preview,
                noindex=preview, full=full, past=past, spots=(e["capacity"] - taken) if e["capacity"] else None,
                share_url=seo.abs_url(path))


@bp.route("/events/<slug>/register", methods=["POST"])
def event_register(slug):
    e, _ = _item("events", slug)
    back = url_for("public.event_detail", slug=slug) + "#register"
    err = security.spam_check(request.form, "register")
    f = request.form
    name, email = f.get("name", "").strip()[:120], f.get("email", "").strip().lower()[:254]
    if err:
        flash(err, "error")
    elif not e["registration_required"]:
        flash("Registration is not required for this event.", "error")
    elif not name or not EMAIL_RE.match(email):
        flash("Please enter your name and a valid e-mail address.", "error")
    elif not f.get("consent"):
        flash("Please tick the consent box so we can store your registration.", "error")
    else:
        try:
            guests = max(0, min(10, int(f.get("guests") or 0)))
        except ValueError:
            guests = 0
        taken = dbm.q("SELECT COALESCE(SUM(1+guests),0) c FROM event_registrations WHERE event_id=?", (e["id"],), one=True)["c"]
        if e["capacity"] and taken + 1 + guests > e["capacity"]:
            flash("Sorry, there are not enough places left for this event.", "error")
        else:
            try:
                dbm.execute("INSERT INTO event_registrations(event_id,name,email,phone,guests,notes,ip_hash) VALUES (?,?,?,?,?,?,?)",
                            (e["id"], name, email, f.get("phone", "").strip()[:40], guests, f.get("notes", "").strip()[:500], security.ip_hash()))
                security.count_submission("register")
                flash("Thank you — you are registered. We look forward to seeing you!", "success")
            except Exception:
                flash("This e-mail address is already registered for this event.", "error")
    return redirect(back)


# ------------------------------------------------------- announcements ------
@bp.route("/announcements")
def announcements_index():
    g.page_kind = "section"
    p = _pager(C.announcements_count())
    t, d = _seo_default("announcements")
    return render("announcements_index.html", "page", "announcements", t, d, "/announcements",
                crumbs=_crumbs(("Announcements", "/announcements")), items=C.announcements_all(p["per"], p["offset"]), pager=p)


@bp.route("/announcements/<slug>")
def announcement_detail(slug):
    a, preview = _item("announcements", slug)
    path = f"/announcements/{a['slug']}"
    return render("announcement_detail.html", "announcements", a["id"], a["title"], C.excerpt(a["body"]), path,
                crumbs=_crumbs(("Announcements", "/announcements"), (a["title"], path)), item=a, preview=preview, noindex=preview,
                share_url=seo.abs_url(path))


# ------------------------------------------------------------ projects ------
@bp.route("/projects")
def projects_index():
    g.page_kind = "section"
    t, d = _seo_default("projects")
    return render("projects_index.html", "page", "projects", t, d, "/projects", crumbs=_crumbs(("Projects", "/projects")),
                projects=C.projects())


@bp.route("/projects/<slug>")
def project_detail(slug):
    pr, preview = _item("projects", slug)
    path = f"/projects/{pr['slug']}"
    return render("project_detail.html", "projects", pr["id"], pr["title"], pr["summary"], path,
                crumbs=_crumbs(("Projects", "/projects"), (pr["title"], path)), image=pr["cover"], item=pr,
                preview=preview, noindex=preview, others=[p for p in C.projects() if p["id"] != pr["id"]][:3])


# ----------------------------------------------------------- elders ------
@bp.route("/elders")
def elders_page():
    g.page_kind = "section"
    t, d = _seo_default("elders")
    return render("elders_page.html", "page", "elders", t, d, "/elders",
                crumbs=_crumbs(("Community Elders", "/elders")), elders=C.elders())


# ----------------------------------------------------------- leadership ------
@bp.route("/leadership")
def leadership():
    g.page_kind = "section"
    t, d = _seo_default("leadership")
    return render("leadership_page.html", "page", "leadership", t, d, "/leadership",
                crumbs=_crumbs(("Leadership", "/leadership")), leaders=C.leaders(), boards=C.leadership_boards())


# ------------------------------------------------------------- football ------
@bp.route("/football")
def football():
    g.page_kind = "section"
    p = _pager(C.football_count(), 9)
    t, d = _seo_default("football")
    return render("football_page.html", "page", "football", t, d, "/football", crumbs=_crumbs(("Football", "/football")),
                updates=C.football_updates(p["per"], p["offset"]), pitch=C.pitch_photos(), pager=p)


@bp.route("/football/<slug>")
def football_detail(slug):
    f, preview = _item("football", slug)
    path = f"/football/{f['slug']}"
    return render("football_detail.html", "football", f["id"], f["title"], f["summary"] or C.excerpt(f["body"]), path,
                crumbs=_crumbs(("Football", "/football"), (f["title"], path)), image=f["cover"], item=f,
                preview=preview, noindex=preview, share_url=seo.abs_url(path))


# -------------------------------------------------------------- gallery ------
@bp.route("/gallery")
def gallery():
    g.page_kind = "gallery"
    t, d = _seo_default("gallery")
    items = C.gallery()
    return render("gallery_page.html", "page", "gallery", t, d, "/gallery", crumbs=_crumbs(("Gallery", "/gallery")),
                gallery_items=items, gallery_categories=C.GALLERY_CATEGORIES)


# --------------------------------------------------------------- search ------
@bp.route("/search")
def search_page():
    g.no_track = False
    g.page_kind = "search"
    qs = request.args.get("q", "").strip()[:100]
    kind = request.args.get("type", "")
    page = _page_no()
    res = S.search(qs, kind, page) if qs else {"results": [], "total": 0, "counts": {}, "terms": []}
    pages = max(1, ceil(res["total"] / S.PAGE_SIZE))
    t = f"Search results for “{qs}”" if qs else "Search"
    return render("search.html", "page", "search", t, "Search news, events, projects, leadership and media.", "/search",
                crumbs=_crumbs(("Search", "/search")), q=qs, kind=kind, res=res, kinds=S.KINDS,
                pager={"page": min(page, pages), "pages": pages, "total": res["total"]}, noindex=True,
                suggestions=[p for p in C.projects()[:3]])


# ------------------------------------------------ forms (newsletter etc.) ------
def _back(default="/"):
    return security.safe_next(request.form.get("next")) or default


@bp.route("/subscribe", methods=["POST"])
def subscribe():
    back = _back("/#newsletter")
    f = request.form
    err = security.spam_check(f, "subscribe", per_hour=10)
    email = f.get("email", "").strip().lower()[:254]
    topics = [t for t in f.getlist("topics") if t in ("newsletter", "announcements")] or ["newsletter"]
    if err:
        flash(err, "error")
    elif not EMAIL_RE.match(email):
        flash("Please enter a valid e-mail address.", "error")
    elif not f.get("consent"):
        flash("Please tick the consent box to subscribe.", "error")
    else:
        existing = dbm.q("SELECT * FROM subscribers WHERE email=?", (email,), one=True)
        token = secrets.token_urlsafe(24)
        needs_confirm = mailer.configured()
        status = "pending" if needs_confirm else "active"
        consent = "Agreed to receive: " + ", ".join(topics) + " (Privacy Policy accepted)"
        if existing and existing["status"] == "active":
            flash("You are already subscribed. Thank you!", "success")
            return redirect(back)
        if existing:
            dbm.execute("UPDATE subscribers SET status=?, topics=?, token=?, consent_text=?, consent_at=datetime('now'), unsubscribed_at=NULL WHERE id=?",
                        (status, ",".join(topics), token, consent, existing["id"]))
        else:
            dbm.execute("INSERT INTO subscribers(email,name,topics,status,token,consent_text,ip_hash) VALUES (?,?,?,?,?,?,?)",
                        (email, f.get("name", "").strip()[:120], ",".join(topics), status, token, consent, security.ip_hash()))
        security.count_submission("subscribe")
        if needs_confirm:
            link = seo.abs_url(url_for("public.confirm", token=token))
            mailer.send(email, "Please confirm your subscription",
                        f"Hello,\n\nPlease confirm your subscription to Dok Community Association updates:\n{link}\n\n"
                        "If you did not request this, ignore this message.")
            flash("Almost done — please check your e-mail and confirm your subscription.", "success")
        else:
            flash("Thank you for subscribing to community updates!", "success")
    return redirect(back)


@bp.route("/confirm/<token>")
def confirm(token):
    r = dbm.q("SELECT id FROM subscribers WHERE token=?", (token,), one=True)
    g.no_track = True
    if r:
        dbm.execute("UPDATE subscribers SET status='active', confirmed_at=datetime('now') WHERE id=?", (r["id"],))
    return render_template("message.html", meta=_msg_meta("Subscription"), heading="Subscription confirmed" if r else "Link not valid",
                        message="Thank you — you will now receive community updates." if r else "This confirmation link is invalid or has expired.")


@bp.route("/unsubscribe/<token>", methods=["GET", "POST"])
def unsubscribe(token):
    r = dbm.q("SELECT id FROM subscribers WHERE token=?", (token,), one=True)
    if not r:
        abort(404)
    if request.method == "POST":
        dbm.execute("UPDATE subscribers SET status='unsubscribed', unsubscribed_at=datetime('now') WHERE id=?", (r["id"],))
        return render_template("message.html", meta=_msg_meta("Unsubscribed"), heading="You have been unsubscribed",
                            message="You will no longer receive community e-mails from us.")
    return render_template("unsubscribe.html", meta=_msg_meta("Unsubscribe"), token=token)


@bp.route("/feedback", methods=["POST"])
def feedback():
    back = _back("/#contact")
    f = request.form
    err = security.spam_check(f, "feedback", per_hour=10)
    name, msg = f.get("name", "").strip()[:120], f.get("message", "").strip()[:3000]
    email = f.get("email", "").strip()[:254]
    if err:
        flash(err, "error")
    elif not name or len(msg) < 5:
        flash("Please enter your name and a message.", "error")
    elif email and not EMAIL_RE.match(email):
        flash("That e-mail address does not look right.", "error")
    elif not f.get("consent"):
        flash("Please tick the consent box so we may store your message.", "error")
    else:
        dbm.execute("INSERT INTO feedback(name,email,subject,message,consent,ip_hash) VALUES (?,?,?,?,1,?)",
                    (name, email, f.get("subject", "").strip()[:150], msg, security.ip_hash()))
        security.count_submission("feedback")
        flash("Thank you — your message has been received.", "success")
    return redirect(back)


def _msg_meta(title):
    return {"title": title, "description": "", "canonical": "", "image": "", "og_type": "website",
            "robots": "noindex, nofollow", "jsonld": [], "site_name": dbm.get_setting("site_name")}


# --------------------------------------------------- infrastructure files ------
@bp.route("/media/<path:path>")
def uploads(path):
    resp = send_from_directory(current_app.config["UPLOAD_DIR"], path, conditional=True, max_age=31536000)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    resp.headers["Accept-Ranges"] = "bytes"
    return resp


@bp.route("/sitemap.xml")
def sitemap():
    return Response(seo.sitemap_xml(), mimetype="application/xml")


@bp.route("/robots.txt")
def robots():
    return Response(seo.robots_txt(), mimetype="text/plain")


@bp.route("/manifest.webmanifest")
def manifest():
    s = dbm.all_settings()
    icons = [{"src": url_for("static", filename="icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": url_for("static", filename="icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": url_for("static", filename="icons/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]
    data = {"name": s["site_name"], "short_name": s["site_short_name"], "description": s["site_description"],
            "start_url": "/?source=pwa", "scope": "/", "display": "standalone", "background_color": "#f8f5f0",
            "theme_color": "#1b4332", "lang": "en", "icons": icons}
    return Response(__import__("json").dumps(data), mimetype="application/manifest+json")


@bp.route("/sw.js")
def service_worker():
    resp = send_from_directory(current_app.static_folder, "js/sw.js", mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@bp.route("/offline")
def offline():
    g.no_track = True
    return render_template("offline.html", meta=_msg_meta("You are offline"))


@bp.route("/credits")
def credits():
    g.page_kind = "section"
    t, d = _seo_default("credits")
    return render("credits.html", "page", "credits", t, d, "/credits", crumbs=_crumbs(("Website credits", "/credits")))


@bp.route("/favicon.ico")
def favicon():
    return send_from_directory(current_app.static_folder, "icons/favicon.png", mimetype="image/png")


@bp.route("/<slug>")
def legal_page(slug):
    p = C.page(slug)
    if not p:
        abort(404)
    g.page_kind, g.page_ref = "page", p["id"]
    path = f"/{p['slug']}"
    return render("page.html", "pages", p["id"], p["title"], p["summary"], path, crumbs=_crumbs((p["title"], path)), item=p)
