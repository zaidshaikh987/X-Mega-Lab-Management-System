(function () {
  "use strict";

  function syncLabelSelectionStates(selector) {
    document.querySelectorAll(selector).forEach(function (input) {
      var label = input.closest("label");
      if (label) {
        label.classList.toggle("is-selected", Boolean(input.checked));
      }
    });
  }

  function syncAddressVisibility() {
    var collectionRadios = document.querySelectorAll('input[name="collection_type"]');
    var addressGroup = document.getElementById("home-address-group");
    if (!collectionRadios.length || !addressGroup) {
      return;
    }
    function update() {
      var selected = document.querySelector('input[name="collection_type"]:checked');
      var isHome = selected && selected.value === "HOME_COLLECTION";
      addressGroup.classList.toggle("d-none", !isHome);
      var addressInput = addressGroup.querySelector("textarea, input");
      if (addressInput) {
        addressInput.required = Boolean(isHome);
      }
      syncLabelSelectionStates('input[name="collection_type"]');
    }
    collectionRadios.forEach(function (radio) {
      radio.addEventListener("change", update);
    });
    update();
  }

  function renderStep1ChipsAndFasting(checkboxes) {
    var chipsEl = document.getElementById("wizard-selected-chips");
    var fastingEl = document.getElementById("wizard-fasting-banner");
    var continueBtn = document.getElementById("wizard-step1-continue");
    var count = 0;
    var sum = 0;
    var maxFasting = 0;
    if (chipsEl) chipsEl.innerHTML = "";

    checkboxes.forEach(function (box) {
      if (!box.checked) {
        return;
      }
      count += 1;
      sum += parseFloat(box.getAttribute("data-price") || "0");
      var hours = parseInt(box.getAttribute("data-fasting-hours") || "0", 10);
      if (hours > maxFasting) maxFasting = hours;

      if (chipsEl) {
        var chip = document.createElement("button");
        chip.type = "button";
        chip.className = "btn btn-outline-primary btn-sm lab-pill";
        chip.textContent = (box.getAttribute("data-item-label") || "Item") + " — Remove";
        chip.addEventListener("click", function () {
          box.checked = false;
          box.dispatchEvent(new Event("change", { bubbles: true }));
        });
        chipsEl.appendChild(chip);
      }
    });

    if (chipsEl) chipsEl.classList.toggle("d-none", count === 0);
    if (fastingEl) {
      fastingEl.classList.toggle("d-none", maxFasting <= 0);
      if (maxFasting > 0) {
        fastingEl.textContent = "Fasting guidance: " + maxFasting + " hours required before sample collection.";
      }
    }
    var totalEl = document.getElementById("cart-total");
    var formatted = sum.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " INR";
    if (totalEl) totalEl.textContent = formatted;
    if (continueBtn) {
      continueBtn.textContent = count ? "Continue (" + count + " · " + formatted + ")" : "Continue to time slot";
    }
    var countEl = document.getElementById("cart-count");
    if (countEl) {
      countEl.textContent = String(count);
    } else if (count > 0) {
      var emptyText = document.getElementById("cart-empty-text");
      if (emptyText) {
        emptyText.innerHTML = 'Selected items: <span id="cart-count" class="tabular-nums">' + count + "</span>";
      }
    }
  }

  function initCartTotals() {
    var checkboxes = document.querySelectorAll("input[data-price]");
    if (!checkboxes.length) {
      return;
    }
    function recalc() {
      renderStep1ChipsAndFasting(checkboxes);
      syncLabelSelectionStates("input[data-price]");
    }
    checkboxes.forEach(function (box) {
      box.addEventListener("change", recalc);
    });
    recalc();
  }

  function initStep1Filter() {
    var searchInput = document.getElementById("wizard-item-filter");
    var selectedBtn = document.getElementById("filter-selected-btn");
    var clearBtn = document.getElementById("clear-cart-btn");
    var emptyNote = document.getElementById("wizard-filter-empty");
    var checkboxes = document.querySelectorAll("input[data-price]");
    if (!searchInput || !checkboxes.length) {
      return;
    }
    var selectedOnly = false;

    function applyFilter() {
      var term = searchInput.value.trim().toLowerCase();
      var visible = 0;
      checkboxes.forEach(function (box) {
        var itemEl = box.closest("li") || box.closest("div");
        if (!itemEl) return;
        var text = (box.getAttribute("data-search") || itemEl.textContent || "").toLowerCase();
        var show = (!term || text.indexOf(term) !== -1) && (!selectedOnly || box.checked);
        itemEl.classList.toggle("d-none", !show);
        if (show) visible += 1;
      });
      if (emptyNote) emptyNote.classList.toggle("d-none", visible > 0);
    }

    searchInput.addEventListener("input", applyFilter);
    if (selectedBtn) {
      selectedBtn.addEventListener("click", function () {
        selectedOnly = !selectedOnly;
        selectedBtn.setAttribute("aria-pressed", selectedOnly ? "true" : "false");
        selectedBtn.classList.toggle("btn-primary", selectedOnly);
        selectedBtn.classList.toggle("btn-outline-primary", !selectedOnly);
        applyFilter();
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        checkboxes.forEach(function (box) { box.checked = false; });
        selectedOnly = false;
        if (selectedBtn) {
          selectedBtn.setAttribute("aria-pressed", "false");
          selectedBtn.classList.remove("btn-primary");
          selectedBtn.classList.add("btn-outline-primary");
        }
        searchInput.value = "";
        checkboxes[0].dispatchEvent(new Event("change", { bubbles: true }));
        applyFilter();
      });
    }
  }

  function initCheckoutPaymentTiles() {
    var tileShell = document.getElementById("checkout-tile-selector");
    var rawControls = document.getElementById("checkout-raw-controls");
    var noteTarget = document.getElementById("checkout-note-container");
    var tiles = Array.prototype.slice.call(document.querySelectorAll("[data-pay-tile]"));
    var modeRadios = document.querySelectorAll('input[name="mode"]');
    var methodSelect = document.getElementById("id_gateway_method");
    var gatewayPanel = document.getElementById("online-gateway-panel");
    if (!tileShell || !rawControls || !tiles.length || !modeRadios.length) {
      return;
    }

    function syncTiles() {
      var modeRadio = document.querySelector('input[name="mode"]:checked');
      var activeMode = modeRadio ? modeRadio.value : "ONLINE_DEMO";
      var activeMethod = activeMode === "PAY_AT_LAB" ? "CASH" : methodSelect ? methodSelect.value : "UPI";
      tiles.forEach(function (tile) {
        var match =
          tile.getAttribute("data-pay-mode") === activeMode &&
          tile.getAttribute("data-pay-method") === activeMethod;
        tile.classList.toggle("is-selected", match);
        tile.setAttribute("aria-pressed", match ? "true" : "false");
      });
      if (noteTarget) {
        noteTarget.classList.toggle("d-none", activeMode !== "ONLINE_DEMO");
      }
    }

    var noteFieldBlock = gatewayPanel ? gatewayPanel.querySelector("div.mb-3:last-of-type") : null;
    if (noteFieldBlock && noteTarget) {
      noteTarget.appendChild(noteFieldBlock);
    }

    tiles.forEach(function (tile) {
      tile.addEventListener("click", function () {
        var chosenMode = tile.getAttribute("data-pay-mode");
        var chosenMethod = tile.getAttribute("data-pay-method");
        modeRadios.forEach(function (r) {
          r.checked = r.value === chosenMode;
        });
        if (methodSelect && chosenMode === "ONLINE_DEMO") {
          methodSelect.value = chosenMethod;
        }
        syncTiles();
      });
    });

    tileShell.classList.remove("d-none");
    rawControls.classList.add("d-none");
    syncTiles();
  }

  function initSingleSubmit() {
    document.querySelectorAll("form[data-single-submit]").forEach(function (form) {
      form.addEventListener("submit", function () {
        var btn = form.querySelector('button[type="submit"]');
        if (btn) btn.disabled = true;
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncAddressVisibility();
    initCartTotals();
    initStep1Filter();
    initCheckoutPaymentTiles();
    initSingleSubmit();
  });
})();
