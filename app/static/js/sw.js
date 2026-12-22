/* DOK Community Association — service worker.
   Careful, limited offline caching:
   - Only public GET requests are cached.
   - Never caches /admin, /api, forms, previews, search, or anything with cookies-sensitive state.
   - HTML is network-first (fresh content), static assets are cache-first. */
const VERSION = "dok-v2";
const STATIC = `${VERSION}-static`;
const PAGES = `${VERSION}-pages`;
const PRECACHE = ["/offline", "/static/css/site.css", "/static/css/extras.css", "/static/css/ux.css", "/static/js/site.js", "/static/js/ux.js", "/static/icons/icon-192.png"];
const NEVER = [/^\/admin/, /^\/api\//, /^\/search/, /^\/unsubscribe/, /^\/confirm/, /^\/sw\.js/, /[?&]preview=1/];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(STATIC).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  const path = url.pathname + url.search;
  if (NEVER.some((re) => re.test(path))) return;
  if (url.pathname.startsWith("/media/") && /\.(mp4|webm)$/i.test(url.pathname)) return; // never cache big video
  if (url.pathname.startsWith("/static/") || url.pathname.startsWith("/media/")) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(STATIC).then((c) => c.put(req, copy)); }
      return res;
    })));
    return;
  }
  if (req.mode === "navigate" || (req.headers.get("accept") || "").includes("text/html")) {
    e.respondWith(fetch(req).then((res) => {
      // Only cache successful public pages (admin/api/search/previews are excluded above).
      if (res.ok && !(res.headers.get("Cache-Control") || "").includes("no-store")) {
        const copy = res.clone(); caches.open(PAGES).then((c) => c.put(req, copy));
      }
      return res;
    }).catch(() => caches.match(req).then((hit) => hit || caches.match("/offline"))));
  }
});
