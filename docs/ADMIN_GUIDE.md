# Administrator guide
*Developer: Koayloay Nhial Phala*

Sign in at `/admin`. Roles: **Administrator** (everything) and **Editor** (news, events, announcements, projects, football, gallery, analytics).

| Task | Where |
|---|---|
| Post news / events / announcements | Content → News/Events/Announcements → **+ New**. Status *Draft* = hidden; *Published* = live. A future date **schedules** the post. **Preview** shows drafts to you only. |
| Feature on homepage | Tick **Feature on homepage** (news/events); pin announcements |
| Upload photos & videos | Gallery → **Upload**. JPEG/PNG/WebP and MP4/WebM. Add a description (alt text) for accessibility. Use category *Football page — Moments from the pitch* for the football page grid |
| Change homepage text, images, contact, football section, footer | Website settings |
| Banner (site-wide notice) | Banners |
| Menus | Navigation (header/footer, order, show/hide) |
| Leadership | Leadership (order, photo, colours) |
| Legal pages | Legal & info pages (review the starter text!) |
| SEO titles, descriptions, share image, noindex | SEO manager |
| WhatsApp button | Website settings → Contact → WhatsApp number (digits only) |
| Developer portfolio link | Website settings → Developer credit |
| Subscribers / feedback / registrations | People section (export CSV) |
| Maintenance mode | System & About, or Website settings |
| Create more admins/editors | Administrators |
| Forgot your password | Sign-in page → **Forgot your password?** → a one-time link (valid 60 min) is e-mailed. Needs e-mail (SMTP) settings in `.env`; without them ask the server manager to run `python manage.py reset-password --email you@example.com` |

**Good practice:** write alt text; keep summaries under ~160 characters; get consent before publishing identifiable photos (see the Media Policy page); delete old registrations after events; never share your password.

**Content formatting:** blank line = new paragraph; `## Heading`; `- ` bullet items. HTML is not allowed (it is escaped for safety).
