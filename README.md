# Dok Community Association — Official Website Platform

The original Dok Community Association website (design, identity and content preserved) rebuilt as a complete,
database-driven platform: admin dashboard, secure photo/video uploads, internal search, SEO foundation, PWA,
analytics, privacy tooling, backups and documentation.

> **Designed & Developed by Koayloay Nhial Phala** — Website author / developer.
> (Developer credit is kept separate from the Association's ownership, leadership and official information.)

## Quick start (development)

```bash
python3 -m venv venv && source venv/bin/activate     # Windows: python -m venv venv  then  venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py init                      # creates the database and loads the ORIGINAL site content (≈15 s: optimises images)
python manage.py create-admin              # create your administrator account
python -m flask --app wsgi run --port 8000
```
Open http://localhost:8000 and the admin at http://localhost:8000/admin/login.

Run the tests: `python -m pytest tests -q` (72 tests).

## What's included

| Area | Highlights |
|---|---|
| Original design | CSS and markup preserved verbatim in `app/static/css/site.css` and the templates; original text, names, photos and videos seeded into the database |
| Admin dashboard | News, events, announcements, projects, football, gallery, leadership, legal pages, banners, navigation, footer & homepage text, settings, SEO manager, subscribers, feedback, registrations, analytics, users, logs, backups, system health |
| Search | SQLite FTS5 across news, events, announcements, projects, leadership, football, photos, videos and pages; live suggestions, categories, filters, pagination, highlighting, helpful no-results page; published content only |
| SEO | Clean URLs, per-page titles/descriptions, canonical, Open Graph & Twitter cards, JSON-LD (Organization, WebSite, NewsArticle, Event, BreadcrumbList), auto-updating sitemap.xml, robots.txt, Google/Bing verification, noindex controls |
| Media | Content-checked uploads, EXIF/GPS stripping, responsive WebP/AVIF, lazy loading, range-request video, lightbox |
| Engagement | Newsletter/announcement subscriptions with consent, event registration, feedback form, WhatsApp button, share buttons — honeypot + time trap + rate limits |
| PWA | Manifest, icons, service worker with careful caching (never admin/API/private data) |
| Analytics | Cookie-free first-party analytics (no IPs stored, DNT honoured) + optional GA4 behind consent |
| Operations | Maintenance mode, error log, activity & security logs, automated backups, restore tooling |

## Documentation
`docs/` — Architecture, Deployment, Admin Guide, Backup & Restore, Security, SEO & Analytics, Accessibility,
Privacy & Uganda data-protection checklist, Developer notes.

## Things to confirm before launch
1. Set `DOK_SECRET_KEY`, `DOK_SITE_URL`, HTTPS (see `docs/DEPLOYMENT.md`).
2. Replace the starter legal texts after review (`docs/PRIVACY_AND_COMPLIANCE.md`).
3. Provide the official **developer portfolio URL** (Admin → Website settings → Developer credit). None has been invented.
4. Check the contact phone/WhatsApp number carried over from the original site (`+256 91852083` has 8 digits after the country code; Ugandan numbers normally have 9).
5. Add Facebook / YouTube / X links in settings if the Association has them (icons are hidden while blank).

**Putting it on the internet:** see `docs/GO_LIVE.md` (step-by-step) and `docs/DEPLOYMENT.md` (reference).
