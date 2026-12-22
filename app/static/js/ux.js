/* Loading screen, offline notice and smooth page changes.
   Self-hosted and dependency-free so it works even when the connection is poor. */
"use strict";
(function () {
  const loader = document.getElementById("page-loader");
  const hideLoader = () => { if (loader) { loader.classList.add("done"); setTimeout(() => loader.remove(), 700); } };
  if (document.readyState === "complete") hideLoader();
  else window.addEventListener("load", hideLoader, { once: true });
  setTimeout(hideLoader, 8000); // never keep a visitor waiting on a slow image
  window.addEventListener("pageshow", (e) => {
    document.body.classList.remove("leaving");
    const bar = document.getElementById("nav-progress"); if (bar) bar.classList.remove("on");
    if (e.persisted) hideLoader();
  });

  /* ---- offline notice ---- */
  const note = document.createElement("div");
  note.id = "net-status"; note.setAttribute("role", "status"); note.setAttribute("aria-live", "polite");
  note.innerHTML = '<span class="dot" aria-hidden="true"></span><span></span>';
  document.body.appendChild(note);
  const msg = note.lastChild;
  let timer;
  function show(text, ok, autoHide) {
    clearTimeout(timer);
    msg.textContent = text; note.classList.toggle("ok", !!ok); note.classList.add("show");
    if (autoHide) timer = setTimeout(() => note.classList.remove("show"), autoHide);
  }
  const OFFLINE = "You are offline. Check your internet connection and try again.";
  window.addEventListener("offline", () => show(OFFLINE, false));
  window.addEventListener("online", () => show("You are back online.", true, 3500));
  if (!navigator.onLine) show(OFFLINE, false);

  /* Do not let a form fail silently while offline. */
  document.addEventListener("submit", (e) => {
    if (!navigator.onLine) { e.preventDefault(); show("You are offline, so this could not be sent. Please reconnect and try again.", false); }
  }, true);

  /* ---- smooth page changes: progress bar + fade, same-site links only ---- */
  const bar = document.createElement("div"); bar.id = "nav-progress"; document.body.appendChild(bar);
  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
    const u = new URL(a.href, location.href);
    if (u.origin !== location.origin || (u.pathname === location.pathname && u.search === location.search)) return;
    if (!navigator.onLine) { e.preventDefault(); show(OFFLINE, false); return; }
    bar.classList.add("on"); document.body.classList.add("leaving");
  });
})();
