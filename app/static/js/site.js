/* DOK Community Association — site behaviour.
   Original interactions (navigation, dark mode, smooth scroll, gallery + lightbox)
   plus search, cookie consent, sharing, analytics beacons and the service worker.
   Designed & Developed by Koayloay Nhial Phala. */
"use strict";
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
  };

  const navbar = $(".navbar");
  const hamburger = $(".hamburger");
  const navLinks = $(".nav-links");
  const darkBtn = $(".dark-mode-btn:not(.search-toggle)");

  window.addEventListener("scroll", () => navbar && navbar.classList.toggle("scrolled", window.scrollY > 60), { passive: true });
  function syncNavHeight() { if (navbar) document.documentElement.style.setProperty("--nav-h", navbar.offsetHeight + "px"); }
  syncNavHeight();
  window.addEventListener("resize", syncNavHeight);
  window.addEventListener("load", syncNavHeight);

  /* ---- mobile menu ---- */
  const hamburgerLabel = hamburger && hamburger.querySelector(".hamburger-label");
  function setMenu(open) {
    if (!hamburger || !navLinks) return;
    hamburger.classList.toggle("open", open);
    navLinks.classList.toggle("open", open);
    hamburger.setAttribute("aria-expanded", String(open));
    hamburger.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    if (hamburgerLabel) hamburgerLabel.textContent = open ? "Close" : "Menu";
    document.body.style.overflow = open ? "hidden" : "";
  }
  hamburger && hamburger.addEventListener("click", () => setMenu(!navLinks.classList.contains("open")));
  navLinks && $$("a", navLinks).forEach((l) => l.addEventListener("click", () => setMenu(false)));
  navLinks && navLinks.addEventListener("click", (e) => { if (e.target === navLinks) setMenu(false); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && navLinks && navLinks.classList.contains("open")) { setMenu(false); hamburger.focus(); }
  });
  window.matchMedia("(min-width: 1101px)").addEventListener("change", (e) => { if (e.matches) setMenu(false); });

  /* ---- active nav on the homepage ---- */
  function setActiveNav() {
    if (!$("#home")) return;
    const ids = ["home", "about", "programs", "news", "events", "football", "leadership", "gallery", "contact"];
    const y = window.scrollY + 120;
    let current = "home";
    ids.forEach((id) => { const el = document.getElementById(id); if (el && el.offsetTop <= y) current = id; });
    $$(".nav-links a").forEach((a) => {
      const h = a.getAttribute("href");
      if (!h || h.charAt(0) !== "#") return;
      a.classList.toggle("active", h === "#" + current);
    });
  }
  window.addEventListener("scroll", setActiveNav, { passive: true });

  /* ---- dark mode ---- */
  if (store.get("dok-theme") === "dark") document.body.classList.add("dark-mode");
  darkBtn && darkBtn.addEventListener("click", () => {
    document.body.classList.toggle("dark-mode");
    store.set("dok-theme", document.body.classList.contains("dark-mode") ? "dark" : "light");
  });

  /* ---- smooth scrolling ---- */
  const scrollTopBtn = $(".scroll-top");
  window.addEventListener("scroll", () => scrollTopBtn && scrollTopBtn.classList.toggle("visible", window.scrollY > 400), { passive: true });
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let scrollFrame = null;
  function smoothScrollTo(targetY) {
    cancelAnimationFrame(scrollFrame);
    const root = document.documentElement;
    const startY = window.scrollY;
    const endY = Math.max(0, Math.min(targetY, root.scrollHeight - window.innerHeight));
    const distance = endY - startY;
    if (reduceMotion.matches || Math.abs(distance) < 2) { window.scrollTo(0, endY); return; }
    const duration = Math.min(1100, Math.max(500, Math.abs(distance) * 0.45));
    const startTime = performance.now();
    const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    root.style.scrollBehavior = "auto";
    const stop = () => {
      cancelAnimationFrame(scrollFrame);
      root.style.scrollBehavior = "";
      window.removeEventListener("wheel", stop);
      window.removeEventListener("touchstart", stop);
      window.removeEventListener("keydown", stop);
    };
    window.addEventListener("wheel", stop, { passive: true });
    window.addEventListener("touchstart", stop, { passive: true });
    window.addEventListener("keydown", stop);
    const step = (now) => {
      const t = Math.min(1, (now - startTime) / duration);
      window.scrollTo(0, startY + distance * ease(t));
      if (t < 1) scrollFrame = requestAnimationFrame(step); else stop();
    };
    scrollFrame = requestAnimationFrame(step);
  }
  scrollTopBtn && scrollTopBtn.addEventListener("click", () => smoothScrollTo(0));
  $$('a[href^="#"]').forEach((link) => {
    link.addEventListener("click", (e) => {
      const href = link.getAttribute("href");
      if (!href || href === "#") return;
      const target = document.querySelector(href);
      if (!target) return;
      e.preventDefault();
      const offset = navbar ? navbar.offsetHeight : 76;
      smoothScrollTo(target.getBoundingClientRect().top + window.scrollY - offset);
      history.pushState(null, "", href);
    });
  });
  // Deep link on load (e.g. /#gallery or /gallery#media-4)
  window.addEventListener("load", () => {
    if (location.hash.length > 1) {
      const t = document.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (t) setTimeout(() => smoothScrollTo(t.getBoundingClientRect().top + window.scrollY - (navbar ? navbar.offsetHeight : 76) - 12), 150);
    }
  });

  /* ---- scroll animations ---- */
  (function () {
    const els = $$(".fade-in, .slide-in-left, .slide-in-right, .stagger-item");
    if (!("IntersectionObserver" in window)) { els.forEach((el) => el.classList.add("visible")); return; }
    const obs = new IntersectionObserver((entries) => {
      entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("visible"); obs.unobserve(en.target); } });
    }, { threshold: 0.1, rootMargin: "0px 0px -40px 0px" });
    els.forEach((el) => obs.observe(el));
  })();

  /* ---- engagement beacons (anonymous, CSRF-protected) ---- */
  const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
  function beacon(action, ref) {
    if (navigator.doNotTrack === "1") return;
    try {
      fetch("/api/engage", { method: "POST", keepalive: true, credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf }, body: JSON.stringify({ action, ref: String(ref || "") }) });
    } catch (e) {}
  }

  /* ---- gallery filter + lightbox ---- */
  (function initGallery() {
    const grid = $("#galleryGrid");
    if (!grid) return;
    const filterBtns = $$(".gallery-filter-btn[data-filter]");
    const allItems = $$(".gallery-item", grid);
    const lbItems = $$(".lightbox-trigger", grid).map((el) => ({
      el, id: el.dataset.id,
      src: el.dataset.full || (el.querySelector("img") || {}).src,
      alt: (el.querySelector("img") || {}).alt || "",
      caption: ((el.querySelector(".gallery-label") || {}).textContent || "").trim(),
    }));
    filterBtns.forEach((btn) => btn.addEventListener("click", () => {
      filterBtns.forEach((b) => { b.classList.remove("active"); b.setAttribute("aria-pressed", "false"); });
      btn.classList.add("active"); btn.setAttribute("aria-pressed", "true");
      const f = btn.dataset.filter;
      allItems.forEach((it) => it.classList.toggle("gallery-hidden", !(f === "all" || it.dataset.category === f)));
      beacon("gallery_filter", f);
    }));
    $$("video", grid).forEach((v) => v.addEventListener("play", () => beacon("video_play", (v.closest(".gallery-item") || {}).dataset.id), { once: true }));

    const overlay = $("#lightboxOverlay"), img = $("#lightboxImg"), cap = $("#lightboxCaption"), cnt = $("#lightboxCounter");
    const closeBtn = $("#lightboxClose"), prev = $("#lightboxPrev"), next = $("#lightboxNext");
    let idx = 0, opener = null;
    function visibleList() { return lbItems.filter((i) => !i.el.classList.contains("gallery-hidden")); }
    function open(i, list) {
      list = list || visibleList();
      idx = (i + list.length) % list.length;
      const it = list[idx];
      img.src = it.src; img.alt = it.alt || it.caption; cap.textContent = it.caption;
      cnt.textContent = `${idx + 1} / ${list.length}`;
      overlay.classList.add("open"); document.body.style.overflow = "hidden";
      closeBtn.focus();
    }
    function close() { overlay.classList.remove("open"); document.body.style.overflow = ""; if (opener) opener.focus(); }
    lbItems.forEach((it) => {
      const go = () => { opener = it.el; const list = visibleList(); open(list.indexOf(it), list); beacon("lightbox_open", it.id); };
      it.el.addEventListener("click", go);
      it.el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } });
    });
    closeBtn.addEventListener("click", close);
    prev.addEventListener("click", () => open(idx - 1));
    next.addEventListener("click", () => open(idx + 1));
    overlay.addEventListener("click", (e) => { if (e.target === overlay) close(); });
    document.addEventListener("keydown", (e) => {
      if (!overlay.classList.contains("open")) return;
      if (e.key === "Escape") close();
      if (e.key === "ArrowLeft") open(idx - 1);
      if (e.key === "ArrowRight") open(idx + 1);
      if (e.key === "Tab") { // keep focus inside the dialog
        const f = [closeBtn, prev, next]; const i = f.indexOf(document.activeElement);
        e.preventDefault(); f[(i + (e.shiftKey ? -1 : 1) + f.length) % f.length].focus();
      }
    });
  })();

  /* ---- search: toggle + live suggestions ---- */
  (function initSearch() {
    const toggle = $(".search-toggle"), panel = $("#searchPanel"), input = $("#siteSearch"), list = $("#searchSuggest");
    if (!toggle || !panel || !input) return;
    const setOpen = (open) => {
      panel.hidden = !open; toggle.setAttribute("aria-expanded", String(open));
      if (open) input.focus(); else { list.hidden = true; input.setAttribute("aria-expanded", "false"); }
      syncNavHeight();
    };
    toggle.addEventListener("click", () => setOpen(panel.hidden));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !panel.hidden) { setOpen(false); toggle.focus(); }
      if (e.key === "/" && !/input|textarea|select/i.test((document.activeElement || {}).tagName) && !e.ctrlKey && !e.metaKey) { e.preventDefault(); setOpen(true); }
    });
    let timer, active = -1, ctl;
    const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    function render(items, q) {
      active = -1;
      list.innerHTML = items.length
        ? items.map((it, i) => `<li role="option" id="sg-${i}"><a href="${esc(it.url)}"><span>${esc(it.title)}</span><span class="sg-kind">${esc(it.kind)}</span></a></li>`).join("")
        : `<li class="sg-empty" role="presentation">No quick matches for “${esc(q)}”. Press Enter to search everything.</li>`;
      list.hidden = false; input.setAttribute("aria-expanded", "true");
    }
    input.addEventListener("input", () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) { list.hidden = true; return; }
      timer = setTimeout(() => {
        if (ctl) ctl.abort(); ctl = new AbortController();
        fetch("/api/search/suggest?q=" + encodeURIComponent(q), { signal: ctl.signal }).then((r) => r.json()).then((d) => render(d, q)).catch(() => {});
      }, 180);
    });
    input.addEventListener("keydown", (e) => {
      const items = $$("li[role=option]", list);
      if (list.hidden || !items.length) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        active = (active + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items.forEach((li, i) => li.setAttribute("aria-selected", String(i === active)));
        input.setAttribute("aria-activedescendant", items[active].id);
      } else if (e.key === "Enter" && active >= 0) { e.preventDefault(); location.href = items[active].querySelector("a").href; }
    });
    document.addEventListener("click", (e) => { if (!panel.contains(e.target) && !toggle.contains(e.target)) list.hidden = true; });
  })();

  /* ---- share: copy link + beacons ---- */
  $$("[data-copy]").forEach((b) => b.addEventListener("click", () => {
    const url = b.dataset.copy;
    (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).catch(() => {
      const t = document.createElement("textarea"); t.value = url; document.body.appendChild(t); t.select();
      try { document.execCommand("copy"); } catch (e) {} t.remove();
    }).finally(() => { b.setAttribute("aria-label", "Link copied"); b.innerHTML = '<i class="fa-solid fa-check" aria-hidden="true"></i>'; beacon("share", "copy"); });
  }));
  $$("[data-share]").forEach((a) => a.addEventListener("click", () => beacon("share", a.dataset.share)));

  /* ---- flash messages auto-hide ---- */
  setTimeout(() => $$(".flash").forEach((f) => { f.style.transition = "opacity .5s"; f.style.opacity = "0"; setTimeout(() => f.remove(), 600); }), 7000);

  /* ---- cookie consent + optional GA4 (loads only after opt-in) ---- */
  (function initConsent() {
    const banner = $("#cookieBanner");
    const ga = document.body.dataset.ga4;
    function loadGA() {
      if (!ga || window.__gaLoaded || !/^[A-Za-z0-9-]+$/.test(ga)) return;
      window.__gaLoaded = true;
      const s = document.createElement("script"); s.async = true; s.src = "https://www.googletagmanager.com/gtag/js?id=" + ga; document.head.appendChild(s);
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      gtag("js", new Date()); gtag("config", ga, { anonymize_ip: true });
    }
    const choice = store.get("dok-consent");
    if (choice === "accepted") loadGA();
    if (!choice && banner) banner.hidden = false;
    $$("[data-cookie]", banner || document).forEach((b) => b.addEventListener("click", () => {
      const accepted = b.dataset.cookie === "accept";
      store.set("dok-consent", accepted ? "accepted" : "declined");
      banner.hidden = true;
      if (accepted) loadGA();
    }));
  })();

  /* ---- PWA service worker ---- */
  if ("serviceWorker" in navigator && location.protocol !== "file:") {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {}));
  }
})();
