# SEO & analytics
*Developer: Koayloay Nhial Phala*

This provides the **technical foundation** for discoverability. No ranking is or can be guaranteed.

**Implemented:** readable URLs (`/news/<slug>`), unique titles, meta descriptions, canonical URLs, Open Graph + Twitter cards (WhatsApp/Facebook previews), JSON-LD (NGO/Organization, WebSite+SearchAction, NewsArticle, Event, BreadcrumbList), breadcrumbs, one `<h1>` per page, alt text on all images, `sitemap.xml` (incl. image entries; always current), `robots.txt` (blocks admin/API/search results), per-page noindex, global indexing switch (for staging), Google & Bing verification tags, mobile-first responsive layout, Core Web Vitals work (AVIF/WebP, `srcset`, lazy loading, explicit dimensions, long-term caching, gzip, no render-blocking inline JS).

**Admin → SEO manager** lists every page and item with its title/description, flags missing descriptions and lets you override title, description, social image and noindex.

**Your steps after launch:** verify the domain in Google Search Console and Bing Webmaster Tools; submit the sitemap; write useful, regular news; use descriptive titles; keep alt text meaningful; get the site linked from community pages/social profiles; check Lighthouse/PageSpeed.

## Analytics
* **Built-in (default):** page views, unique visitors per day, popular pages, news and event views, gallery engagement (gallery views, lightbox opens, video plays, shares), traffic sources, device categories. No cookies, no IP storage; staff and bots excluded; Do-Not-Track respected. Stored separately from any personal data.
* **Google Analytics 4 (optional):** enter the Measurement ID in settings. It loads **only** after a visitor accepts analytics in the cookie banner.
