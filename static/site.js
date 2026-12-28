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
