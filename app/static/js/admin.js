/* Admin helpers: mobile menu, delete confirmation, image previews, character counters. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const btn = $(".menu-btn"), side = $("#sidebar");
  if (btn && side) btn.addEventListener("click", () => { const o = side.classList.toggle("open"); btn.setAttribute("aria-expanded", String(o)); });
  /* In-page confirmation dialog (replaces the browser's pop-up). Native <dialog>: focus-trapped, Esc to cancel. */
  const dlg = document.createElement("dialog");
  dlg.className = "confirm-dialog"; dlg.setAttribute("aria-labelledby", "cd-title"); dlg.setAttribute("aria-describedby", "cd-text");
  dlg.innerHTML = '<form method="dialog"><h2 id="cd-title">Please confirm</h2><p id="cd-text"></p>' +
    '<div class="cd-actions"><button value="cancel" class="cd-cancel" autofocus>Cancel</button><button value="ok" class="cd-ok danger-solid">Delete</button></div></form>';
  document.body.appendChild(dlg);
  let pending = null;
  $$("form[data-confirm]").forEach((f) => f.addEventListener("submit", (e) => {
    if (f.dataset.confirmed === "1" || typeof dlg.showModal !== "function") return;   // old browsers: submit normally
    e.preventDefault(); pending = f;
    $("#cd-text", dlg).textContent = f.dataset.confirm;
    $(".cd-ok", dlg).textContent = f.dataset.confirmLabel || "Yes, delete";
    dlg.showModal();
  }));
  dlg.addEventListener("close", () => {
    const f = pending; pending = null;
    if (f && dlg.returnValue === "ok") { f.dataset.confirmed = "1"; f.submit(); }
  });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close("cancel"); });
  /* Show / hide password (eye button) on every password field */
  const EYE = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  const EYE_OFF = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.9 10.9 0 0 1 12 19C5 19 1 12 1 12a18.5 18.5 0 0 1 5.06-5.94M9.9 4.24A10.9 10.9 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19M14.12 14.12a3 3 0 1 1-4.24-4.24"/><path d="M1 1l22 22"/></svg>';
  $$("input[type=password]").forEach((inp) => {
    const wrap = document.createElement("span"); wrap.className = "pw-wrap";
    inp.parentNode.insertBefore(wrap, inp); wrap.appendChild(inp);
    const b = document.createElement("button"); b.type = "button"; b.className = "pw-toggle";
    const set = (show) => { inp.type = show ? "text" : "password"; b.innerHTML = show ? EYE_OFF : EYE; b.setAttribute("aria-pressed", String(show)); b.setAttribute("aria-label", show ? "Hide password" : "Show password"); b.title = b.getAttribute("aria-label"); };
    b.addEventListener("click", () => { set(inp.type === "password"); inp.focus(); });
    wrap.appendChild(b); set(false);
  });
  $$("input[type=file][data-preview]").forEach((inp) => inp.addEventListener("change", () => {
    const old = inp.parentElement.querySelector(".img-preview"); if (old) old.remove();
    const f = inp.files && inp.files[0];
    if (f && f.type.startsWith("image/")) { const img = document.createElement("img"); img.className = "img-preview"; img.alt = "Preview of selected image"; img.src = URL.createObjectURL(f); inp.after(img); }
  }));
  $$("[data-count]").forEach((el) => {
    const max = +el.dataset.count, out = document.createElement("p"); out.className = "help"; el.after(out);
    const upd = () => { out.textContent = el.value.length + " characters" + (el.value.length > max ? " — longer than recommended (" + max + ")" : ""); };
    el.addEventListener("input", upd); upd();
  });
})();
