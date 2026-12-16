(function () {
  "use strict";

  function initStep2SlotTabs() {
    var shell = document.getElementById("slot-picker-ui");
    var rawContainer = document.getElementById("slot-raw-radios");
    var datePills = document.getElementById("slot-date-pills");
    var timeGrid = document.getElementById("slot-time-grid");
    if (!shell || !rawContainer || !datePills || !timeGrid) {
      return;
    }
    var radios = Array.prototype.slice.call(rawContainer.querySelectorAll('input[name="slot"]'));
    if (!radios.length) {
      return;
    }
    var groups = {};
    var order = [];
    var initialDate = "";

    radios.forEach(function (radio) {
      var iso = radio.getAttribute("data-slot-date") || "other";
      var dayLabel = radio.getAttribute("data-slot-day") || iso;
      if (!groups[iso]) {
        groups[iso] = { label: dayLabel, items: [], openCount: 0 };
        order.push(iso);
      }
      var isFull = radio.getAttribute("data-full") === "1" || radio.disabled;
      if (!isFull) {
        groups[iso].openCount += 1;
      }
      if (radio.checked) {
        initialDate = iso;
      }
      groups[iso].items.push({
        radio: radio,
        windowLabel: radio.getAttribute("data-slot-window") || "",
        seats: parseInt(radio.getAttribute("data-seats") || "0", 10),
        isFull: isFull
      });
    });

    if (!initialDate) {
      initialDate =
        order.find(function (k) {
          return groups[k].openCount > 0;
        }) || order[0];
    }

    function renderTimes(dateKey) {
      timeGrid.innerHTML = "";
      groups[dateKey].items.forEach(function (entry) {
        var col = document.createElement("div");
        col.className = "col-12 col-sm-6";
        var btn = document.createElement("button");
        btn.type = "button";
        btn.disabled = entry.isFull;
        btn.className = "lab-slot-card w-100 text-start p-3";
        if (entry.radio.checked) {
          btn.classList.add("is-selected");
        }
        btn.setAttribute("aria-pressed", entry.radio.checked ? "true" : "false");

        var title = document.createElement("div");
        title.className = "fw-semibold tabular-nums";
        title.textContent = entry.windowLabel;
        var seatBadge = document.createElement("div");
        seatBadge.className = "small mt-1 " + (entry.isFull ? "text-danger" : "text-teal");
        seatBadge.textContent = entry.isFull ? "Full — no seats left" : entry.seats + " seat(s) open";

        btn.appendChild(title);
        btn.appendChild(seatBadge);
        btn.addEventListener("click", function () {
          radios.forEach(function (r) {
            r.checked = false;
          });
          entry.radio.checked = true;
          entry.radio.dispatchEvent(new Event("change", { bubbles: true }));
          renderTimes(dateKey);
        });
        col.appendChild(btn);
        timeGrid.appendChild(col);
      });
    }

    function renderDates(activeKey) {
      datePills.innerHTML = "";
      order.forEach(function (iso) {
        var pill = document.createElement("button");
        pill.type = "button";
        var active = iso === activeKey;
        pill.className = active ? "btn btn-primary btn-sm" : "btn btn-outline-secondary btn-sm";
        pill.setAttribute("aria-pressed", active ? "true" : "false");
        pill.textContent = groups[iso].label + " (" + groups[iso].openCount + ")";
        pill.addEventListener("click", function () {
          renderDates(iso);
          renderTimes(iso);
        });
        datePills.appendChild(pill);
      });
    }

    var existingError = rawContainer.querySelector(".invalid-feedback");
    if (existingError) {
      shell.appendChild(existingError.cloneNode(true));
    }
    rawContainer.classList.add("d-none");
    shell.classList.remove("d-none");
    renderDates(initialDate);
    renderTimes(initialDate);
  }

  document.addEventListener("DOMContentLoaded", initStep2SlotTabs);
})();
