# Architecture
*Technical documentation — Developer: Koayloay Nhial Phala*

**Stack:** Python 3.10+, Flask 3, SQLite (WAL mode, FTS5), Pillow, Jinja2 templates, vanilla JS. No front-end build step.

```
app/
  __init__.py   application factory, error handlers, maintenance mode, gzip, template globals
  config.py     environment-driven config; developer attribution constants
  db.py         connection, schema loader, settings store, content-version cache, slugs
  schema.sql    all tables (users, content, media, subscribers, analytics, logs, FTS index)
  security.py   sessions, CSRF, login throttling, spam checks, security headers, pseudonymous hashes
  media.py      upload validation, re-encoding, responsive variants, <picture> helper
  content.py    "publicly visible" rules (one definition shared by pages/search/sitemap), text renderer
  search.py     FTS5 index rebuild + query, suggestions, safe highlighting
  seo.py        meta/OG/JSON-LD builders, sitemap, robots
  analytics.py  cookie-free hit recording and reports
  backup.py     online SQLite backup, pruning, verified restore
  public.py     visitor routes      admin.py  dashboard (generic CRUD registry)      api.py  JSON endpoints
  seed.py       loads ORIGINAL site content and media on first run
  static/       site.css (original design, verbatim), extras.css, admin.css, JS, service worker, icons
  templates/    public pages, partials, admin/, errors/
manage.py       init, create-admin, backup, restore, reindex, check
```

## Key design decisions
* **Original design preserved.** The single-file site was split: the original CSS is untouched; the homepage template reproduces the original markup, now fed from the database. New components live in `extras.css` and follow the original colour tokens, including dark mode.
* **One visibility rule.** `content.VISIBLE` (status = published and publish date reached) is used by public pages, the sitemap and the search index, so drafts and scheduled posts cannot leak anywhere.
* **Search index** is rebuilt after every admin change (cheap at community scale) and only contains public rows — users, subscribers, feedback and registrations are never indexed.
* **Sitemap is generated per request** from the database, so it updates the instant content is published, edited or removed.
* **Generic admin engine.** `admin.ENTITIES` declares fields once; list/edit/delete/publish/upload, validation, activity logging, search re-indexing and cache invalidation come for free. Adding a content type = one dictionary entry + one table.
* **Cache.** Hot public queries are cached per process, keyed by a `content_version` stored in the DB, so all gunicorn workers invalidate together.
* **Uploads** live in `instance/uploads` (outside `static/`), served through `/media/` (long-lived immutable cache) or directly by nginx.

## Data model (summary)
`users, settings, news, events, announcements, projects, leaders, football, media, pages, banners, nav_items, subscribers, feedback, event_registrations, seo_meta, page_views, engagement, activity_log, security_events, error_events, backups, search_index (FTS5)`.

## Adding a feature
1. Add the table to `schema.sql` (use `CREATE TABLE IF NOT EXISTS`; add `ALTER TABLE` notes to a migration file if upgrading live data).
2. Add an entry to `ENTITIES` in `admin.py`.
3. Add public routes/templates, extend `search.reindex()` and `seo.sitemap_entries()`.
4. Add tests in `tests/`.
