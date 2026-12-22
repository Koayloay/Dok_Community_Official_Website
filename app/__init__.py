import gzip
import logging
import os
import traceback
from logging.handlers import RotatingFileHandler

from flask import Flask, g, jsonify, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from . import analytics, content, db as dbm, media, security
from .config import DEVELOPER_CREDIT, DEVELOPER_NAME, Config

__version__ = "1.0.0"


def create_app(overrides=None):
    cfg = Config(overrides)
    app = Flask(__name__, instance_path=str(cfg.INSTANCE_DIR))
    app.config.from_mapping({k: getattr(cfg, k) for k in vars(cfg)})
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=cfg.SECURE_COOKIES, SESSION_COOKIE_NAME="dok_session",
        PERMANENT_SESSION_LIFETIME=8 * 3600,
        MAX_CONTENT_LENGTH=(cfg.MAX_VIDEO_MB + 5) * 1024 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=31536000, JSON_SORT_KEYS=False,
    )
    if cfg.TRUSTED_PROXY:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _logging(app)
    with app.app_context():
        conn = dbm.connect(app.config["DB_PATH"])
        dbm.init_schema(conn)
        if not app.config.get("SKIP_SEED"):
            from . import seed
            seed.seed(conn)
            seed.apply_updates(conn)
        admin_email = os.environ.get("DOK_ADMIN_EMAIL", "").strip().lower()
        admin_pw = os.environ.get("DOK_ADMIN_PASSWORD", "")
        if admin_email and admin_pw:
            existing = conn.execute(
                "SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO users(name, email, password_hash, role, active) VALUES (?, ?, ?, 'admin', 1)",
                    ("Administrator", admin_email,
                     security.hash_password(admin_pw)),
                )
                conn.commit()
        conn.close()

    app.teardown_appcontext(dbm.close_db)
    app.before_request(_before)
    app.after_request(_after)
    _filters(app)

    from .admin import bp as admin_bp
    from .api import bp as api_bp
    from .public import bp as public_bp
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(public_bp)  # last: contains the /<slug> page route
    _errors(app)
    return app


