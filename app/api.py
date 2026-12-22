"""Small JSON endpoints used by the public site (search suggestions, engagement)."""
from flask import Blueprint, g, jsonify, request

from . import db as dbm
from . import search as S

bp = Blueprint("api", __name__)

ACTIONS = {"lightbox_open", "video_play", "share", "gallery_filter"}


@bp.route("/search/suggest")
def suggest():
    q = request.args.get("q", "").strip()[:60]
    resp = jsonify(S.suggest(q) if len(q) >= 2 else [])
    resp.headers["Cache-Control"] = "private, max-age=30"
    return resp


@bp.route("/engage", methods=["POST"])
def engage():
    """Anonymous gallery/share engagement counter. CSRF-protected, no personal data."""
    if request.headers.get("DNT") == "1" or request.headers.get("Sec-GPC") == "1" or g.get("user"):
        return "", 204
    data = request.get_json(silent=True) or {}
    action, ref = str(data.get("action", "")), str(data.get("ref", ""))[:60]
    if action in ACTIONS and dbm.get_setting("analytics_enabled") == "1":
        dbm.execute("INSERT INTO engagement(action,ref) VALUES (?,?)", (action, ref))
    return "", 204
