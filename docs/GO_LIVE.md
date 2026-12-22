# Put the DOK website on the internet — step by step
*Developer: Koayloay Nhial Phala*

This puts **both** the public site and the admin dashboard on one server. The dashboard is the same website at `https://yourdomain/admin/login`.

> Plain "shared hosting" (cheap cPanel plans) usually **cannot** run this app. You need a small **Linux server (VPS)** with Ubuntu. Any provider works (DigitalOcean, Hetzner, Contabo, Vultr, Linode, AWS Lightsail…). Minimum: **1 vCPU, 2 GB RAM, 40 GB disk, Ubuntu 22.04 or 24.04**. Cost is typically a few US dollars per month.

## What you need before you start
- A server (VPS) with its **IP address** and root password or SSH key.
- A **domain name** (e.g. `dokcommunity.org`) bought from any registrar.
- The project zip `Dok_Community_Platform.zip` on your Windows computer.

---
## Step 1 — Point the domain to the server
In your domain registrar's DNS settings create two **A records**:

| Type | Name | Value |
|---|---|---|
| A | `@` | your server IP |
| A | `www` | your server IP |

DNS can take from a few minutes up to a few hours to spread. You can continue meanwhile.

## Step 2 — Connect to the server (from Windows PowerShell)
```powershell
ssh root@YOUR_SERVER_IP
```
Type `yes` the first time and enter the password. You are now typing on the server.

## Step 3 — Update, install software, firewall, app user
Run these on the server, one block at a time:
```bash
apt update && apt -y upgrade
apt -y install python3-venv python3-pip nginx certbot python3-certbot-nginx ffmpeg unzip ufw
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
adduser --disabled-password --gecos "" dok
```

## Step 4 — Upload the project
Open a **second** PowerShell window **on your computer** (not the server), go to where the zip is, and run:
```powershell
cd $HOME\Downloads
scp Dok_Community_Platform.zip root@YOUR_SERVER_IP:/root/
```
Back on the **server**:
```bash
mkdir -p /srv && cd /srv
unzip -q /root/Dok_Community_Platform.zip
chown -R dok:dok /srv/dok_platform
```

## Step 5 — Install the app
```bash
cd /srv/dok_platform
sudo -u dok python3 -m venv venv
sudo -u dok ./venv/bin/pip install -r requirements.txt
```

## Step 6 — Configure it (`.env`)
```bash
python3 -c "import secrets;print(secrets.token_hex(32))"     # copy the long text it prints
cp .env.example .env
nano .env
```
Set these four lines (use your real domain and the key you just generated):
```
DOK_ENV=production
DOK_SECRET_KEY=PASTE_THE_LONG_KEY_HERE
DOK_SITE_URL=https://yourdomain.org
DOK_TRUSTED_PROXY=1
```
Save with **Ctrl+O, Enter**, exit with **Ctrl+X**. Then lock the file:
```bash
chown dok:dok .env && chmod 600 .env
```
> Keep the secret key private and **save a copy somewhere safe** (password manager). Never put it in WhatsApp/email.

## Step 7 — Create the database and your admin account
```bash
cd /srv/dok_platform
sudo -u dok ./venv/bin/python manage.py init
sudo -u dok ./venv/bin/python manage.py create-admin
```
`init` loads all the original DOK content (about 10 seconds). `create-admin` asks for **your** email and a **strong password** (10+ characters, upper + lower case + number). No default password exists.

*(Optional: if you already added content on your own computer and want to keep it, copy your local `instance` folder to `/srv/dok_platform/instance` instead of running `init`, then `chown -R dok:dok /srv/dok_platform/instance`.)*

## Step 8 — Run it as a service (starts automatically, restarts if it crashes)
```bash
cp /srv/dok_platform/deploy/dok.service /etc/systemd/system/dok.service
systemctl daemon-reload
systemctl enable --now dok
systemctl status dok --no-pager        # should say "active (running)"
curl http://127.0.0.1:8000/healthz     # should print {"status":"ok"...}
```

## Step 9 — nginx (the public web server)
```bash
cp /srv/dok_platform/deploy/nginx.conf /etc/nginx/sites-available/dok
nano /etc/nginx/sites-available/dok          # replace every example.org with your domain
ln -s /etc/nginx/sites-available/dok /etc/nginx/sites-enabled/dok
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```
Visit `http://yourdomain.org` — the site should appear (without the padlock yet).

