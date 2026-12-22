# Developer & attribution
**Website author / developer: KOAYLOAY NHIAL PHALA**

Attribution appears in: website footer ("Designed & Developed by Koayloay Nhial Phala", linking to `/credits` — or to the developer's official website once its URL is entered in Admin → Website settings → Developer credit), `/credits` page, HTML `<meta name="author">`, JSON-LD `WebSite.creator`, this documentation set, the README, source file headers and Admin → System & About.

No email address, phone number, portfolio URL or social media account has been invented. The credit is kept separate from the Association's ownership, leadership and organisational data (stored in the database, edited by the Association's administrators).

Constants live in `app/config.py` (`DEVELOPER_NAME`, `DEVELOPER_CREDIT`).

## Testing
`python -m pytest tests -q` — 65 automated tests covering: original content, search privacy (drafts, scheduled, personal data, XSS), sitemap/robots updates, SEO overrides, auth, lockout, CSRF, roles, uploads (EXIF stripping, malicious files, size, range requests), forms (consent, honeypot, rate limit, capacity), analytics privacy, maintenance mode, backups/restore (including corrupt backups), PWA rules, compression/caching, accessibility markers and every admin page.
