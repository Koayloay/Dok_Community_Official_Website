"""Automated database backups and restoration.

Uses SQLite's online backup API (safe while the site is running), gzips the
result, records it in the `backups` table and prunes old copies.
"""
import gzip
import os
import shutil
import sqlite3
import time
from pathlib import Path


def _stamp():
    return time.strftime("%Y%m%d-%H%M%S", time.gmtime())


def make_backup(db_path, backup_dir, keep=14, kind="manual", note=""):
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    tmp = backup_dir / f".tmp-{_stamp()}.sqlite3"
    name = f"dok-{_stamp()}-{kind}.sqlite3.gz"
    final = backup_dir / name
    src = sqlite3.connect(str(db_path))
    try:
        dst = sqlite3.connect(str(tmp))
        with dst:
            src.backup(dst)
        dst.close()
    finally:
        src.close()
    with open(tmp, "rb") as fi, gzip.open(final, "wb", compresslevel=6) as fo:
        shutil.copyfileobj(fi, fo)
    tmp.unlink(missing_ok=True)
    try:
        os.chmod(final, 0o600)
    except OSError:
        pass
    _record(db_path, name, final.stat().st_size, kind, "ok", note)
    prune(backup_dir, keep)
    return final


def _record(db_path, filename, size, kind, status, note=""):
    c = sqlite3.connect(str(db_path))
    try:
        c.execute("INSERT INTO backups(filename,bytes,kind,status,note) VALUES (?,?,?,?,?)",
                  (filename, size, kind, status, note))
        c.commit()
    finally:
        c.close()


def prune(backup_dir, keep):
    files = sorted(Path(backup_dir).glob("dok-*.sqlite3.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in files[keep:]:
        f.unlink(missing_ok=True)


def list_backups(backup_dir):
    files = sorted(Path(backup_dir).glob("dok-*.sqlite3.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"name": f.name, "bytes": f.stat().st_size,
             "when": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(f.stat().st_mtime))} for f in files]


def restore_backup(db_path, backup_file, backup_dir):
    """Replace the live database with a backup. A safety copy of the current DB is made first."""
    backup_file = Path(backup_file)
    if not backup_file.exists():
        raise FileNotFoundError(backup_file)
    safety = None
    if Path(db_path).exists():
        safety = make_backup(db_path, backup_dir, keep=10_000, kind="pre-restore")
    tmp = Path(str(db_path) + ".restoring")
    with gzip.open(backup_file, "rb") as fi, open(tmp, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    chk = sqlite3.connect(str(tmp))
    try:
        ok = chk.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        chk.close()
    if ok != "ok":
        tmp.unlink(missing_ok=True)
        raise RuntimeError("Backup failed integrity check; live database untouched.")
    for ext in ("-wal", "-shm"):
        Path(str(db_path) + ext).unlink(missing_ok=True)
    os.replace(tmp, db_path)
    return safety