## Step 10 — Free HTTPS certificate (padlock)
The domain must already point to the server (Step 1).
```bash
certbot --nginx -d yourdomain.org -d www.yourdomain.org
```
Enter your email, accept the terms, and choose to **redirect HTTP to HTTPS** if asked. Certificates renew automatically. **HTTPS is required** — the admin login cookie is marked *Secure* and will not work over plain HTTP.

## Step 11 — Turn on daily backups
```bash
sudo -u dok crontab -e         # choose nano if asked, paste the line below, save
```
```
0 2 * * *  cd /srv/dok_platform && ./venv/bin/python manage.py backup >> instance/logs/backup.log 2>&1
```
Also **download a backup regularly to your own computer or cloud drive** (Admin → Backups). A backup kept only on the same server is not safe if the server is lost. Many VPS providers offer paid automatic snapshots — worth enabling.

---
## Step 12 — Final check (do all of these)
- [ ] `https://yourdomain.org` loads with a padlock; `http://` redirects to `https://`.
- [ ] Home, News, Events, Football, Gallery, Leadership, Search all open; videos play.
- [ ] `https://yourdomain.org/admin/login` — log in; the dashboard opens.
- [ ] Publish a test news item, see it on the site, then delete it (the new confirmation box appears).
- [ ] Admin → **System & About** shows no warnings.
- [ ] `https://yourdomain.org/sitemap.xml` and `/robots.txt` show your real domain.
- [ ] Test the newsletter form and the feedback form from your phone.
- [ ] Share the link in WhatsApp — the preview card should show the DOK logo/image.

## Step 13 — First things to do in the admin
1. **Website settings**: confirm phone, email, WhatsApp number, Facebook/YouTube/X links, and your **Developer credit** portfolio URL (leave empty if none).
2. **Legal & info pages**: review/edit Privacy, Terms, Cookies, Media and Data Protection text (get leadership — ideally a lawyer — to approve).
3. **SEO manager**: fill any pages flagged "missing description"; paste the **Google** and **Bing verification** codes in settings after adding the site in Google Search Console and Bing Webmaster Tools, then submit `https://yourdomain.org/sitemap.xml`.
4. **Administrators**: create separate **Editor** accounts for other people — don't share your login.
5. **Recommended:** add the SMTP e-mail settings (`DOK_SMTP_*`) to `.env` and run `systemctl restart dok`. This switches on the **Forgot your password?** e-mail and confirmed newsletter sign-ups. Without SMTP, reset a password with `sudo -u dok ./venv/bin/python manage.py reset-password --email you@example.com`.
6. Optional: add a **Google Analytics (GA4)** ID in Website settings.

---
## Updating the site later
Upload the new zip, then:
```bash
cd /srv && cp -a dok_platform dok_platform.old     # quick safety copy
unzip -qo /root/NEW_ZIP.zip && chown -R dok:dok dok_platform
cd dok_platform && sudo -u dok ./venv/bin/pip install -r requirements.txt
systemctl restart dok
```
(`.env` and `instance/` are never overwritten by the zip because they are not inside it.)

## If something goes wrong
| Problem | Look here |
|---|---|
| Site shows "502 Bad Gateway" | `systemctl status dok` and `journalctl -u dok -n 50 --no-pager` |
| nginx error after editing | `nginx -t` shows the exact line |
| Can't log in to admin over HTTP | You must use `https://` |
| "DOK_SECRET_KEY must be set" | `.env` missing or the key line is empty/short (needs 32+ characters) |
| Upload fails for big videos | nginx `client_max_body_size` and `DOK_MAX_VIDEO_MB` must both be large enough |
| Forgot admin password | Use **Forgot your password?** on the sign-in page (needs SMTP), or `sudo -u dok ./venv/bin/python manage.py reset-password --email you@example.com` |
| Site down / restore | See `docs/BACKUP_AND_RESTORE.md` |

## Honest security notes
The app has strong protection (hashed passwords, login lockout, CSRF, secure uploads, security headers, HTTPS-only cookies, activity and security logs). It does **not** yet have two-factor login — use long, unique passwords for administrators. Keep the server updated (`apt update && apt upgrade` monthly), keep SSH on keys/strong passwords, and review **Admin → Logs** from time to time.
