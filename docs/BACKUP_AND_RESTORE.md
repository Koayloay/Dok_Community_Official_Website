# Backup & restoration
*Developer: Koayloay Nhial Phala*

## What to protect
1. **Database** `instance/dok.sqlite3` — all content, users, subscribers, settings.
2. **Uploads** `instance/uploads/` — photos and videos.
3. `.env` (store separately and securely — it holds the secret key).

## Backups
* **Automatic:** cron `python manage.py backup` nightly (see `deploy/backup.cron`). Uses SQLite's online backup API — safe while the site runs. Gzipped, `chmod 600`, newest `DOK_BACKUP_KEEP` (default 14) retained.
* **Manual:** Admin → Backups → *Create backup now* (and download).
* **Status:** Admin → System & About shows the age of the last backup (warns after 48 h).
* **Off-site:** copy `instance/backups` and `instance/uploads` to another machine/cloud nightly (rsync example in the cron file). A backup on the same disk is not a real backup.

## Restore procedure
1. Put the site in maintenance mode (or stop the service): `systemctl stop dok`.
2. Choose the backup: `ls instance/backups`.
3. `./venv/bin/python manage.py restore instance/backups/dok-YYYYMMDD-HHMMSS-scheduled.sqlite3.gz`
   * The backup is decompressed to a temporary file and **integrity-checked first**; if it is corrupt the live database is left untouched.
   * A safety copy of the current DB is saved as a `pre-restore` backup.
4. Restore the `uploads` folder from your copy if files are missing.
5. `./venv/bin/python manage.py reindex` then `systemctl start dok`.
6. Check `/healthz`, sign in, open the homepage and latest news.

## Disaster recovery test
Every quarter restore the latest backup onto a spare machine and confirm the site loads. An untested backup is a hope, not a plan.
