"""Seed the database with the ORIGINAL website content and media.

Nothing here is invented: every text, name, caption and image comes from the
original Dok Community Association website. Legal pages are starter templates
that the association should review.
"""
from pathlib import Path

from . import db as dbm
from . import media, search

ASSETS = Path(__file__).resolve().parent.parent / "seed_assets"

LEADERS = [
    ("Chairperson", "Mr. Salam Koang Biel Kueth", "Leads the association with accountability and a vision of collective empowerment for the Dok community.", "leader-chairperson.jpg", "#1b4332", "", "", 0),
    ("Deputy Chairperson", "Ms. Nyaruach Riel Chath Obang", "Supports the Chairman in strategic direction and ensures inclusive representation across all members.", "leader-deputy-chair.jpg", "#7c3aed", "#ede9fe", "#7c3aed", 0),
    ("Secretary General", "Mr. Laat Gatlier Gai Chuol", "Oversees administrative and organisational operations and coordinates all departmental activities.", "leader-secretary-general.jpg", "#a8763e", "#fef3c7", "#a8763e", 0),
    ("Finance Secretary", "Ms. Rebecca Nyalieth Gatmai Garang", "Responsible for financial oversight, resource mobilisation, and responsible governance of community funds.", "leader-finance-secretary.jpg", "#2d6a4f", "", "", 0),
    ("Deputy Finance Secretary", "Mr. Lam Beliew Bichiok Jock", "Assists in financial management, budgeting, and accountability reporting to support the Treasurer.", "leader-deputy-finance.jpg", "#2d6a4f", "", "", 0),
    ("Information Secretary", "Mr. Goar Joseph Gai Chany", "Leads communications, cultural preservation, and educational outreach programmes for the community.", "leader-information-secretary.jpg", "#dc2626", "#fee2e2", "#dc2626", 0),
    ("Deputy Information Secretary", "Ms. Grace Nyabol Gatley Wan", "Supports information management, cultural activities coordination, and community education initiatives.", "leader-deputy-information.jpg", "#2d6a4f", "", "", 0),
    ("Women Chairlady", "NyaKume Chan Makuach", "Leads and represents the women's wing of the Dok community, championing women's welfare and participation.", "leader-women-chairlady.jpg", "#2d6a4f", "#fce7f3", "#be185d", 0),
    ("Deputy Finance for Women", "NyaWura Nhial Phala", "Supports financial management and resource mobilisation for women's programs within the Dok community.", "leader-deputy-finance-women.jpg", "#2d6a4f", "#fce7f3", "#be185d", 0),
    ("Executive Committee", "Executive Committee Members", "A dedicated team of elected members who support all areas of community governance, planning, and delivery of programs across the Dok community in Uganda.", "executive-committee.jpg", "#0f766e", "#ccfbf1", "#0f766e", 1),
]

GIRLS_BOARD = [  # (position, name, photo file)
    ("Secretary General", "Nyachang Reel Wuor", "girls-nyachang-reel-wuor.jpg"),
    ("Vice Secretary General", "Nyanen Minrew Machar", "girls-nyanen-minrew-machar.jpg"),
    ("Secretary of Finance", "Nyajime Tuong Wie", "girls-nyajime-tuong-wie.jpg"),
    ("Vice Secretary of Finance", "Nyalong William Chuol", "girls-nyalong-william-chuol.jpg"),
    ("Vice Secretary of Information, Culture and Sport", "Nyamanga Gatjuat Jal", "girls-nyamanga-gatjuat-jal.jpg"),
    ("Advisor", "Nyadak Mamouk Thiech", "girls-nyadak-mamouk-thiech.jpg"),
    ("Advisor", "Nyaluak Tioug Gatluak", "girls-nyaluak-tioug-gatluak.jpg"),
    ("Member", "Nyakandey Gany Chat", "girls-nyakandey-gany-chat.jpg"),
    ("Member", "Nyayang Jouy Koang", "girls-nyayang-jouy-koang.jpg"),
]


