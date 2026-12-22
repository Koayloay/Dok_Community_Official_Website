# Security
*Developer: Koayloay Nhial Phala*

| Control | Implementation |
|---|---|
| Passwords | scrypt hashes; minimum 10 chars with mixed case + number; no default accounts (created via CLI) |
| Sessions | Signed, HttpOnly, SameSite=Lax, Secure in production; 8 h lifetime, 2 h idle timeout; session reset on login |
| CSRF | Token required on every POST (forms and the analytics beacon) |
| Brute force | 5 failures/e-mail or 10/IP per 15 min → temporary block; all attempts in the security log; constant-time dummy hash for unknown users |
| Password reset | One-time token (256-bit random, only its SHA-256 hash stored), 60-minute expiry, same answer for unknown e-mails (no account discovery), limits of 5 requests/hour per connection and 3 links/hour per account, all steps logged; CLI fallback `manage.py reset-password` |
| Roles | Admin/Editor enforced server-side on every route; denied attempts logged |
| Uploads | Validated by content (Pillow decode / video magic bytes), extension and MIME from the client ignored, random file names, size limits, SVG/HTML/executables rejected, images re-encoded (strips EXIF/GPS and payloads) |
| Injection | Parameterised SQL everywhere; table names from fixed allow-lists; FTS input tokenised; Jinja autoescape; content text is escaped, not trusted HTML |
| XSS | CSP (`default-src 'self'`, no inline scripts), nosniff, referrer policy, permissions policy, X-Frame-Options |
| Spam | Honeypot field, minimum fill time, per-IP hourly limits, consent required |
| Privacy | IPs are never stored — only HMAC hashes; analytics have no cookies; DNT/GPC honoured |
| CSV export | Formula-injection neutralised |
| Redirects | `next` parameter restricted to same-site paths |
| Admin pages | `Cache-Control: no-store`, `X-Robots-Tag: noindex`, excluded from service worker and sitemap |
| Errors | Custom 404/500; stack traces stored in the admin log only; optional Sentry |
| Operations | Activity log, security log, backups, maintenance mode |

## Hardening checklist for the live server
HTTPS only (HSTS is sent in production) · firewall allow 22/80/443 · SSH keys only · `.env` and `instance/` mode 600/700 owned by the app user · keep OS and `pip` packages updated · rotate `DOK_SECRET_KEY` only if compromised (it signs out all users) · review the Security log weekly · limit administrators to people who need access.

**Known limits:** single-server SQLite (fine for this scale; migrate to PostgreSQL if traffic grows large); no two-factor authentication yet (recommended future addition); rate limits are per-IP hashes behind your proxy (`DOK_TRUSTED_PROXY=1`).
