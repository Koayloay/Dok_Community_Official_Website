"""Configuration for the DOK Community Association platform.

Everything is driven by environment variables (see .env.example) so the same
code runs in development, testing and production.

Developer: Koayloay Nhial Phala
"""
import os
import re
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Developer / website author attribution. Deliberately separate from the
# association's own organisational data (which lives in the database).
DEVELOPER_NAME = "Koayloay Nhial Phala"
DEVELOPER_CREDIT = "Designed & Developed by Koayloay Nhial Phala"


def _bool(name, default=False):
    v = os.environ.get(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _load_dotenv():
    """Tiny .env loader so no extra dependency is needed."""
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if v and v[0] in "\"'":                       # quoted value: keep everything inside the quotes
            q = v[0]
            end = v.find(q, 1)
            v = v[1:end] if end > 0 else v[1:]
        else:                                     # unquoted: drop a trailing "  # comment"
            v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
        os.environ.setdefault(k.strip(), v)


class Config:
    def __init__(self, overrides=None):
        _load_dotenv()
        self.ENV = os.environ.get("DOK_ENV", "development")
        self.DEBUG = self.ENV == "development" and _bool("DOK_DEBUG", False)
        self.TESTING = False
        self.INSTANCE_DIR = Path(os.environ.get("DOK_INSTANCE_DIR", BASE_DIR / "instance"))
        self.DB_PATH = Path(os.environ.get("DOK_DB_PATH", self.INSTANCE_DIR / "dok.sqlite3"))
        self.UPLOAD_DIR = Path(os.environ.get("DOK_UPLOAD_DIR", self.INSTANCE_DIR / "uploads"))
        self.BACKUP_DIR = Path(os.environ.get("DOK_BACKUP_DIR", self.INSTANCE_DIR / "backups"))
        self.LOG_DIR = Path(os.environ.get("DOK_LOG_DIR", self.INSTANCE_DIR / "logs"))
        self.BACKUP_KEEP = int(os.environ.get("DOK_BACKUP_KEEP", "14"))
        self.SITE_URL = os.environ.get("DOK_SITE_URL", "").rstrip("/")
        self.SECURE_COOKIES = _bool("DOK_SECURE_COOKIES", self.ENV == "production")
        self.MAX_IMAGE_MB = int(os.environ.get("DOK_MAX_IMAGE_MB", "10"))
        self.MAX_VIDEO_MB = int(os.environ.get("DOK_MAX_VIDEO_MB", "100"))
        # SMTP is optional. Without it, newsletter confirmation e-mails are skipped.
        self.SMTP_HOST = os.environ.get("DOK_SMTP_HOST", "")
        self.SMTP_PORT = int(os.environ.get("DOK_SMTP_PORT", "587"))
        self.SMTP_USER = os.environ.get("DOK_SMTP_USER", "")
        self.SMTP_PASSWORD = os.environ.get("DOK_SMTP_PASSWORD", "")
        self.SMTP_FROM = os.environ.get("DOK_SMTP_FROM", "")
        # starttls (port 587, the usual one), ssl (port 465) or none. Empty = choose from the port.
        self.SMTP_SECURITY = os.environ.get("DOK_SMTP_SECURITY", "").strip().lower()
        self.SENTRY_DSN = os.environ.get("DOK_SENTRY_DSN", "")
        self.TRUSTED_PROXY = _bool("DOK_TRUSTED_PROXY", False)
        self.SECRET_KEY = os.environ.get("DOK_SECRET_KEY", "")
        for k, v in (overrides or {}).items():
            setattr(self, k, v)
        self._ensure_dirs()
        self._ensure_secret()

    def _ensure_dirs(self):
        for p in (self.INSTANCE_DIR, self.UPLOAD_DIR, self.BACKUP_DIR, self.LOG_DIR):
            Path(p).mkdir(parents=True, exist_ok=True)
        Path(self.DB_PATH).parent.mkdir(parents=True, exist_ok=True)

    def _ensure_secret(self):
        if self.SECRET_KEY:
            if self.ENV == "production" and len(self.SECRET_KEY) < 32:
                raise RuntimeError("DOK_SECRET_KEY is too short: use at least 32 random characters "
                                "(python -c \"import secrets;print(secrets.token_hex(32))\").")
            return
        if self.ENV == "production":
            raise RuntimeError("DOK_SECRET_KEY must be set in production.")
        # Development convenience: persist a random key so sessions survive restarts.
        key_file = Path(self.INSTANCE_DIR) / "secret_key"
        if key_file.exists():
            self.SECRET_KEY = key_file.read_text().strip()
        else:
            self.SECRET_KEY = secrets.token_hex(32)
            key_file.write_text(self.SECRET_KEY)
            try:
                key_file.chmod(0o600)
            except OSError:
                pass