def _insert_girls_board(conn):
    start = (conn.execute("SELECT COALESCE(MAX(sort_order),0) FROM leaders").fetchone()[0] or 0) + 1
    for i, (role, name, f) in enumerate(GIRLS_BOARD):
        rel, *_ = media.process_image_file(ASSETS / f, "images")
        conn.execute("INSERT INTO leaders(name,role,bio,photo,accent,role_bg,role_color,board,sort_order) VALUES (?,?,?,?,?,?,?,'girls',?)",
                    (name, role, "Serves on the Girls' Board of the Dok community.", rel, "#be185d", "#fce7f3", "#be185d", start + i))


PROJECTS = [
    ("Community Library Project", "Supporting education for children and youth through access to books and learning resources within the community.", "fa-solid fa-book", "TARGET: 1,000 BOOKS", ""),
    ("Orphan Support Program", "Providing education and welfare assistance to vulnerable children, ensuring they have the support they need to thrive and grow.", "fa-solid fa-seedling", "", ""),
    ("Youth Development & Sports", "Promoting sports, leadership skills, and talent development among young members of the Dok community in Uganda.", "fa-solid fa-futbol", "", ""),
    ("Community Welfare", "Supporting families during celebrations and difficult times, strengthening the bonds and solidarity within our community.", "fa-solid fa-house", "", ""),
    ("News & Events", "Fundraising campaigns, annual general meetings, cultural celebrations and community announcements.", "fa-solid fa-bullhorn", "", "Fundraising campaigns\nAnnual general meetings\nCultural celebrations\nCommunity announcements"),
]

# (file, kind, category, title, alt)
GALLERY = [
    ("gal-gathering.jpg", "photo", "community", "Community Gathering", "Community gathering"),
    ("gal-event.jpg", "photo", "community", "Community Event", "Community event"),
    ("video-mama-dok.mp4", "video", "video", "Mama Dok – Community Video", "Mama Dok community video"),
    ("video-nyier-dok.mp4", "video", "video", "Nyier Dok – Community Video", "Nyier Dok community video"),
    ("gal-members-green.jpg", "photo", "community", "DOK Community Members", "Community members in matching DOK green t-shirts"),
    ("gal-meeting.jpg", "photo", "community", "Community Meeting", "Community meeting"),
    ("gal-football-victory.jpg", "photo", "football", "Football Tournament Victory", "Football team celebrating a tournament victory with the trophy"),
    ("gal-celebration.jpg", "photo", "leadership", "Community Celebration", "Guests speaking at a community celebration"),
    ("gal-womens-group.jpg", "photo", "culture", "Dok Women's Group", "Dok Women's Group members in green traditional dress at a community event"),
    ("gal-recognition.jpg", "photo", "community", "Community Recognition", "Community member holding a framed portrait during an event"),
    ("gal-light-moments.jpg", "photo", "leadership", "Light Moments on Stage", "Association members sharing a light moment on stage"),
    ("gal-cultural-address.jpg", "photo", "culture", "Cultural Program Address", "A speaker addresses the community with the cultural group in green behind her"),
    ("gal-addressing.jpg", "photo", "leadership", "Addressing the Gathering", "A member addresses the gathering on the microphone"),
    ("gal-guest.jpg", "photo", "community", "A Guest at the Celebration", "A community member at the celebration"),
    ("gal-cultural-program.jpg", "photo", "culture", "Cultural Program", "A speaker addresses the community during the cultural program"),
    ("gal-leaders-podium.jpg", "photo", "leadership", "Leaders Address the Community", "Leaders standing together at the podium addressing the community"),
    ("gal-waving-colours.jpg", "photo", "culture", "Waving Our Colours", "A woman waving a green flag during a cultural performance"),
    ("gal-guest-seated.jpg", "photo", "community", "A Guest at the Celebration", "A guest seated at the celebration"),
    ("gal-leader-crowd.jpg", "photo", "leadership", "A Leader Addresses the Crowd", "A leader addresses the crowd on the microphone"),
    ("gal-two-members.jpg", "photo", "community", "Community Members Together", "Two community members standing together"),
    ("gal-two-leaders.jpg", "photo", "leadership", "Celebrating Together on Stage", "Two leaders celebrating together on stage"),
    ("gal-guest-evening.jpg", "photo", "community", "A Guest Enjoying the Evening", "A guest enjoying the evening celebration"),
]

