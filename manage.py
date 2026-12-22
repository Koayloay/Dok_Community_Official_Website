#!/usr/bin/env python3
"""Command-line management for the DOK Community Association platform.

    python manage.py init            create database + load the original site content
    python manage.py create-admin    create (or reset) an administrator
    python manage.py reset-password  set a new password for an existing administrator
    python manage.py backup          make a compressed database backup
    python manage.py restore FILE    restore a backup (a safety copy is made first)
    python manage.py reindex         rebuild the search index
    python manage.py check           print a health report
    
    cd Dok_Community_Official_Website
    python -m venv venv
    venv\Scripts\activate
    python -m pip install -r requirements.txt
    python manage.py init
    python manage.py create-admin
    python -m flask --app wsgi run --port 8000
    

Developer: Koayloay Nhial Phala
"""
import argparse
import getpass
import os
import sys

from app import create_app, backup as bk, db as dbm, search, security


def get_app():
    return create_app()


def cmd_init(_a):
    app = get_app()
    print("Database ready at", app.config["DB_PATH"])


def cmd_create_admin(a):
    app = get_app()
    with app.app_context():
        email = (a.email or input("Admin e-mail: ")).strip().lower()
        name = a.name or input("Full name: ").strip() or email
        pw = os.environ.get("DOK_ADMIN_PASSWORD") or getpass.getpass("Password (min 10 chars, upper+lower+number): ")
        problem = security.password_problem(pw)
        if problem:
            sys.exit(problem)
        existing = dbm.q("SELECT id FROM users WHERE email=?", (email,), one=True)
        if existing:
            dbm.execute("UPDATE users SET password_hash=?, active=1, role='admin' WHERE id=?", (security.hash_password(pw), existing["id"]))
            print("Updated existing administrator", email)
        else:
            dbm.execute("INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?, 'admin')", (email, name, security.hash_password(pw)))
            print("Created administrator", email)


def cmd_reset_password(a):
    app = get_app()
    with app.app_context():
        email = (a.email or input("Administrator e-mail: ")).strip().lower()
        user = dbm.q("SELECT id FROM users WHERE email=?", (email,), one=True)
        if not user:
            sys.exit("No account with that e-mail. (Use create-admin to make one.)")
        pw = os.environ.get("DOK_ADMIN_PASSWORD") or getpass.getpass("New password (min 10 chars, upper+lower+number): ")
        problem = security.password_problem(pw)
        if problem:
            sys.exit(problem)
        dbm.execute("UPDATE users SET password_hash=?, active=1 WHERE id=?", (security.hash_password(pw), user["id"]))
        dbm.execute("UPDATE password_resets SET used_at=datetime('now') WHERE user_id=? AND used_at IS NULL", (user["id"],))
        security.log_security("password_reset_cli", email)
        print("Password updated for", email)


def cmd_backup(_a):
    app = get_app()
    c = app.config
    f = bk.make_backup(c["DB_PATH"], c["BACKUP_DIR"], c["BACKUP_KEEP"], "scheduled")
    print("Backup written:", f)


def cmd_restore(a):
    app = get_app()
    c = app.config
    safety = bk.restore_backup(c["DB_PATH"], a.file, c["BACKUP_DIR"])
    print("Restored", a.file, "| safety copy of previous database:", safety)
    print("Restart the application now.")


def cmd_reindex(_a):
    app = get_app()
    with app.app_context():
        print("Indexed", search.reindex(), "entries")


def cmd_check(_a):
    app = get_app()
    with app.app_context():
        print("integrity:", dbm.q("PRAGMA integrity_check", one=True)[0])
        for t in ("users", "news", "events", "media", "leaders", "subscribers"):
            print(f"{t}:", dbm.q(f"SELECT COUNT(*) c FROM {t}", one=True)["c"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    ca = sub.add_parser("create-admin"); ca.add_argument("--email"); ca.add_argument("--name"); ca.set_defaults(fn=cmd_create_admin)
    rp = sub.add_parser("reset-password"); rp.add_argument("--email"); rp.set_defaults(fn=cmd_reset_password)
    sub.add_parser("backup").set_defaults(fn=cmd_backup)
    r = sub.add_parser("restore"); r.add_argument("file"); r.set_defaults(fn=cmd_restore)
    sub.add_parser("reindex").set_defaults(fn=cmd_reindex)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    args = p.parse_args()
    args.fn(args)
