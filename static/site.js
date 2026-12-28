/* Marocchini d'Italia — piccole funzioni del sito, senza librerie esterne. */
(function () {
  "use strict";
  var body = document.body;
  var root = body.getAttribute("data-root") || ".";
  var lang = body.getAttribute("data-lang") || "it";

  // Data di oggi nella barra in alto
  var today = document.querySelector("[data-today]");
  if (today) {
    try {
      today.textContent = new Date().toLocaleDateString(lang === "ar" ? "ar-MA" : "it-IT",
        { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    } catch (e) { /* resta la data di generazione */ }
  }

  // Menu su smartphone
  var toggle = document.querySelector(".nav-toggle");
  var list = document.getElementById("nav-list");
  if (toggle && list) {
    toggle.addEventListener("click", function () {
      var open = list.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (e) {
      if (list.classList.contains("open") && !list.contains(e.target) && !toggle.contains(e.target)) {
        list.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && list.classList.contains("open")) {
        list.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
        toggle.focus();
      }
    });
  }

  // Avviso breve in basso
  var toast = document.querySelector("[data-toast]");
  function notify(text) {
    if (!toast) return;
    toast.textContent = text;
    toast.classList.add("show");
    setTimeout(function () { toast.classList.remove("show"); }, 2200);
  }

  // Copia link dell'articolo (o condivisione nativa sul telefono)
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var url = btn.getAttribute("data-copy");
      if (navigator.share && window.matchMedia("(pointer: coarse)").matches) {
        navigator.share({ title: document.title, url: url }).catch(function () {});
        return;
      }
      if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(function () { notify(btn.getAttribute("data-copied")); });
      } else {
        window.prompt("", url);
      }
    });
  });

  // Ricerca interna (pagina cerca.html): legge search.json e filtra
  var results = document.querySelector("[data-search-results]");
  if (results) {
    var input = document.getElementById("q");
    var count = document.querySelector("[data-search-count]");
    var data = null;
    var norm = function (s) {
      return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    };
    var esc = function (s) {
      return String(s || "").replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    };
    var run = function () {
      var q = norm(input.value.trim());
      var url = new URL(window.location.href);
      if (q) url.searchParams.set("q", input.value.trim()); else url.searchParams.delete("q");
      window.history.replaceState(null, "", url);
      if (!q || !data) { results.innerHTML = ""; count.textContent = ""; return; }
      var words = q.split(/\s+/);
      var found = data.filter(function (d) {
        var hay = norm(d.t + " " + d.s + " " + d.c + " " + d.k);
        return words.every(function (w) { return hay.indexOf(w) !== -1; });
      }).slice(0, 60);
      var label = count.getAttribute("data-label");
      if (found.length === 1 && lang === "it") label = "risultato";
      count.textContent = found.length ? found.length + " " + label : count.getAttribute("data-empty");
      results.innerHTML = found.map(function (d) {
        var img = d.i
          ? '<a class="cover" href="' + root + "/" + esc(d.u) + '" tabindex="-1" aria-hidden="true"><img src="' + root + "/" + esc(d.i) + '" alt="" loading="lazy" width="640" height="360"></a>'
          : "";
        return '<article class="card">' + img +
          '<span class="kicker"><span>' + esc(d.c) + "</span>" + (d.d ? "<time>" + esc(d.d) + "</time>" : "") + "</span>" +
          '<h3><a href="' + root + "/" + esc(d.u) + '">' + esc(d.t) + "</a></h3><p>" + esc(d.s) + "</p></article>";
      }).join("");
    };
    var params = new URLSearchParams(window.location.search);
    if (params.get("q")) input.value = params.get("q");
    fetch(root + "/search.json").then(function (r) { return r.json(); }).then(function (j) { data = j; run(); });
    var timer;
    input.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(run, 150); });
    input.form.addEventListener("submit", function (e) { e.preventDefault(); run(); });
  }
})();

/* Apertura a rotazione: cambia notizia ogni 7 secondi, si ferma col mouse sopra o se l'utente
   preferisce meno animazioni; frecce e pallini per scegliere a mano. */
(function () {
  var box = document.querySelector("[data-slider]");
  if (!box) return;
  var slides = box.querySelectorAll(".slide");
  if (slides.length < 2) return;
  var dots = box.querySelectorAll("[data-dot]");
  var bar = box.querySelector(".slider-bar");
  var TIME = 7000, i = 0, timer = null;
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function show(n) {
    i = (n + slides.length) % slides.length;
    slides.forEach(function (s, k) {
      var on = k === i;
      s.classList.toggle("is-active", on);
      if (on) s.removeAttribute("aria-hidden"); else s.setAttribute("aria-hidden", "true");
      s.querySelectorAll("a").forEach(function (a) { if (on) a.removeAttribute("tabindex"); else a.setAttribute("tabindex", "-1"); });
    });
    dots.forEach(function (d, k) { if (k === i) d.setAttribute("aria-current", "true"); else d.removeAttribute("aria-current"); });
    restart();
  }
  function restart() {
    clearTimeout(timer);
    box.classList.remove("running");
    if (still || box.matches(":hover") || box.contains(document.activeElement) && document.activeElement !== document.body) return;
    void bar.offsetWidth;
    box.classList.add("running");
    timer = setTimeout(function () { show(i + 1); }, TIME);
  }
  box.style.setProperty("--slide-time", TIME / 1000 + "s");
  slides.forEach(function (s, k) { if (k) s.querySelectorAll("a").forEach(function (a) { a.setAttribute("tabindex", "-1"); }); });
  box.querySelector("[data-prev]").addEventListener("click", function () { show(i - 1); });
  box.querySelector("[data-next]").addEventListener("click", function () { show(i + 1); });
  dots.forEach(function (d) { d.addEventListener("click", function () { show(+d.getAttribute("data-dot")); }); });
  box.addEventListener("mouseenter", function () { clearTimeout(timer); box.classList.remove("running"); });
  box.addEventListener("mouseleave", restart);
  var x0 = null;
  box.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  box.addEventListener("touchend", function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1));
  });
  document.addEventListener("visibilitychange", function () { if (document.hidden) clearTimeout(timer); else restart(); });
  restart();
})();