PITCH = [("fb-bench.jpg", "Pre-match, on the bench", "Team resting on the bench before kickoff"),
        ("fb-celebrate.jpg", "Celebrating together", "Two players celebrating on the pitch"),
        ("fb-sideline.jpg", "Community on the sidelines", "Player receiving support from the sideline in front of the crowd"),
        ("fb-squad.jpg", "Squad mates from the community leagues", "Players from Dech Legends and the community team posing together on the pitch")]

NAV = [("Home", "/", 0), ("About", "/#about", 0), ("Programs", "/#programs", 0), ("News", "/news", 0), ("Events", "/events", 0),
    ("Football", "/#football", 1), ("Leadership", "/#leadership", 0), ("Gallery", "/#gallery", 0), ("Contact", "/#contact", 0)]

LEGAL = {
    "privacy-policy": ("Privacy Policy", "How Dok Community Association in Uganda collects, uses and protects personal data.", """## Who we are
This website is operated by Dok Community Association in Uganda (the "Association"), a non-profit community organisation based in Kampala, Uganda. The Association is the data controller for personal data collected through this website.

## What we collect
- Newsletter and announcement subscriptions: your e-mail address, optional name and the topics you chose.
- Feedback and contact forms: your name, optional e-mail address and your message.
- Event registrations: your name, e-mail address, optional phone number, number of guests and notes.
- Anonymous visit statistics: pages viewed, device type and traffic source. We do not store your IP address or use tracking cookies for this.

## Why we use it
We use personal data only to run the community website: to send updates you asked for, to reply to your messages, to manage event attendance and to understand which content is useful. We do not sell personal data.

## Legal basis and consent
We rely on your consent when you tick the consent box on a form. You may withdraw consent at any time (every newsletter carries an unsubscribe link, or contact us).

## Sharing
Data is accessible only to authorised website administrators. We share it with others only where the law requires, or with service providers who host the website or send e-mail on our behalf.

## Retention and security
We keep subscriber data until you unsubscribe, feedback for as long as needed to respond and report to the leadership, and event registrations until the event has been concluded and reported. Administrator access is password protected and activity is logged. Backups are access-restricted.

## Your rights
Under the Data Protection and Privacy Act, 2019 of Uganda you may ask to access, correct or delete your personal data, object to its processing, or complain to the Personal Data Protection Office. Contact us using the details on the Contact and Data Protection Information page.

## Children
Please do not submit personal data about a child without the consent of a parent or guardian.

## Changes
We will update this page when our practices change. The date of the latest update is shown on this page."""),
    "terms-and-conditions": ("Terms and Conditions", "The rules for using the Dok Community Association website.", """## Using this website
By using this website you agree to these terms. The site provides information about Dok Community Association in Uganda, its projects, events and community.

## Content
Text, photographs and videos on this website belong to the Association or are used with permission. You may share links and short quotations with credit. Please do not copy or re-publish content for commercial purposes without written permission.

## Acceptable use
Do not attempt to disrupt the website, gain unauthorised access, send spam through our forms or submit unlawful, abusive or misleading content.

## Donations
The website does not process payments. Donation methods are shown for information; please confirm details directly with the Association before sending money.

## Links and accuracy
We try to keep information accurate and up to date but cannot guarantee it is always complete. External links are provided for convenience and we are not responsible for their content.

## Liability
To the extent permitted by law, the Association is not liable for losses arising from use of this website.

## Governing law
These terms are governed by the laws of the Republic of Uganda."""),
    "cookie-policy": ("Cookie Policy", "What cookies and similar technologies this website uses.", """## Essential cookies
The website uses a small session cookie to keep forms secure (protection against cross-site request forgery) and, for administrators, to keep them signed in. These are strictly necessary and are not used for tracking.

## Preferences
Your browser's local storage remembers your light/dark theme choice and your cookie-banner decision. This stays on your device.

## Analytics
We run simple first-party statistics that do not use cookies, do not store IP addresses and respect the "Do Not Track" setting.

If the Association enables Google Analytics 4, it loads only after you press "Accept analytics" in the cookie banner. Google Analytics may set cookies. You can change your mind at any time by clearing this site's data in your browser.

## Managing cookies
Most browsers let you block or delete cookies. Blocking essential cookies may stop forms from working."""),
    "media-and-photography-policy": ("Community Media and Photography Policy", "How the Association uses photographs and video of community members.", """## Why we publish media
Photographs and videos document community gatherings, programs, culture and football so that members can share and remember them.

## Consent
We aim to photograph and film people at public community events only where they would reasonably expect it, and to obtain consent before publishing identifiable images of children or close-up portraits. Notices may be displayed at events.

## Taking something down
If you or your child appear in a photograph or video and you want it removed or the caption corrected, contact us. We will review the request promptly and remove the item where appropriate.

## Uploads by members
Members who send us media confirm they have the right to share it and the consent of the people shown. We remove location and camera metadata from images that are uploaded to this website.

## Sharing
Share buttons on the website let visitors share links to community photographs and news. Please respect the dignity and privacy of the people shown."""),
    "contact-and-data-protection": ("Contact and Data Protection Information", "How to reach the Association about your personal data.", """## Data controller
Dok Community Association in Uganda, Kampala, Uganda.

## Contact for privacy requests
Use the e-mail address or phone number shown in the Contact section of this website, or use the feedback form and select "Privacy request" as the subject. Please tell us what you would like us to do (access, correct, delete or stop using your data) and how to reach you. We may ask you to confirm your identity.

## Complaints
If you are not satisfied with our response you have the right to complain to the Personal Data Protection Office of Uganda (hosted by the National Information Technology Authority – Uganda, NITA-U).

## Security incidents
If we become aware of a breach that affects personal data we will act promptly to contain it and notify those affected and the regulator where the law requires."""),
}


