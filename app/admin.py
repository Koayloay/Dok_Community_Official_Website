"""Administration dashboard (server-rendered, role-protected)."""
import csv
import io
import os
import platform
import secrets
import shutil
import sys
import time
from pathlib import Path

from flask import (Blueprint, Response, abort, current_app, flash, g, redirect, render_template,
                request, send_from_directory, session, url_for)

from . import __version__, analytics, backup as bk, content as C, db as dbm, mailer, media, search, security, seo
from .config import DEVELOPER_NAME
from .security import log_activity, login_required

bp = Blueprint("admin", __name__)
EAT = "+3 hours"  # Kampala (East Africa Time) offset used for scheduling


def local_now():
    return dbm.q(f"SELECT datetime('now','{EAT}') d", one=True)["d"][:16].replace(" ", "T")


# =============================================================================
#  Content type registry — one generic CRUD engine powers every content list.
# =============================================================================
STATUS = [("draft", "Draft"), ("published", "Published")]
F = lambda name, label, type="text", **kw: dict(name=name, label=label, type=type, **kw)

ENTITIES = {
    "news": dict(label="News", singular="news article", table="news", role="editor", icon="fa-newspaper", order="published_at DESC",
                cols=[("title", "Title"), ("category", "Category"), ("published_at", "Publish date"), ("status", "Status"), ("featured", "Featured")],
                url=lambda r: f"/news/{r['slug']}", scope="news",
                fields=[F("title", "Title", required=True, max=160), F("summary", "Short summary", "textarea", rows=3, max=300, help="Shown in lists, search and social previews."),
                        F("body", "Article text", "textarea", rows=14, help="Blank line = new paragraph. '## Heading' for headings, '- ' for bullet lists."),
                        F("cover", "Cover photo", "image"), F("cover_alt", "Cover photo description (alt text)", max=200, help="Describe the image for visitors using screen readers."),
                        F("category", "Category", max=40, default="Community"), F("author", "Author / byline", max=80),
                        F("published_at", "Publish date & time (Kampala time)", "datetime", help="Future dates schedule the article."),
                        F("featured", "Feature on homepage", "bool"), F("status", "Status", "select", choices=STATUS, default="draft")]),
    "events": dict(label="Events", singular="event", table="events", role="editor", icon="fa-calendar-days", order="starts_at DESC",
                cols=[("title", "Title"), ("starts_at", "Starts"), ("location", "Location"), ("status", "Status"), ("featured", "Featured")],
                url=lambda r: f"/events/{r['slug']}", scope="events",
                fields=[F("title", "Event title", required=True, max=160), F("summary", "Short summary", "textarea", rows=3, max=300),
                        F("body", "Details", "textarea", rows=10), F("cover", "Event photo", "image"), F("cover_alt", "Photo description (alt text)", max=200),
                        F("location", "Location", max=160), F("starts_at", "Starts (Kampala time)", "datetime", required=True),
                        F("ends_at", "Ends (optional)", "datetime"), F("registration_required", "Require online registration", "bool"),
                        F("capacity", "Capacity (0 = unlimited)", "int", default=0), F("featured", "Feature on homepage", "bool"),
                        F("status", "Status", "select", choices=STATUS, default="draft")]),
    "announcements": dict(label="Announcements", singular="announcement", table="announcements", role="editor", icon="fa-bullhorn", order="published_at DESC",
                        cols=[("title", "Title"), ("published_at", "Date"), ("expires_on", "Expires"), ("pinned", "Pinned"), ("status", "Status")],
                        url=lambda r: f"/announcements/{r['slug']}", scope="announcements",
                        fields=[F("title", "Title", required=True, max=160), F("body", "Announcement", "textarea", rows=8, required=True),
                                F("published_at", "Publish date & time (Kampala time)", "datetime"), F("expires_on", "Hide from homepage after (optional)", "date"),
                                F("pinned", "Pin to top", "bool"), F("status", "Status", "select", choices=STATUS, default="draft")]),
    "projects": dict(label="Projects", singular="project", table="projects", role="editor", icon="fa-seedling", order="sort_order, id",
                    cols=[("title", "Title"), ("badge", "Badge"), ("sort_order", "Order"), ("status", "Status")],
                    url=lambda r: f"/projects/{r['slug']}", scope="projects",
                    fields=[F("title", "Project name", required=True, max=120), F("summary", "Summary (shown on cards)", "textarea", rows=3, required=True, max=300),
                            F("body", "Full description", "textarea", rows=10), F("badge", "Highlight badge (e.g. TARGET: 1,000 BOOKS)", max=60),
                            F("bullets", "Bullet list (one per line, optional)", "textarea", rows=4),
                            F("icon", "Icon (Font Awesome class)", max=60, default="fa-solid fa-star", help="e.g. fa-solid fa-book. Browse icons at fontawesome.com."),
                            F("cover", "Project photo", "image"), F("cover_alt", "Photo description (alt text)", max=200),
                            F("sort_order", "Display order", "int", default=0), F("status", "Status", "select", choices=STATUS, default="published")]),
    "football": dict(label="Football updates", singular="football update", table="football", role="editor", icon="fa-futbol", order="match_date DESC",
                    cols=[("title", "Title"), ("kind", "Type"), ("match_date", "Date"), ("status", "Status")],
                    url=lambda r: f"/football/{r['slug']}", scope="football",
                    fields=[F("title", "Headline", required=True, max=160), F("kind", "Type", "select", choices=[(k, k) for k in ("News", "Match report", "Result", "Fixture", "Training", "Achievement")], default="News"),
                            F("summary", "Short summary", "textarea", rows=3, max=300), F("body", "Full update", "textarea", rows=10),
                            F("cover", "Photo", "image"), F("cover_alt", "Photo description (alt text)", max=200),
                            F("match_date", "Date", "date", required=True), F("status", "Status", "select", choices=STATUS, default="draft")]),
    "leaders": dict(label="Leadership", singular="leader", table="leaders", role="admin", icon="fa-people-group", order="sort_order, id",
                    cols=[("name", "Name"), ("role", "Role"), ("board", "Board"), ("sort_order", "Order"), ("status", "Status")], url=lambda r: "/leadership", scope="leaders",
                    fields=[F("name", "Full name", required=True, max=120), F("role", "Position", required=True, max=80), F("bio", "Short description", "textarea", rows=3, max=400),
                            F("board", "Board", "select", choices=[("big", "Big Board"), ("women", "Women's Board"), ("girls", "Girls' Board"), ("students", "Students' Board")], default="big"),
                            F("photo", "Photo", "image"), F("term", "Term of office (optional)", max=40),
                            F("accent", "Photo border colour", "color", default="#2d6a4f"), F("role_bg", "Role badge background (optional)", "color", default=""),
                            F("role_color", "Role badge text colour (optional)", "color", default=""),
                            F("wide", "Wide card (spans two columns)", "bool"), F("sort_order", "Display order", "int", default=0),
                            F("status", "Status", "select", choices=STATUS, default="published")]),
    "elders": dict(label="Community elders", singular="elder", table="elders", role="admin", icon="fa-person-cane", order="sort_order, id",
                cols=[("name", "Name"), ("title", "Title"), ("sort_order", "Order"), ("status", "Status")], url=lambda r: "/elders", scope=None,
                fields=[F("name", "Full name", required=True, max=120), F("title", "Title (for example: Community Elder, Advisor)", max=80),
                        F("bio", "A few words about them", "textarea", rows=4, max=600), F("photo", "Photo", "image"),
                        F("sort_order", "Display order", "int", default=0), F("status", "Status", "select", choices=STATUS, default="published")]),
    "pages": dict(label="Legal & info pages", singular="page", table="pages", role="admin", icon="fa-file-lines", order="title",
                cols=[("title", "Title"), ("slug", "URL"), ("status", "Status")], url=lambda r: f"/{r['slug']}", scope="pages",
                fields=[F("title", "Title", required=True, max=160), F("summary", "Short summary", "textarea", rows=2, max=300),
                        F("body", "Page text", "textarea", rows=18), F("status", "Status", "select", choices=STATUS, default="published")]),
    "banners": dict(label="Site banners", singular="banner", table="banners", role="admin", icon="fa-flag", order="id DESC",
                    cols=[("message", "Message"), ("style", "Style"), ("starts_on", "From"), ("ends_on", "Until"), ("active", "Active")], url=None, scope=None,
                    fields=[F("message", "Banner message", required=True, max=200), F("link_url", "Link (optional)", max=300), F("link_label", "Link text", max=40),
                            F("style", "Style", "select", choices=[("info", "Information"), ("success", "Good news"), ("warning", "Important notice")], default="info"),
                            F("starts_on", "Show from (optional)", "date"), F("ends_on", "Show until (optional)", "date"), F("active", "Active", "bool", default=1)]),
    "nav": dict(label="Navigation menus", singular="menu link", table="nav_items", role="admin", icon="fa-bars", order="location, sort_order",
                cols=[("label", "Label"), ("url", "Link"), ("location", "Menu"), ("sort_order", "Order"), ("visible", "Visible")], url=None, scope=None,
                fields=[F("label", "Label", required=True, max=40), F("url", "Link (e.g. /news or /#about)", required=True, max=300),
                        F("location", "Menu", "select", choices=[("header", "Header"), ("footer", "Footer")], default="header"),
                        F("highlight", "Highlight (gold button style)", "bool"), F("sort_order", "Order", "int", default=0), F("visible", "Visible", "bool", default=1)]),
    "media": dict(label="Gallery", singular="gallery item", table="media", role="editor", icon="fa-images", order="sort_order, id",
                cols=[("title", "Title"), ("kind", "Type"), ("category", "Category"), ("sort_order", "Order"), ("status", "Status")], url=lambda r: "/gallery", scope="media",
                upload=True,
                fields=[F("title", "Title / caption", required=True, max=140), F("caption", "Longer description (optional)", "textarea", rows=3, max=500),
                        F("alt", "Description for screen readers (alt text)", max=200),
                        F("category", "Category", "select", choices=[("community", "Community"), ("leadership", "Leadership"), ("culture", "Culture"), ("football", "Football"), ("pitch", "Football page — Moments from the pitch"), ("video", "Video")], default="community"),
                        F("sort_order", "Display order", "int", default=0), F("status", "Status", "select", choices=STATUS, default="published")]),
}
TABLE_FOR_SCOPE = {e["scope"]: k for k, e in ENTITIES.items() if e["scope"]}

