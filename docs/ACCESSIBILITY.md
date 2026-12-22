# Accessibility (WCAG 2.2 AA approach)
*Developer: Koayloay Nhial Phala*

Skip link; semantic landmarks (`header/nav/main/footer`), one `h1` and ordered headings; keyboard-operable menu, search (with `/` shortcut, arrow-key suggestions, Esc), gallery filters and lightbox (focus trap, arrow keys, Esc, focus return); visible gold focus rings; `aria-expanded/current/pressed/live` where needed; labelled form fields with errors in text; alt text required fields in admin; sufficient colour contrast in the green/gold palette (light & dark modes); `prefers-reduced-motion` respected; tap targets ≥ 40 px; responsive text zoom to 200 %; consent and honeypot do not block assistive tech.

**Please verify with real tools before launch:** axe DevTools / Lighthouse accessibility audit, keyboard-only walkthrough, a screen reader (NVDA/VoiceOver), and a contrast check of any colours you add in the admin. Automated tools find only part of the issues.