def _logging(app):
    log_dir = app.config["LOG_DIR"]
    h = RotatingFileHandler(os.path.join(
        log_dir, "app.log"), maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"))
    h.setLevel(logging.INFO)
    app.logger.addHandler(h)
    app.logger.setLevel(logging.INFO)
    dsn = app.config.get("SENTRY_DSN")
    if dsn:  # optional external error monitoring
        try:
            import sentry_sdk  # type: ignore
            sentry_sdk.init(dsn=dsn, traces_sample_rate=0.0,
                            send_default_pii=False)
        except ImportError:
            app.logger.warning(
                "DOK_SENTRY_DSN set but sentry-sdk is not installed")


def _before():
    g.user = None
    if request.path.startswith(("/static/", "/media/")):
        return None
    security.load_user()
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        security.check_csrf()
    # Maintenance mode: public visitors get a 503; administrators keep working.
    if (not request.path.startswith(("/admin", "/healthz", "/api/admin"))
            and g.user is None and dbm.get_setting("maintenance_mode") == "1"):
        resp = render_template("maintenance.html"), 503, {
            "Retry-After": "3600"}
        return resp
    return None


def _after(resp):
    resp = security.apply_headers(resp)
    analytics.track(resp)
    if resp.mimetype == "text/html" and "Cache-Control" not in resp.headers:
        resp.headers["Cache-Control"] = "no-cache"
    # Compress text responses (a reverse proxy such as nginx can do this instead).
    try:
        if (not resp.direct_passthrough and resp.status_code == 200
                and "gzip" in request.headers.get("Accept-Encoding", "")
                and "Content-Encoding" not in resp.headers
                and resp.mimetype in ("text/html", "text/css", "application/javascript", "text/javascript",
                                      "application/json", "application/xml", "text/plain", "image/svg+xml",
                                      "application/manifest+json")):
            data = resp.get_data()
            if len(data) > 600:
                resp.set_data(gzip.compress(data, 6))
                resp.headers["Content-Encoding"] = "gzip"
                resp.headers["Vary"] = "Accept-Encoding"
    except Exception:
        pass
    return resp


def _filters(app):
    app.jinja_env.globals.update(
        csrf_token=security.csrf_token, picture=media.picture, media_url=media.media_url,
        fmt_date=content.fmt_date, iso=content.iso, excerpt=content.excerpt, form_ts=security.form_timestamp,
        render_text=content.render_text, lines=content.lines,
        now_year=lambda: __import__("datetime").date.today().year)

    @app.context_processor
    def inject():
        s = dbm.all_settings()
        dev_url = s.get("developer_url", "").strip()
        is_home = request.path == "/"

        def href(url):
            """Anchor links stay in-page on the homepage and point home elsewhere."""
            if url.startswith("/#"):
                return url[1:] if is_home else url
            if url == "/" and is_home:
                return "#home"
            return url

        def static_v(path):
            f = os.path.join(app.static_folder, path)
            v = int(os.path.getmtime(f)) if os.path.exists(f) else 0
            return url_for("static", filename=path, v=v)

        return dict(
            S=s, csrf_token=security.csrf_token, picture=media.picture, media_url=media.media_url,
            render_text=content.render_text, lines=content.lines, fmt_date=content.fmt_date, iso=content.iso,
            excerpt=content.excerpt, is_home=is_home, href=href, static_v=static_v, form_ts=security.form_timestamp,
            header_nav=content.nav("header"), footer_nav=content.nav("footer"), banner=content.active_banner(),
            footer_projects=content.projects()[:4],
            legal_pages=[p for p in ("privacy-policy", "terms-and-conditions", "cookie-policy",
                                     "media-and-photography-policy", "contact-and-data-protection")],
            developer_name=DEVELOPER_NAME, developer_credit=DEVELOPER_CREDIT,
            developer_href=dev_url or url_for("public.credits"), developer_external=bool(dev_url),
            current_user=g.get("user"), app_version=__version__, now_year=lambda: __import__("datetime").date.today().year,
        )

    @app.template_filter("nl2li")
    def nl2li(text):
        return content.lines(text)


def _errors(app):
    def wants_json():
        return request.path.startswith("/api/")

    @app.errorhandler(404)
    def e404(_e):
        g.no_track = True
        if wants_json():
            return jsonify(error="Not found"), 404
        return render_template("errors/404.html", meta=_err_meta("Page not found")), 404

    @app.errorhandler(403)
    def e403(_e):
        if wants_json():
            return jsonify(error="Forbidden"), 403
        return render_template("errors/error.html", code=403, heading="Access denied",
                               message="You do not have permission to view this page.", meta=_err_meta("Access denied")), 403

    @app.errorhandler(400)
    def e400(e):
        if wants_json():
            return jsonify(error=getattr(e, "description", "Bad request")), 400
        return render_template("errors/error.html", code=400, heading="Request could not be completed",
                               message=getattr(e, "description", "Bad request"), meta=_err_meta("Bad request")), 400

    @app.errorhandler(413)
    def e413(_e):
        return render_template("errors/error.html", code=413, heading="File too large",
                               message="The file you uploaded is larger than the allowed size.", meta=_err_meta("File too large")), 413

    @app.errorhandler(500)
    def e500(e):
        g.no_track = True
        err = getattr(e, "original_exception", e)
        app.logger.error("Unhandled error on %s %s",
                         request.method, request.path, exc_info=err)
        try:
            conn = dbm.connect(app.config["DB_PATH"])
            conn.execute("INSERT INTO error_events(method,path,error,trace) VALUES (?,?,?,?)",
                         (request.method, request.path[:300], f"{type(err).__name__}: {err}"[:500],
                          "".join(traceback.format_exception(type(err), err, err.__traceback__))[-4000:]))
            conn.commit()
            conn.close()
        except Exception:
            pass
        if wants_json():
            return jsonify(error="Server error"), 500
        return render_template("errors/500.html", meta=_err_meta("Server error")), 500

    @app.route("/healthz")
    def healthz():
        try:
            dbm.q("SELECT 1")
            return jsonify(status="ok")
        except Exception:
            return jsonify(status="error"), 500


def _err_meta(title):
    return {"title": title, "description": "", "canonical": "", "image": "", "og_type": "website",
            "robots": "noindex, follow", "jsonld": [], "site_name": ""}