# Entities where nothing is shown until published (used for the publication overview).
PUBLISHABLE = ["news", "events", "announcements", "projects", "football", "media", "pages", "leaders", "elders"]


def _need(ent):
    if g.user["role"] != "admin" and ENTITIES[ent]["role"] == "admin":
        security.log_security("forbidden", g.user["email"], request.path)
        abort(403)


def _entity(ent):
    if ent not in ENTITIES:
        abort(404)
    _need(ent)
    return ENTITIES[ent]


def after_change(note=""):
    dbm.bump_content_version()
    search.reindex()


# =============================================================================
#  Auth
# =============================================================================
@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        if current_app.config.get("SECURE_COOKIES") and not request.is_secure:
            flash("This site is set to require HTTPS, so the browser will not keep you signed in over plain http. "
                "On your own computer set DOK_ENV=development (or DOK_SECURE_COOKIES=0) in .env; on the live site open the https:// address.", "error")
            return render_template("admin/login.html")
        user, err = security.authenticate(request.form.get("email"), request.form.get("password"))
        if user:
            security.login_user(user)
            flash(f"Signed in successfully. Welcome back, {user['name'] or 'administrator'}.", "success")
            return redirect(security.safe_next(request.args.get("next")) or url_for("admin.dashboard"))
        flash(err, "error")
    return render_template("admin/login.html")


RESET_MINUTES = 60


def _hash_token(tok):
    import hashlib
    return hashlib.sha256(tok.encode()).hexdigest()


