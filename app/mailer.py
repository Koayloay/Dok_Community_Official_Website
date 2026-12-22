"""E-mail through any normal SMTP account (Gmail, Zoho, Brevo, the hosting company's mail server...).

Used for the administrator password reset and the newsletter confirmation. When e-mail is not configured
every function is a safe no-op, so the site keeps working.
"""
import html
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

from flask import current_app


def configured():
    c = current_app.config
    return bool(c["SMTP_HOST"] and c["SMTP_FROM"])


def _connect(c):
    mode = (c.get("SMTP_SECURITY") or "").lower()
    if mode not in ("ssl", "starttls", "none"):
        mode = "ssl" if int(c["SMTP_PORT"]) == 465 else "starttls"
    ctx = ssl.create_default_context()
    if mode == "ssl":
        s = smtplib.SMTP_SSL(c["SMTP_HOST"], c["SMTP_PORT"], timeout=20, context=ctx)
    else:
        s = smtplib.SMTP(c["SMTP_HOST"], c["SMTP_PORT"], timeout=20)
        s.ehlo()
        if mode == "starttls":
            s.starttls(context=ctx)
            s.ehlo()
    if c["SMTP_USER"]:
        s.login(c["SMTP_USER"], c["SMTP_PASSWORD"])
    return s


def send_checked(to, subject, text, html_body=None):
    """Send one message. Returns (True, "") or (False, short reason)."""
    if not configured():
        return False, "E-mail is not set up on this server."
    c = current_app.config
    sender = c["SMTP_FROM"]
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg["Date"] = formatdate(localtime=False)
    domain = parseaddr(sender)[1].rpartition("@")[2] or "localhost"
    msg["Message-ID"] = make_msgid(domain=domain)
    msg["X-Auto-Response-Suppress"] = "All"
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    try:
        with _connect(c) as s:
            s.send_message(msg)
        return True, ""
    except smtplib.SMTPAuthenticationError:
        current_app.logger.warning("SMTP login was refused")
        return False, "The mail server refused the user name or password."
    except (smtplib.SMTPException, OSError) as e:
        current_app.logger.warning("SMTP send failed: %s", e.__class__.__name__)
        return False, "Could not reach the mail server. Check the host, port and security setting."


def send(to, subject, body):
    return send_checked(to, subject, body)[0]


def button_mail(site, heading, lines, button_text=None, link=None, footer=""):
    """Plain-text and simple HTML versions of the same message (tables and inline styles, so mail apps show it properly)."""
    text = heading + "\n\n" + "\n\n".join(lines)
    if link:
        text += f"\n\n{button_text}:\n{link}"
    if footer:
        text += "\n\n" + footer
    e = html.escape
    body = "".join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.55;color:#26332b">{e(x)}</p>' for x in lines)
    btn = (f'<p style="margin:22px 0"><a href="{e(link)}" style="background:#1b4332;color:#ffffff;text-decoration:none;padding:12px 22px;'
        f'border-radius:6px;font-weight:600;font-size:15px;display:inline-block">{e(button_text)}</a></p>'
        f'<p style="margin:0 0 14px;font-size:12px;color:#5b6b61;word-break:break-all">If the button does not work, copy this address into your browser:<br>{e(link)}</p>') if link else ""
    foot = f'<p style="margin:18px 0 0;font-size:12px;line-height:1.5;color:#5b6b61">{e(footer)}</p>' if footer else ""
    page = (f'<!doctype html><html><body style="margin:0;background:#f3f1ea;padding:24px 12px;font-family:Arial,Helvetica,sans-serif">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">'
            f'<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:8px">'
            f'<tr><td style="background:#1b4332;color:#ffffff;padding:16px 24px;font-size:17px;font-weight:700;border-radius:8px 8px 0 0">{e(site)}</td></tr>'
            f'<tr><td style="padding:24px"><h1 style="margin:0 0 16px;font-size:20px;color:#1b4332">{e(heading)}</h1>{body}{btn}{foot}</td></tr>'
            f'</table></td></tr></table></body></html>')
    return text, page
