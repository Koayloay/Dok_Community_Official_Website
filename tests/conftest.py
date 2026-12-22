import io
import re
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app, db as dbm, security  # noqa: E402

ADMIN = ("admin@example.test", "Koayloay2026Test")
EDITOR = ("editor@example.test", "EditorPass2026")


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    inst = tmp_path_factory.mktemp("instance")
    app = create_app({"INSTANCE_DIR": inst, "DB_PATH": inst / "t.sqlite3", "UPLOAD_DIR": inst / "uploads",
                      "BACKUP_DIR": inst / "backups", "LOG_DIR": inst / "logs", "SECRET_KEY": "test-secret",
                      "SITE_URL": "https://dok.example.org", "TESTING": True})
    with app.app_context():
        conn = dbm.connect(app.config["DB_PATH"])
        for email, pw, role in (ADMIN + ("admin",), EDITOR + ("editor",)):
            conn.execute("INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?,?)",
                         (email, role.title(), security.hash_password(pw), role))
        conn.commit(); conn.close()
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def token(html):
    m = re.search(r'name="_csrf" value="([^"]+)"', html) or re.search(r'name="csrf-token" content="([^"]+)"', html)
    return m.group(1)


def csrf(client, url="/"):
    return token(client.get(url).get_data(as_text=True))


def login(client, creds=ADMIN):
    t = csrf(client, "/admin/login")
    return client.post("/admin/login", data={"_csrf": t, "email": creds[0], "password": creds[1]})


@pytest.fixture()
def admin(app):
    c = app.test_client(); login(c); return c


@pytest.fixture()
def editor(app):
    c = app.test_client(); login(c, EDITOR); return c


def post(client, url, data, form_url=None, files=None):
    data = dict(data, _csrf=csrf(client, form_url or url.rsplit("/", 1)[0] or "/"))
    return client.post(url, data=data, content_type="multipart/form-data")


def make_image(fmt="JPEG", size=(1200, 800), gps=False):
    img = Image.new("RGB", size, (30, 120, 70))
    buf = io.BytesIO()
    kw = {}
    if gps:
        ex = Image.Exif(); ex[0x8825] = {1: "N", 2: (0, 20, 0)}; ex[0x010F] = "SecretCam"
        kw["exif"] = ex
    img.save(buf, fmt, **kw); buf.seek(0)
    return buf
