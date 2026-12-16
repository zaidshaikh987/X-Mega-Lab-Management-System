(function () {
  "use strict";

  function initInteractiveTrendBars() {
    var bars = Array.prototype.slice.call(document.querySelectorAll("[data-chart-bar]"));
    var readout = document.getElementById("chart-selected-readout");
    var valueEl = document.getElementById("chart-selected-value");
    if (!bars.length || !readout || !valueEl) {
      return;
    }

    function selectBar(targetBar) {
      bars.forEach(function (bar) {
        var active = bar === targetBar;
        bar.classList.toggle("is-active", active);
        bar.setAttribute("aria-pressed", active ? "true" : "false");
      });
      var label = targetBar.getAttribute("data-label") || "";
      var bookings = targetBar.getAttribute("data-bookings") || "0";
      var revenue = targetBar.getAttribute("data-revenue") || "0.00 INR";
      readout.firstElementChild.textContent = label + " summary:";
      valueEl.textContent = bookings + " booking(s) · " + revenue;
    }

    var defaultBar = bars.reduce(function (best, bar) {
      var count = parseInt(bar.getAttribute("data-bookings") || "0", 10);
      var bestCount = best ? parseInt(best.getAttribute("data-bookings") || "0", 10) : -1;
      return count > bestCount ? bar : best;
    }, bars[0]);

    bars.forEach(function (bar) {
      bar.addEventListener("click", function () {
        selectBar(bar);
      });
      bar.addEventListener("focus", function () {
        selectBar(bar);
      });
    });

    if (defaultBar) {
      selectBar(defaultBar);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initInteractiveTrendBars();
  });
})();
