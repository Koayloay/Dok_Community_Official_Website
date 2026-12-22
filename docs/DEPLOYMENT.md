# Deployment (Ubuntu VPS example)
> **New to servers? Follow the beginner step-by-step guide: [GO_LIVE.md](GO_LIVE.md).** This page is the short technical reference.

*Developer: Koayloay Nhial Phala*

1. **Server:** Ubuntu 22.04+, a domain pointing at it, ports 80/443 open. `sudo apt install python3-venv nginx ffmpeg certbot python3-certbot-nginx`.
   (ffmpeg is optional — it creates video poster frames.)
2. **Code:** copy the project to `/srv/dok_platform`, create user `dok`, then
   ```bash
   cd /srv/dok_platform && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
   cp .env.example .env && chmod 600 .env
   ```
3. **Edit `.env`:** `DOK_ENV=production`, `DOK_SECRET_KEY=<64 random hex chars>`, `DOK_SITE_URL=https://yourdomain`, `DOK_TRUSTED_PROXY=1`, `DOK_SECURE_COOKIES=1`.
4. **Initialise:** `./venv/bin/python manage.py init && ./venv/bin/python manage.py create-admin`
5. **Service:** install `deploy/dok.service` → `systemctl enable --now dok`.
6. **nginx + HTTPS:** install `deploy/nginx.conf` (edit domain), `certbot --nginx`.
7. **Backups:** install `deploy/backup.cron` (daily DB backup + uploads copy).
8. **Search engines:** Admin → Website settings → paste Google/Bing verification codes; submit `https://yourdomain/sitemap.xml` in Search Console and Bing Webmaster Tools.
9. **Smoke test:** `/healthz` returns `{"status":"ok"}`; sign in; publish a test news item; check `/sitemap.xml`; run Lighthouse.

### Docker alternative
`docker build -t dok . && docker run -d -p 8000:8000 -v dok_data:/data -e DOK_SECRET_KEY=... -e DOK_SITE_URL=https://yourdomain -e DOK_TRUSTED_PROXY=1 dok`, then `docker exec -it <c> python manage.py create-admin`.

### Updating
Copy new code, `./venv/bin/pip install -r requirements.txt`, `systemctl restart dok`. Schema creation is idempotent; read release notes for any `ALTER TABLE` steps. Take a backup first.

### Performance notes
Static files and uploads carry 1-year immutable cache headers (names are versioned/random). Images ship as AVIF/WebP with `srcset`, lazy loading and explicit dimensions to protect Core Web Vitals (LCP/CLS). nginx gzip is enabled; the app also gzips if no proxy does. Videos use `preload="none"` + range requests; for heavy video traffic consider a CDN.
