(function () {
  "use strict";

  function initLiveCatalogFilter() {
    var form = document.querySelector("form[data-live-catalog-form]");
    var container = document.getElementById("catalog-results-container");
    if (!form || !container) {
      return;
    }
    var searchInput = form.querySelector('input[name="q"]');
    var categorySel = document.getElementById("categoryFilter");
    var sampleSel = document.getElementById("sampleFilter");
    var fastingInput = document.getElementById("fastingFilterInput");
    var timer = null;

    function syncChips() {
      var catVal = categorySel ? categorySel.value : "";
      var fastVal = fastingInput ? fastingInput.value : "";
      document.querySelectorAll("#catalog-filter-chips button").forEach(function (chip) {
        var isReset = chip.hasAttribute("data-chip-reset");
        var active =
          (isReset && !catVal && !fastVal) ||
          (chip.getAttribute("data-chip-category") && chip.getAttribute("data-chip-category") === catVal) ||
          (chip.getAttribute("data-chip-fasting") && chip.getAttribute("data-chip-fasting") === fastVal);
        chip.classList.toggle("is-active", Boolean(active));
      });
    }

    function runFilter(urlOverride) {
      var targetUrl = urlOverride;
      if (!targetUrl) {
        var params = new URLSearchParams(new FormData(form));
        var query = params.toString();
        targetUrl = window.location.pathname + (query ? "?" + query : "");
      }
      syncChips();
      container.setAttribute("aria-busy", "true");
      fetch(targetUrl, { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (resp) {
          if (!resp.ok) throw new Error("Catalog filter failed");
          return resp.text();
        })
        .then(function (html) {
          container.innerHTML = html;
          window.history.replaceState(null, "", targetUrl);
          if (window.CityLabCatalogDrawer) {
            window.CityLabCatalogDrawer.rebind(container);
          }
          bindResetLinks();
        })
        .catch(function () {
          form.submit();
        })
        .finally(function () {
          container.removeAttribute("aria-busy");
        });
    }

    function resetAll(event) {
      if (event) event.preventDefault();
      if (searchInput) searchInput.value = "";
      if (categorySel) categorySel.value = "";
      if (sampleSel) sampleSel.value = "";
      if (fastingInput) fastingInput.value = "";
      runFilter(window.location.pathname);
    }

    function bindResetLinks() {
      container.querySelectorAll("a[data-catalog-reset]").forEach(function (link) {
        link.addEventListener("click", resetAll);
      });
    }

    document.querySelectorAll("#catalog-filter-chips button").forEach(function (chip) {
      chip.addEventListener("click", function () {
        if (chip.hasAttribute("data-chip-reset")) {
          if (categorySel) categorySel.value = "";
          if (fastingInput) fastingInput.value = "";
        } else if (chip.hasAttribute("data-chip-fasting")) {
          var nextFast = chip.getAttribute("data-chip-fasting");
          fastingInput.value = fastingInput.value === nextFast ? "" : nextFast;
        } else if (chip.hasAttribute("data-chip-category") && categorySel) {
          var cat = chip.getAttribute("data-chip-category");
          categorySel.value = categorySel.value === cat ? "" : cat;
        }
        runFilter();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () { runFilter(); }, 250);
      });
    }
    if (categorySel) categorySel.addEventListener("change", function () { runFilter(); });
    if (sampleSel) sampleSel.addEventListener("change", function () { runFilter(); });
    bindResetLinks();
    syncChips();
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (window.CityLabCatalogDrawer) {
      window.CityLabCatalogDrawer.rebind(document);
    }
    initLiveCatalogFilter();
  });
})();