def seed(conn):
    """Idempotent: only runs when `seeded` flag is absent."""
    if conn.execute("SELECT value FROM settings WHERE key='seeded'").fetchone():
        return False

    def img(name, sub="images"):
        rel, *_ = media.process_image_file(ASSETS / name, sub)
        return rel

    def setv(k, v):
        conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))

    logo = img("logo.jpg")
    for k, f in (("img_hero", "hero-bg.jpg"), ("img_about", "about.jpg"), ("img_fb_split", "football-team.jpg"),
                ("img_fb_coach", "coach-sebit.jpg"), ("img_fb_trophy", "trophy-bg.jpg")):
        setv(k, img(f))
    setv("img_logo", logo)
    setv("img_og_default", logo)

    for i, (role, name, bio, photo, accent, bg, col, wide) in enumerate(LEADERS):
        board = "women" if role in ("Women Chairlady", "Deputy Finance for Women") else "big"
        conn.execute("INSERT INTO leaders(name,role,bio,photo,accent,role_bg,role_color,wide,board,sort_order) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (name, role, bio, img(photo) if photo else "", accent, bg, col, wide, board, i))
    _insert_girls_board(conn)
    for i, (title, summ, icon, badge, bullets) in enumerate(PROJECTS):
        conn.execute("INSERT INTO projects(slug,title,summary,body,icon,badge,bullets,status,sort_order) VALUES (?,?,?,?,?,?,?, 'published', ?)",
                    (dbm.slugify(title), title, summ, summ, icon, badge, bullets, i))
    for i, (f, kind, cat, title, alt) in enumerate(GALLERY):
        if kind == "photo":
            rel, w, h, b = media.process_image_file(ASSETS / f, "gallery")
            conn.execute("INSERT INTO media(kind,title,alt,category,file,width,height,bytes,sort_order) VALUES ('photo',?,?,?,?,?,?,?,?)",
                        (title, alt, cat, rel, w, h, b, i))
        else:
            rel, poster, b = media.process_video_file(ASSETS / f)
            conn.execute("INSERT INTO media(kind,title,caption,alt,category,file,poster,bytes,sort_order) VALUES ('video',?,?,?,?,?,?,?,?)",
                        (title, "", alt, cat, rel, poster, b, i))
    for i, (f, title, alt) in enumerate(PITCH):
        rel, w, h, b = media.process_image_file(ASSETS / f, "gallery")
        conn.execute("INSERT INTO media(kind,title,alt,category,file,width,height,bytes,sort_order) VALUES ('photo',?,?,'pitch',?,?,?,?,?)",
                    (title, alt, rel, w, h, b, 100 + i))
    for i, (label, url, hl) in enumerate(NAV):
        conn.execute("INSERT INTO nav_items(location,label,url,highlight,sort_order) VALUES ('header',?,?,?,?)", (label, url, hl, i))
        if label != "Football" or True:
            conn.execute("INSERT INTO nav_items(location,label,url,highlight,sort_order) VALUES ('footer',?,?,0,?)", (label, url, i))
    for slug, (title, summ, body) in LEGAL.items():
        conn.execute("INSERT INTO pages(slug,title,summary,body) VALUES (?,?,?,?)", (slug, title, summ, body))
    setv("seeded", "1")
    conn.commit()
    search.reindex(conn)
    return True


def apply_updates(conn):
    """One-time upgrades for databases created by an earlier version (safe to run on every start)."""
    def done(k):
        return conn.execute("SELECT 1 FROM settings WHERE key=?", (k,)).fetchone()

    def mark(k):
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?, '1')", (k,))

    key = "upd_exec_committee_photo"
    if not done(key):
        row = conn.execute("SELECT id, photo FROM leaders WHERE wide=1 AND role='Executive Committee'").fetchone()
        src = ASSETS / "executive-committee.jpg"
        # Only fill an empty photo: never overwrite a picture the administrators uploaded themselves.
        if row is not None and not row[1] and src.exists():
            rel, *_ = media.process_image_file(src, "images")
            conn.execute("UPDATE leaders SET photo=? WHERE id=?", (rel, row[0]))
            conn.execute("UPDATE settings SET value=CAST(value AS INTEGER)+1 WHERE key='content_version'")
        mark(key)
        conn.commit()

    key = "upd_girls_board"
    if not done(key):
        # Only add the board to databases that have no Girls' Board members yet.
        if conn.execute("SELECT 1 FROM leaders WHERE board='girls' LIMIT 1").fetchone() is None:
            _insert_girls_board(conn)
            conn.execute("UPDATE settings SET value=CAST(value AS INTEGER)+1 WHERE key='content_version'")
            conn.commit()
            search.reindex(conn)
        mark(key)
        conn.commit()

    key = "upd_restore_girls_bio"
    if not done(key):
        # A previous version emptied these descriptions by mistake. Put the text back where it is empty.
        conn.execute("UPDATE leaders SET bio=? WHERE board='girls' AND TRIM(bio)=''", ("Serves on the Girls' Board of the Dok community.",))
        conn.execute("UPDATE settings SET value=CAST(value AS INTEGER)+1 WHERE key='content_version'")
        mark(key)
        conn.commit()
