# Free test site on PythonAnywhere
*Developer: Koayloay Nhial Phala* — for **testing only** (free accounts have small limits and the web app must be renewed about monthly). For the real site follow `GO_LIVE.md`.

Replace `USERNAME` everywhere with your PythonAnywhere username. Your test address will be `https://USERNAME.pythonanywhere.com`.

## 1. On your computer
1. Stop the site (Ctrl+C) so the database is closed properly.
2. In File Explorer, open your `dok_platform` folder, right-click the **`instance`** folder → *Send to → Compressed (zipped) folder*. This keeps all your content, photos and your admin account. (Skip this if you want a fresh start — see step 6.)

## 2. Create the account and upload
1. Sign up free at pythonanywhere.com and open the **Files** tab.
2. Upload `Dok_Community_Platform.zip` and `instance.zip` into `/home/USERNAME/`.

## 3. Unpack and install (Consoles → Bash)
```bash
unzip -q Dok_Community_Platform.zip
cd dok_platform
unzip -q ../instance.zip
mkvirtualenv dok --python=python3.12      # use the newest Python 3.10+ that your account offers
pip install "Flask>=3,<4" "Pillow>=10.4"
```

## 4. Settings file
```bash
python -c "import secrets;print(secrets.token_hex(32))"      # copy the key it prints
cp .env.example .env
nano .env
```
Set (Ctrl+O, Enter, Ctrl+X to save):
```
DOK_ENV=production
DOK_SECRET_KEY=PASTE_THE_KEY
DOK_SITE_URL=https://USERNAME.pythonanywhere.com
DOK_TRUSTED_PROXY=1
DOK_SQLITE_JOURNAL=DELETE
```

## 5. Web app
1. **Web** tab → *Add a new web app* → *Manual configuration* → the **same Python version** as above.
2. *Virtualenv*: type `dok`.
3. Click the **WSGI configuration file** link, delete everything in it and paste:
   ```python
   import sys
   path = '/home/USERNAME/dok_platform'
   if path not in sys.path:
       sys.path.insert(0, path)
   from app import create_app
   application = create_app()
   ```
4. *Static files*: URL `/static/` → directory `/home/USERNAME/dok_platform/app/static`.
5. Press the green **Reload** button and open your address.

## 6. No instance.zip? Start fresh
In the Bash console (virtualenv `dok` active, inside `dok_platform`):
```bash
python manage.py init
python manage.py create-admin
```
`init` processes all the original photos and uses a chunk of the free daily CPU allowance — if it stops half-way, wait for the next day's allowance and run it again.

## 7. Check
Home page, News, Gallery, Search; `/admin/login`; add and delete a test item; test the feedback and newsletter forms.

## Limits and tips
* Free: 1 web app, 512 MB disk, a small daily CPU allowance, and a monthly **"Run until…" button on the Web tab** that you must press or the app is switched off.
* E-mail cannot be sent from this setup, so use `python manage.py reset-password --email you@example.com` if you forget a password.
* Errors: Web tab → **Error log**. Edited a file? Press **Reload**.
* Keep photos small and don't upload large videos here; this is a preview, not the live site.
