# Setting up e-mail (password reset and newsletter)

The website sends e-mail for two things: the administrator **password reset link** and the **newsletter confirmation**. Without e-mail settings the site still works, but reset links cannot be e-mailed (use `python manage.py reset-password --email you@example.org` instead).

## What you need
An e-mail account that allows sending through SMTP. Any of these work:

| Provider | Host | Port | Security |
|---|---|---|---|
| Gmail | `smtp.gmail.com` | 587 | starttls |
| Zoho Mail | `smtp.zoho.com` | 587 | starttls |
| Brevo (free plan) | `smtp-relay.brevo.com` | 587 | starttls |
| Your hosting company's mailbox | see their help page | 587 or 465 | starttls or ssl |

Check the provider's own help page for the current host name and limits.

## Gmail (simplest)
1. Use a Gmail address that belongs to the Association, not a personal one.
2. In the Google account, turn on **2-Step Verification**, then create an **App password** (Google account, Security, App passwords). Use that 16-character password below, never the normal Gmail password.
3. Add these lines to the `.env` file:
```
DOK_SMTP_HOST=smtp.gmail.com
DOK_SMTP_PORT=587
DOK_SMTP_SECURITY=starttls
DOK_SMTP_USER=yourassociation@gmail.com
DOK_SMTP_PASSWORD=the-16-character-app-password
DOK_SMTP_FROM=DOK Community <yourassociation@gmail.com>
```
4. Restart the site (PythonAnywhere: Web tab, **Reload**; server: `systemctl restart dok`).
5. Sign in to the admin, open **System & About**, and press **Send me a test e-mail**. Check the inbox and the spam folder.

## PythonAnywhere free account
Free accounts can only reach a short list of internet addresses. According to PythonAnywhere's own help page, `smtp.gmail.com` is one exception, so the Gmail settings above work there. Other mail servers usually do not on the free plan. See https://www.pythonanywhere.com/wiki/SMTPForFreeUsers.

## If the test e-mail fails
* "refused the user name or password": for Gmail use the app password, not the normal password; check there are no spaces or quotes.
* "Could not reach the mail server": check host, port and the `DOK_SMTP_SECURITY` value (587 = starttls, 465 = ssl).
* The message arrives in spam: ask people to mark it as "not spam". A sending address on your own domain (with SPF and DKIM set up at the domain provider) is delivered most reliably.

## How the reset works
1. On the sign-in page, **Forgot your password?**, enter the administrator e-mail.
2. A message with a one-time link arrives. The link works once and expires after 60 minutes. Only a fingerprint of the link is stored on the server.
3. The page always shows the same answer, whether or not the address belongs to an administrator, so nobody can find out which addresses are administrators.
4. After the password is changed, a confirmation message is sent to the same address.
