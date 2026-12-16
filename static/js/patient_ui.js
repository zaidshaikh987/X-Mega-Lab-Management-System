(function () {
  "use strict";

  function initHistoryFilters() {
    var searchInput = document.getElementById("history-search-input");
    var tabWrap = document.getElementById("history-filter-tabs");
    var cards = Array.prototype.slice.call(document.querySelectorAll("[data-history-card]"));
    var countEl = document.getElementById("history-visible-count");
    var emptyEl = document.getElementById("history-empty-filter");
    if (!tabWrap || !cards.length) {
      return;
    }
    var activeBucket = "all";

    function applyFilter() {
      var term = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var visible = 0;
      cards.forEach(function (card) {
        var bucket = card.getAttribute("data-bucket") || "";
        var text = card.getAttribute("data-search") || "";
        var matchTab = activeBucket === "all" || bucket === activeBucket;
        var matchSearch = !term || text.indexOf(term) !== -1;
        var show = matchTab && matchSearch;
        card.classList.toggle("d-none", !show);
        if (show) {
          visible += 1;
        }
      });
      if (countEl) {
        countEl.textContent = visible + " shown";
      }
      if (emptyEl) {
        emptyEl.classList.toggle("d-none", visible > 0);
      }
    }

    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
    }
    tabWrap.querySelectorAll("[data-history-tab]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeBucket = btn.getAttribute("data-history-tab") || "all";
        tabWrap.querySelectorAll("[data-history-tab]").forEach(function (other) {
          var selected = other === btn;
          other.classList.toggle("is-active", selected);
          other.setAttribute("aria-pressed", selected ? "true" : "false");
        });
        applyFilter();
      });
    });
    applyFilter();
  }

  function initStarRatingPicker() {
    var shell = document.getElementById("star-picker-shell");
    var selectWrap = document.getElementById("star-select-wrapper");
    var selectEl = document.getElementById("id_rating");
    var labelEl = document.getElementById("star-rating-label");
    var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-star-value]"));
    if (!shell || !selectWrap || !selectEl || !buttons.length) {
      return;
    }
    var labels = {
      1: "1 — Poor",
      2: "2 — Needs improvement",
      3: "3 — Fair",
      4: "4 — Good",
      5: "5 — Excellent"
    };

    function render(value) {
      var num = parseInt(value || "5", 10);
      buttons.forEach(function (btn) {
        var starVal = parseInt(btn.getAttribute("data-star-value") || "0", 10);
        btn.classList.toggle("is-active", starVal <= num);
        btn.setAttribute("aria-pressed", starVal === num ? "true" : "false");
      });
      if (labelEl) {
        labelEl.textContent = labels[num] || "";
      }
    }

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var chosen = btn.getAttribute("data-star-value") || "5";
        selectEl.value = chosen;
        selectEl.dispatchEvent(new Event("change", { bubbles: true }));
        render(chosen);
      });
    });

    shell.classList.remove("d-none");
    selectWrap.classList.add("d-none");
    render(selectEl.value || "5");
  }

  function initTrackerRefreshAndAutoPoll() {
    var btn = document.getElementById("refresh-tracker-btn");
    var autoToggle = document.getElementById("tracker-auto-toggle");
    var region = document.getElementById("tracker-live-region");
    var statusEl = document.getElementById("tracker-refresh-status");
    if (!btn || !region) {
      return;
    }
    var timer = null;

    function runRefresh() {
      btn.disabled = true;
      fetch(window.location.href, { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (resp) {
          if (!resp.ok) {
            throw new Error("Refresh failed");
          }
          return resp.text();
        })
        .then(function (html) {
          var doc = new DOMParser().parseFromString(html, "text/html");
          var nextRegion = doc.getElementById("tracker-live-region");
          if (nextRegion) {
            region.innerHTML = nextRegion.innerHTML;
            if (window.CityLabCopyLinks) {
              window.CityLabCopyLinks(region);
            }
            if (nextRegion.getAttribute("data-terminal-state") === "1" && timer) {
              window.clearInterval(timer);
              timer = null;
              if (autoToggle) autoToggle.checked = false;
            }
          }
          if (statusEl) {
            var nowText = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
            statusEl.textContent = "Updated at " + nowText;
          }
        })
        .finally(function () {
          btn.disabled = false;
        });
    }

    btn.addEventListener("click", runRefresh);
    if (autoToggle) {
      autoToggle.addEventListener("change", function () {
        if (autoToggle.checked) {
          if (region.getAttribute("data-terminal-state") === "1") {
            if (statusEl) statusEl.textContent = "Final stage reached.";
            autoToggle.checked = false;
            return;
          }
          runRefresh();
          timer = window.setInterval(runRefresh, 30000);
        } else if (timer) {
          window.clearInterval(timer);
          timer = null;
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initHistoryFilters();
    initStarRatingPicker();
    initTrackerRefreshAndAutoPoll();
  });
})();