@bp.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    """Step 1: ask for a reset link. The answer is always the same so nobody can discover which e-mails are admins."""
    if g.user:
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()[:254]
        recent = dbm.q("SELECT COUNT(*) c FROM security_events WHERE kind='reset_requested' AND ip_hash=? AND ts > datetime('now','-1 hour')",
                    (security.ip_hash(),), one=True)["c"]
        if recent >= 5:
            flash("Too many reset requests from your connection. Please try again in an hour.", "error")
            return render_template("admin/forgot.html", mail_ready=mailer.configured())
        security.log_security("reset_requested", email)
        user = dbm.q("SELECT * FROM users WHERE email=? AND active=1", (email,), one=True) if email else None
        if user:
            per_user = dbm.q("SELECT COUNT(*) c FROM password_resets WHERE user_id=? AND created_at > datetime('now','-1 hour')",
                            (user["id"],), one=True)["c"]
            if per_user < 3:
                tok = secrets.token_urlsafe(32)
                dbm.execute("INSERT INTO password_resets(user_id,token_hash,expires_at) VALUES (?,?,datetime('now',?))",
                            (user["id"], _hash_token(tok), f"+{RESET_MINUTES} minutes"))
                link = seo.abs_url(url_for("admin.reset_password", token=tok))
                site = dbm.get_setting("site_short_name") or "DOK Community"
                text, page = mailer.button_mail(
                    site, "Choose a new password",
                    [f"Hello {user['name']},",
                    f"We received a request to reset the password of your {site} administrator account.",
                    f"The link works once and expires in {RESET_MINUTES} minutes."],
                    "Choose a new password", link,
                    "If you did not ask for this, you can ignore this message. Your password stays the same.")
                if mailer.configured():
                    mailer.send_checked(user["email"], f"{site}: reset your password", text, page)
                elif current_app.config["ENV"] != "production":
                    current_app.logger.warning("PASSWORD RESET LINK (development only, e-mail is not configured): %s", link)
        return render_template("admin/forgot.html", sent=True, mail_ready=mailer.configured(), dev=current_app.config["ENV"] != "production")
    return render_template("admin/forgot.html", mail_ready=mailer.configured())


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Step 2: choose a new password with the one-time link."""
    if g.user:
        return redirect(url_for("admin.dashboard"))
    row = dbm.q("SELECT r.id rid, r.user_id FROM password_resets r JOIN users u ON u.id=r.user_id "
                "WHERE r.token_hash=? AND r.used_at IS NULL AND r.expires_at > datetime('now') AND u.active=1",
                (_hash_token(token),), one=True)
    if not row:
        security.log_security("reset_bad_token")
        return render_template("admin/reset.html", invalid=True), 400
    if request.method == "POST":
        new, new2 = request.form.get("new", ""), request.form.get("confirm", "")
        problem = security.password_problem(new)
        if new != new2:
            flash("The two passwords do not match.", "error")
        elif problem:
            flash(problem, "error")
        else:
            dbm.execute("UPDATE users SET password_hash=? WHERE id=?", (security.hash_password(new), row["user_id"]))
            dbm.execute("UPDATE password_resets SET used_at=datetime('now') WHERE user_id=? AND used_at IS NULL", (row["user_id"],))
            u = dbm.q("SELECT email FROM users WHERE id=?", (row["user_id"],), one=True)
            security.log_security("password_reset_done", u["email"])
            if mailer.configured():
                site = dbm.get_setting("site_short_name") or "DOK Community"
                text, page = mailer.button_mail(site, "Your password was changed",
                                                ["The password of your administrator account has just been changed.",
                                                "If this was you, there is nothing more to do."], None, None,
                                                "If this was not you, reset the password again straight away and tell the person who manages the website.")
                mailer.send_checked(u["email"], f"{site}: your password was changed", text, page)
            flash("Your password has been changed. Please sign in with the new password.", "success")
            return redirect(url_for("admin.login"))
    return render_template("admin/reset.html", token=token)


@bp.route("/logout", methods=["POST"])
def logout():
    security.logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin.login"))


@bp.route("/password", methods=["GET", "POST"])
@login_required()
def change_password():
    if request.method == "POST":
        cur, new, new2 = (request.form.get(k, "") for k in ("current", "new", "confirm"))
        from werkzeug.security import check_password_hash
        problem = security.password_problem(new)
        if not check_password_hash(g.user["password_hash"], cur):
            flash("Your current password is incorrect.", "error")
        elif new != new2:
            flash("The new passwords do not match.", "error")
        elif problem:
            flash(problem, "error")
        else:
            dbm.execute("UPDATE users SET password_hash=? WHERE id=?", (security.hash_password(new), g.user["id"]))
            log_activity("password_changed", g.user["email"])
            flash("Password updated.", "success")
            return redirect(url_for("admin.dashboard"))
    return render_template("admin/password.html")


# =============================================================================
#  Dashboard
# =============================================================================
@bp.route("/")
@login_required()
def dashboard():
    overview = []
    for k in PUBLISHABLE:
        e = ENTITIES[k]
        if g.user["role"] != "admin" and e["role"] == "admin":
            continue
        t = e["table"]
        pub = dbm.q(f"SELECT COUNT(*) c FROM {t} WHERE {C.vis(t)}", one=True)["c"]
        tot = dbm.q(f"SELECT COUNT(*) c FROM {t}", one=True)["c"]
        overview.append(dict(key=k, label=e["label"], icon=e["icon"], published=pub, drafts=tot - pub))
    stats = {}
    if g.user["role"] == "admin":
        stats = dict(
            subscribers=dbm.q("SELECT COUNT(*) c FROM subscribers WHERE status='active'", one=True)["c"],
            feedback=dbm.q("SELECT COUNT(*) c FROM feedback WHERE status='new'", one=True)["c"],
            regs=dbm.q("SELECT COUNT(*) c FROM event_registrations", one=True)["c"],
            errors=dbm.q("SELECT COUNT(*) c FROM error_events WHERE ts > datetime('now','-7 days')", one=True)["c"],
        )
    a = analytics.summary(7)
    recent = dbm.q("SELECT * FROM activity_log ORDER BY id DESC LIMIT 8") if g.user["role"] == "admin" else []
    scheduled = dbm.q("SELECT title, published_at FROM news WHERE status='published' AND published_at > datetime('now','+3 hours') ORDER BY published_at LIMIT 5")
    return render_template("admin/dashboard.html", overview=overview, stats=stats, a=a, recent=recent, scheduled=scheduled,
                        maint=dbm.get_setting("maintenance_mode") == "1")


# =============================================================================
#  Generic CRUD
# =============================================================================
def _value_for_form(field, row):
    v = row[field["name"]] if row is not None else field.get("default", "")
    if field["type"] == "datetime":
        if row is None and field["name"] in ("published_at",):
            return local_now()
        return (v or "").replace(" ", "T")[:16]
    if field["type"] == "date":
        return (v or "")[:10]
    return v if v is not None else ""


@bp.route("/c/<ent>")
@login_required()
def list_(ent):
    e = _entity(ent)
    q = request.args.get("q", "").strip()
    t = e["table"]
    where, args = "1=1", []
    if q:
        text_cols = [f["name"] for f in e["fields"] if f["type"] in ("text", "textarea")]
        where = "(" + " OR ".join(f"{c} LIKE ?" for c in text_cols) + ")"
        args = [f"%{q}%"] * len(text_cols)
    rows = dbm.q(f"SELECT * FROM {t} WHERE {where} ORDER BY {e['order']} LIMIT 500", args)
    return render_template("admin/list.html", ent=ent, e=e, rows=rows, q=q,
                        image_field=next((f["name"] for f in e["fields"] if f["type"] == "image"), None))


@bp.route("/c/<ent>/new", methods=["GET", "POST"])
@bp.route("/c/<ent>/<int:rid>", methods=["GET", "POST"])
@login_required()
def edit(ent, rid=None):
    e = _entity(ent)
    row = None
    if rid:
        row = dbm.q(f"SELECT * FROM {e['table']} WHERE id=?", (rid,), one=True)
        if not row:
            abort(404)
    errors = {}
    if request.method == "POST":
        saved = _save(ent, e, row, errors)
        if saved:
            return redirect(url_for("admin.list_", ent=ent))
        values = request.form
    else:
        values = None
    return render_template("admin/edit.html", ent=ent, e=e, row=row, errors=errors, values=values, form_value=_value_for_form)


def _save(ent, e, row, errors):
    f = request.form
    data, new_files, old_files = {}, [], []
    cols = [r["name"] for r in dbm.q(f"PRAGMA table_info({e['table']})")]
    for fld in e["fields"]:
        n, t = fld["name"], fld["type"]
        if t == "image":
            old = row[n] if row else ""
            up = request.files.get(n + "__file")
            if up and up.filename:
                try:
                    rel, *_ = media.save_image(up)
                except media.UploadError as ex:
                    errors[n] = str(ex)
                    continue
                new_files.append(rel)
                if old:
                    old_files.append(old)
                data[n] = rel
            elif f.get(n + "__remove") and old:
                old_files.append(old)
                data[n] = ""
            else:
                data[n] = old
            continue
        raw = f.get(n, "")
        if t == "bool":
            data[n] = 1 if f.get(n) else 0
            continue
        raw = raw.strip() if t != "textarea" else raw.replace("\r\n", "\n").strip()
        if fld.get("required") and not raw:
            errors[n] = "This field is required."
        if fld.get("max") and len(raw) > fld["max"]:
            errors[n] = f"Maximum {fld['max']} characters."
        if t == "int":
            try:
                raw = int(raw or 0)
            except ValueError:
                errors[n] = "Enter a whole number."
                raw = 0
        elif t == "select":
            if raw not in {c[0] for c in fld["choices"]}:
                errors[n] = "Choose a valid option."
        elif t == "datetime":
            if raw:
                raw = raw.replace("T", " ")[:16] + ":00"
            elif n == "published_at":
                raw = local_now().replace("T", " ") + ":00"
        elif t == "color":
            if raw and not (len(raw) == 7 and raw[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in raw[1:])):
                errors[n] = "Use a colour like #2d6a4f."
        elif t == "date" and raw:
            if C.parse_dt(raw) is None:
                errors[n] = "Enter a valid date."
        data[n] = raw
    if ent == "nav" and not (data.get("url", "").startswith(("/", "http://", "https://", "#"))):
        errors["url"] = "Links must start with /, #, http:// or https://"
    if ent == "banners" and data.get("link_url") and not data["link_url"].startswith(("/", "http://", "https://")):
        errors["link_url"] = "Links must start with /, http:// or https://"
    if errors:
        for rel in new_files:
            media.delete_files(rel)
        flash("Please fix the highlighted fields.", "error")
        return False
    if "slug" in cols:
        data["slug"] = dbm.unique_slug(e["table"], data.get("title", ""), row["id"] if row else None) if (not row or row["title"] != data.get("title") and not f.get("keep_slug")) else row["slug"]
    if "updated_at" in cols:
        data["updated_at"] = dbm.q("SELECT datetime('now') d", one=True)["d"]
    keys = list(data)
    if row:
        dbm.execute(f"UPDATE {e['table']} SET " + ",".join(f"{k}=?" for k in keys) + " WHERE id=?", [*data.values(), row["id"]])
        rid = row["id"]
    else:
        rid = dbm.execute(f"INSERT INTO {e['table']}(" + ",".join(keys) + ") VALUES (" + ",".join("?" * len(keys)) + ")", list(data.values())).lastrowid
    for rel in old_files:
        media.delete_files(rel)
    log_activity("updated" if row else "created", f"{ent}:{rid}", data.get("title") or data.get("name") or data.get("label") or "")
    after_change()
    flash(("Saved changes to " if row else "Created ") + e["singular"] + ".", "success")
    return True


@bp.route("/c/<ent>/<int:rid>/toggle", methods=["POST"])
@login_required()
def toggle(ent, rid):
    e = _entity(ent)
    cols = [r["name"] for r in dbm.q(f"PRAGMA table_info({e['table']})")]
    field = "status" if "status" in cols else "active" if "active" in cols else "visible"
    row = dbm.q(f"SELECT * FROM {e['table']} WHERE id=?", (rid,), one=True) or abort(404)
    new = ("draft" if row[field] == "published" else "published") if field == "status" else (0 if row[field] else 1)
    dbm.execute(f"UPDATE {e['table']} SET {field}=? WHERE id=?", (new, rid))
    log_activity("status_changed", f"{ent}:{rid}", f"{field}={new}")
    after_change()
    return redirect(request.referrer or url_for("admin.list_", ent=ent))


@bp.route("/c/<ent>/<int:rid>/delete", methods=["POST"])
@login_required()
def delete(ent, rid):
    e = _entity(ent)
    row = dbm.q(f"SELECT * FROM {e['table']} WHERE id=?", (rid,), one=True) or abort(404)
    for fld in e["fields"]:
        if fld["type"] == "image":
            media.delete_files(row[fld["name"]])
    if ent == "media":
        media.delete_files(row["file"])
        media.delete_files(row["poster"])
    dbm.execute(f"DELETE FROM {e['table']} WHERE id=?", (rid,))
    dbm.execute("DELETE FROM seo_meta WHERE scope=? AND ref=?", (e["scope"] or ent, str(rid)))
    log_activity("deleted", f"{ent}:{rid}", row["title"] if "title" in row.keys() else "")
    after_change()
    flash(f"Deleted {e['singular']}.", "success")
    return redirect(url_for("admin.list_", ent=ent))


@bp.route("/gallery/upload", methods=["GET", "POST"])
@login_required()
def media_upload():
    if request.method == "POST":
        files = [x for x in request.files.getlist("files") if x and x.filename]
        category = request.form.get("category", "community")
        if category not in {"community", "leadership", "culture", "football", "pitch", "video"}:
            category = "community"
        publish = "published" if request.form.get("publish") else "draft"
        ok = 0
        for fs in files:
            title = request.form.get("title", "").strip() or Path(fs.filename).stem.replace("-", " ").replace("_", " ").strip().title()[:100] or "Untitled"
            alt = request.form.get("alt", "").strip()[:200] or title
            try:
                head = fs.stream.read(16)
                fs.stream.seek(0)
                is_video = head[4:8] == b"ftyp" or head[:4] == b"\x1a\x45\xdf\xa3"
                if is_video:
                    rel, poster, size = media.save_video(fs)
                    dbm.execute("INSERT INTO media(kind,title,alt,category,file,poster,bytes,status) VALUES ('video',?,?,?,?,?,?,?)",
                                (title, alt, "video", rel, poster, size, publish))
                else:
                    rel, w, h, size = media.save_image(fs, "gallery")
                    dbm.execute("INSERT INTO media(kind,title,alt,category,file,width,height,bytes,status) VALUES ('photo',?,?,?,?,?,?,?,?)",
                                (title, alt, category, rel, w, h, size, publish))
                ok += 1
            except media.UploadError as ex:
                flash(f"{fs.filename}: {ex}", "error")
        if ok:
            log_activity("uploaded", "media", f"{ok} file(s)")
            after_change()
            flash(f"Uploaded {ok} file(s)." + ("" if publish == "published" else " They are saved as drafts."), "success")
            return redirect(url_for("admin.list_", ent="media"))
        if not files:
            flash("Choose at least one photo or video.", "error")
    return render_template("admin/upload.html", max_img=current_app.config["MAX_IMAGE_MB"], max_vid=current_app.config["MAX_VIDEO_MB"])


@bp.route("/preview/<ent>/<int:rid>")
@login_required()
def preview(ent, rid):
    e = _entity(ent)
    row = dbm.q(f"SELECT * FROM {e['table']} WHERE id=?", (rid,), one=True) or abort(404)
    if not e["url"]:
        abort(404)
    return redirect(e["url"](row) + "?preview=1")


# =============================================================================
#  Settings (website configuration, homepage content, images)
# =============================================================================
SETTING_GROUPS = [
    ("Website identity", "site", [
        ("site_name", "Website name", "text", ""), ("site_short_name", "Short name (app icon, navbar)", "text", ""),
        ("tagline", "Navbar tagline", "text", ""), ("site_description", "Default description (SEO)", "textarea", "Used when a page has no description of its own."),
        ("site_url", "Public website address", "text", "e.g. https://www.example.org — used for canonical links and the sitemap."),
        ("img_logo", "Logo", "image", "Square image works best."), ("img_og_default", "Default social-sharing image", "image", "Shown when links are shared on WhatsApp, Facebook, etc."),
    ]),
    ("Contact & social (association information)", "contact", [
        ("contact_email", "E-mail", "text", ""), ("contact_phone", "Phone", "text", ""),
        ("whatsapp_number", "WhatsApp number", "text", "Digits only with country code, e.g. 2567XXXXXXXX. Leave blank to hide the WhatsApp button."),
        ("address", "Address / location", "text", ""), ("facebook_url", "Facebook page URL", "text", "Leave blank to hide."),
        ("youtube_url", "YouTube URL", "text", ""), ("x_url", "X (Twitter) URL", "text", ""),
    ]),
    ("Homepage content", "home", [
        ("hero_eyebrow", "Hero small label", "text", ""), ("hero_desc", "Hero description", "textarea", ""),
        ("hero_welcome", "Welcome banner text (after the bold site name)", "textarea", ""), ("img_hero", "Hero background image", "image", ""),
        ("about_p1", "About — paragraph 1", "textarea", ""), ("about_p2", "About — paragraph 2", "textarea", ""), ("img_about", "About image", "image", ""),
        ("vision", "Vision (one point per line)", "textarea", ""), ("mission", "Mission (one point per line)", "textarea", ""),
        ("programs_intro", "Programs intro", "textarea", ""), ("leadership_intro", "Leadership intro", "textarea", ""),
        ("gallery_intro", "Gallery intro", "textarea", ""), ("contact_intro", "Contact intro", "textarea", ""),
        ("donate_intro", "Donation text", "textarea", ""), ("show_newsletter", "Show newsletter sign-up on homepage (1 = yes, 0 = no)", "text", ""),
    ]),
    ("Football section", "football", [
        ("fb_title", "Section title", "text", ""), ("fb_intro", "Introduction", "textarea", ""),
        ("fb_stat1_num", "Stat 1 number", "text", ""), ("fb_stat1_label", "Stat 1 label", "text", ""),
        ("fb_stat2_num", "Stat 2 number", "text", ""), ("fb_stat2_label", "Stat 2 label", "text", ""),
        ("fb_stat3_num", "Stat 3 number", "text", ""), ("fb_stat3_label", "Stat 3 label", "text", ""),
        ("fb_split_title", "Story title", "text", ""), ("fb_split_p1", "Story paragraph 1", "textarea", ""), ("fb_split_p2", "Story paragraph 2", "textarea", ""),
        ("img_fb_split", "Story photo", "image", ""), ("fb_coach_name", "Manager name", "text", ""), ("fb_coach_role", "Manager role", "text", ""),
        ("fb_coach_bio", "Manager description", "textarea", ""), ("img_fb_coach", "Manager photo", "image", ""),
        ("fb_trophy_title", "Achievement title", "text", ""), ("fb_trophy_text", "Achievement text", "textarea", ""), ("img_fb_trophy", "Achievement background photo", "image", ""),
    ]),
    ("Footer", "footer", [
        ("footer_text", "Footer description", "textarea", ""), ("footer_copyright", "Copyright text (after the year)", "text", ""),
    ]),
    ("Search engines & analytics", "seo", [
        ("allow_indexing", "Allow search engines to index the site (1 = yes, 0 = no)", "text", "Set to 0 while testing."),
        ("google_verification", "Google Search Console verification code", "text", "Only the content value from the meta tag Google gives you."),
        ("bing_verification", "Bing Webmaster Tools verification code", "text", ""),
        ("ga4_id", "Google Analytics 4 ID (optional)", "text", "e.g. G-XXXXXXXXXX. Loads only after the visitor accepts analytics cookies."),
        ("analytics_enabled", "Built-in privacy-friendly analytics (1 = on, 0 = off)", "text", ""),
    ]),
    ("Developer credit", "developer", [
        ("developer_url", "Developer portfolio / website URL", "text", f"Optional. Once you have {DEVELOPER_NAME}'s official portfolio address, paste it here and the footer credit will link to it."),
    ]),
    ("Maintenance", "maintenance", [
        ("maintenance_mode", "Maintenance mode (1 = on, 0 = off)", "text", "Visitors see a maintenance page; signed-in administrators can still use the site."),
        ("maintenance_message", "Maintenance message", "textarea", ""),
    ]),
]
SETTING_KEYS = {k for _g, _id, items in SETTING_GROUPS for k, *_ in items}
IMAGE_KEYS = {k for _g, _id, items in SETTING_GROUPS for k, _l, t, _h in items if t == "image"}


@bp.route("/settings", methods=["GET", "POST"])
@login_required("admin")
def settings():
    if request.method == "POST":
        s = dbm.all_settings()
        errors = False
        for _g_, _id, items in SETTING_GROUPS:
            for key, _label, typ, _help in items:
                if typ == "image":
                    up = request.files.get(key + "__file")
                    if up and up.filename:
                        try:
                            rel, *_ = media.save_image(up)
                            if s.get(key):
                                media.delete_files(s[key])
                            dbm.set_setting(key, rel)
                        except media.UploadError as ex:
                            flash(f"{_label}: {ex}", "error")
                            errors = True
                    continue
                if key in request.form:
                    val = request.form[key].strip()
                    if key in ("developer_url", "facebook_url", "youtube_url", "x_url", "site_url") and val and not val.startswith(("http://", "https://")):
                        flash(f"{_label}: must start with http:// or https://", "error")
                        errors = True
                        continue
                    if key == "whatsapp_number":
                        val = "".join(ch for ch in val if ch.isdigit())
                    if key in ("google_verification", "bing_verification", "ga4_id"):
                        val = "".join(ch for ch in val if ch.isalnum() or ch in "-_")
                    if key == "site_url":
                        val = val.rstrip("/")
                    dbm.set_setting(key, val)
        log_activity("settings_updated", "settings")
        after_change()
        if not errors:
            flash("Settings saved.", "success")
        return redirect(url_for("admin.settings") + ("#" + request.form.get("_group", "")))
    return render_template("admin/settings.html", groups=SETTING_GROUPS, s=dbm.all_settings())


# =============================================================================
#  SEO manager
# =============================================================================
@bp.route("/seo")
@login_required("admin")
def seo_list():
    items = []
    for key, (label, path) in seo.STATIC_PAGES.items():
        ov = seo.override("page", key)
        dt, dd = seo.DEFAULTS[key]
        items.append(dict(scope="page", ref=key, group="Pages", label=label, path=path, title=ov.get("title") or dt,
                        desc=ov.get("description") or dd or dbm.get_setting("site_description"), custom=bool(ov), noindex=ov.get("noindex")))
    for ent in ("news", "events", "announcements", "projects", "football", "pages"):
        e = ENTITIES[ent]
        for r in dbm.q(f"SELECT * FROM {e['table']} ORDER BY id DESC LIMIT 200"):
            ov = seo.override(e["scope"], r["id"])
            items.append(dict(scope=e["scope"], ref=str(r["id"]), group=e["label"], label=r["title"], path=e["url"](r), title=ov.get("title") or r["title"],
                            desc=ov.get("description") or (r["summary"] if "summary" in r.keys() else "") or "", custom=bool(ov), noindex=ov.get("noindex")))
    return render_template("admin/seo_list.html", items=items)


@bp.route("/seo/<scope>/<ref>", methods=["GET", "POST"])
@login_required("admin")
def seo_edit(scope, ref):
    page_scope = scope == "page"
    if page_scope and ref not in seo.STATIC_PAGES:
        abort(404)
    if not page_scope and scope not in TABLE_FOR_SCOPE:
        abort(404)
    ov = seo.override(scope, ref)
    label = seo.STATIC_PAGES[ref][0] if page_scope else None
    if not page_scope:
        e = ENTITIES[TABLE_FOR_SCOPE[scope]]
        row = dbm.q(f"SELECT * FROM {e['table']} WHERE id=?", (ref,), one=True) or abort(404)
        label = row["title"]
    if request.method == "POST":
        title = request.form.get("title", "").strip()[:120]
        desc = request.form.get("description", "").strip()[:320]
        img = ov.get("og_image", "")
        up = request.files.get("og_image__file")
        if up and up.filename:
            try:
                rel, *_ = media.save_image(up)
                if img:
                    media.delete_files(img)
                img = rel
            except media.UploadError as ex:
                flash(str(ex), "error")
                return redirect(request.url)
        elif request.form.get("og_image__remove") and img:
            media.delete_files(img)
            img = ""
        noindex = 1 if request.form.get("noindex") else 0
        if not (title or desc or img or noindex):
            dbm.execute("DELETE FROM seo_meta WHERE scope=? AND ref=?", (scope, ref))
        else:
            dbm.execute("INSERT INTO seo_meta(scope,ref,title,description,og_image,noindex,updated_at) VALUES (?,?,?,?,?,?,datetime('now')) "
                        "ON CONFLICT(scope,ref) DO UPDATE SET title=excluded.title, description=excluded.description, "
                        "og_image=excluded.og_image, noindex=excluded.noindex, updated_at=excluded.updated_at", (scope, ref, title, desc, img, noindex))
        log_activity("seo_updated", f"{scope}:{ref}")
        after_change()
        flash("SEO settings saved.", "success")
        return redirect(url_for("admin.seo_list"))
    return render_template("admin/seo_edit.html", scope=scope, ref=ref, ov=ov, label=label)


# =============================================================================
#  Personal data: subscribers, feedback, registrations
# =============================================================================
@bp.route("/subscribers")
@login_required("admin")
def subscribers():
    rows = dbm.q("SELECT * FROM subscribers ORDER BY id DESC LIMIT 1000")
    return render_template("admin/subscribers.html", rows=rows)


def _csv(name, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        # Neutralise spreadsheet formula injection in exported data.
        w.writerow([("'" + c) if isinstance(c, str) and c[:1] in "=+-@" else c for c in r])
    log_activity("exported", name)
    return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename={name}"})


@bp.route("/subscribers/export")
@login_required("admin")
def subscribers_export():
    rows = dbm.q("SELECT email,name,topics,status,consent_at,created_at FROM subscribers WHERE status='active' ORDER BY email")
    return _csv("subscribers.csv", ["email", "name", "topics", "status", "consent_at", "created_at"], [list(r) for r in rows])


@bp.route("/subscribers/<int:sid>/delete", methods=["POST"])
@login_required("admin")
def subscriber_delete(sid):
    dbm.execute("DELETE FROM subscribers WHERE id=?", (sid,))
    log_activity("deleted", f"subscriber:{sid}")
    flash("Subscriber permanently deleted.", "success")
    return redirect(url_for("admin.subscribers"))


@bp.route("/feedback")
@login_required("admin")
def feedback():
    rows = dbm.q("SELECT * FROM feedback ORDER BY id DESC LIMIT 500")
    return render_template("admin/feedback.html", rows=rows)


@bp.route("/feedback/<int:fid>/<action>", methods=["POST"])
@login_required("admin")
def feedback_action(fid, action):
    if action == "delete":
        dbm.execute("DELETE FROM feedback WHERE id=?", (fid,))
    elif action in ("read", "archived", "new"):
        dbm.execute("UPDATE feedback SET status=? WHERE id=?", (action, fid))
    else:
        abort(404)
    log_activity("feedback_" + action, f"feedback:{fid}")
    return redirect(url_for("admin.feedback"))


@bp.route("/registrations")
@login_required("admin")
def registrations():
    rows = dbm.q("SELECT r.*, e.title event FROM event_registrations r JOIN events e ON e.id=r.event_id ORDER BY r.id DESC LIMIT 1000")
    return render_template("admin/registrations.html", rows=rows)


@bp.route("/registrations/export")
@login_required("admin")
def registrations_export():
    rows = dbm.q("SELECT e.title, r.name, r.email, r.phone, r.guests, r.notes, r.created_at FROM event_registrations r JOIN events e ON e.id=r.event_id ORDER BY e.title, r.name")
    return _csv("event-registrations.csv", ["event", "name", "email", "phone", "guests", "notes", "registered_at"], [list(r) for r in rows])


# =============================================================================
#  Analytics
# =============================================================================
@bp.route("/analytics")
@login_required()
def analytics_view():
    days = request.args.get("days", "30")
    days = int(days) if days in ("7", "30", "90") else 30
    return render_template("admin/analytics.html", a=analytics.summary(days), ga=dbm.get_setting("ga4_id"))


# =============================================================================
#  Users
# =============================================================================
@bp.route("/users", methods=["GET", "POST"])
@login_required("admin")
def users():
    if request.method == "POST":
        f = request.form
        email, name, role, pw = f.get("email", "").strip().lower(), f.get("name", "").strip(), f.get("role", "editor"), f.get("password", "")
        problem = security.password_problem(pw)
        if not email or "@" not in email or not name:
            flash("Enter a name and a valid e-mail.", "error")
        elif role not in ("admin", "editor"):
            flash("Invalid role.", "error")
        elif problem:
            flash(problem, "error")
        elif dbm.q("SELECT 1 FROM users WHERE email=?", (email,), one=True):
            flash("A user with that e-mail already exists.", "error")
        else:
            dbm.execute("INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?,?)", (email, name, security.hash_password(pw), role))
            log_activity("user_created", email, role)
            flash("User created.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/users.html", rows=dbm.q("SELECT * FROM users ORDER BY id"))


@bp.route("/users/<int:uid>/<action>", methods=["POST"])
@login_required("admin")
def user_action(uid, action):
    u = dbm.q("SELECT * FROM users WHERE id=?", (uid,), one=True) or abort(404)
    if u["id"] == g.user["id"] and action in ("deactivate", "demote"):
        flash("You cannot do that to your own account.", "error")
    elif action == "deactivate":
        dbm.execute("UPDATE users SET active=0 WHERE id=?", (uid,))
    elif action == "activate":
        dbm.execute("UPDATE users SET active=1 WHERE id=?", (uid,))
    elif action == "reset":
        pw = request.form.get("password", "")
        problem = security.password_problem(pw)
        if problem:
            flash(problem, "error")
            return redirect(url_for("admin.users"))
        dbm.execute("UPDATE users SET password_hash=? WHERE id=?", (security.hash_password(pw), uid))
    else:
        abort(404)
    log_activity("user_" + action, u["email"])
    flash("User updated.", "success")
    return redirect(url_for("admin.users"))


# =============================================================================
#  System: logs, backups, health, about
# =============================================================================
@bp.route("/logs")
@login_required("admin")
def logs():
    return render_template("admin/logs.html", activity=dbm.q("SELECT * FROM activity_log ORDER BY id DESC LIMIT 150"),
                           security=dbm.q("SELECT * FROM security_events WHERE kind NOT LIKE 'form:%' ORDER BY id DESC LIMIT 150"),
                           errors=dbm.q("SELECT * FROM error_events ORDER BY id DESC LIMIT 50"))


@bp.route("/backups", methods=["GET", "POST"])
@login_required("admin")
def backups():
    cfg = current_app.config
    if request.method == "POST":
        try:
            f = bk.make_backup(cfg["DB_PATH"], cfg["BACKUP_DIR"], cfg["BACKUP_KEEP"], "manual", g.user["email"])
            log_activity("backup_created", f.name)
            flash("Backup created.", "success")
        except Exception as ex:
            current_app.logger.exception("backup failed")
            flash(f"Backup failed: {ex}", "error")
        return redirect(url_for("admin.backups"))
    files = bk.list_backups(cfg["BACKUP_DIR"])
    return render_template("admin/backups.html", files=files, keep=cfg["BACKUP_KEEP"])


@bp.route("/backups/download/<name>")
@login_required("admin")
def backup_download(name):
    if not name.startswith("dok-") or not name.endswith(".sqlite3.gz") or "/" in name or "\\" in name:
        abort(404)
    log_activity("backup_downloaded", name)
    return send_from_directory(current_app.config["BACKUP_DIR"], name, as_attachment=True)


def _dir_size(p):
    total = 0
    for root, _d, files in os.walk(p):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


@bp.route("/system")
@login_required("admin")
def system():
    cfg = current_app.config
    du = shutil.disk_usage(cfg["UPLOAD_DIR"])
    last = bk.list_backups(cfg["BACKUP_DIR"])
    last_b = dbm.q("SELECT ts FROM backups ORDER BY id DESC LIMIT 1", one=True)
    age_h = None
    if last_b:
        age_h = dbm.q("SELECT (julianday('now')-julianday(?))*24 h", (last_b["ts"],), one=True)["h"]
    integrity = dbm.q("PRAGMA integrity_check", one=True)[0]
    info = dict(
        version=__version__, python=sys.version.split()[0], flask=__import__("importlib.metadata").metadata.version("flask"), sqlite=dbm.q("select sqlite_version() v", one=True)["v"],
        platform=platform.platform(), env=cfg["ENV"], db_bytes=os.path.getsize(cfg["DB_PATH"]), uploads_bytes=_dir_size(cfg["UPLOAD_DIR"]),
        disk_free=du.free, disk_total=du.total, backups=len(last), backup_age_h=age_h, integrity=integrity,
        errors_24h=dbm.q("SELECT COUNT(*) c FROM error_events WHERE ts > datetime('now','-1 day')", one=True)["c"],
        failed_logins_24h=dbm.q("SELECT COUNT(*) c FROM security_events WHERE kind='login_failed' AND ts > datetime('now','-1 day')", one=True)["c"],
        smtp=mailer.configured(), secure_cookies=cfg["SECURE_COOKIES"], maintenance=dbm.get_setting("maintenance_mode") == "1",
        media_photos=dbm.q("SELECT COUNT(*) c FROM media WHERE kind='photo'", one=True)["c"],
        media_videos=dbm.q("SELECT COUNT(*) c FROM media WHERE kind='video'", one=True)["c"],
        ffmpeg=bool(shutil.which("ffmpeg")), fts=True,
    )
    return render_template("admin/system.html", info=info, developer=DEVELOPER_NAME,
                        dev_url=dbm.get_setting("developer_url"))


@bp.route("/test-email", methods=["POST"])
@login_required("admin")
def test_email():
    """Sends a short message to the signed-in administrator so e-mail settings can be checked."""
    if not mailer.configured():
        flash("E-mail is not set up yet. Add the DOK_SMTP_ settings to the .env file and restart the site.", "error")
        return redirect(url_for("admin.system"))
    site = dbm.get_setting("site_short_name") or "DOK Community"
    text, page = mailer.button_mail(site, "E-mail is working", [f"Hello {g.user['name']},", "This test message was sent from the administrator area of your website. Password reset links will arrive the same way."])
    ok, why = mailer.send_checked(g.user["email"], f"{site}: test message", text, page)
    flash(f"A test message was sent to {g.user['email']}. Check the inbox and the spam folder." if ok else f"The test message was not sent. {why}", "success" if ok else "error")
    return redirect(url_for("admin.system"))


@bp.route("/reindex", methods=["POST"])
@login_required("admin")
def reindex():
    n = search.reindex()
    dbm.bump_content_version()
    log_activity("search_reindexed", "", f"{n} entries")
    flash(f"Search index rebuilt ({n} entries).", "success")
    return redirect(url_for("admin.system"))


@bp.route("/maintenance", methods=["POST"])
@login_required("admin")
def maintenance():
    new = "0" if dbm.get_setting("maintenance_mode") == "1" else "1"
    dbm.set_setting("maintenance_mode", new)
    log_activity("maintenance_mode", "", "on" if new == "1" else "off")
    flash("Maintenance mode is now " + ("ON — visitors see a maintenance page." if new == "1" else "OFF — the site is live."), "success")
    return redirect(request.referrer or url_for("admin.dashboard"))
