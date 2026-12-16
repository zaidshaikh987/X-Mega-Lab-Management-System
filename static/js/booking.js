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

  function initCartTotals() {
    var checkboxes = document.querySelectorAll("input[data-price]");
    var totalEl = document.getElementById("cart-total");
    var summaryBar = document.getElementById("cart-summary-bar");
    if (!checkboxes.length || !totalEl || !summaryBar) {
      return;
    }
    function recalc() {
      var count = 0;
      var sum = 0;
      checkboxes.forEach(function (box) {
        if (box.checked) {
          count += 1;
          sum += parseFloat(box.getAttribute("data-price") || "0");
        }
      });
      totalEl.textContent =
        sum.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " INR";
      var countEl = document.getElementById("cart-count");
      if (countEl) {
        countEl.textContent = String(count);
      } else if (count > 0) {
        var emptyText = document.getElementById("cart-empty-text");
        if (emptyText) {
          emptyText.innerHTML =
            'Selected items: <span id="cart-count" class="tabular-nums">' + count + "</span>";
        }
      }
      syncLabelSelectionStates("input[data-price]");
    }
    checkboxes.forEach(function (box) {
      box.addEventListener("change", recalc);
    });
    syncLabelSelectionStates("input[data-price]");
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
        if (!itemEl) {
          return;
        }
        var text = (box.getAttribute("data-search") || itemEl.textContent || "").toLowerCase();
        var matchText = !term || text.indexOf(term) !== -1;
        var matchSelected = !selectedOnly || box.checked;
        var show = matchText && matchSelected;
        itemEl.classList.toggle("d-none", !show);
        if (show) {
          visible += 1;
        }
      });
      if (emptyNote) {
        emptyNote.classList.toggle("d-none", visible > 0);
      }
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
        checkboxes.forEach(function (box) {
          box.checked = false;
        });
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

  function initSingleSubmit() {
    document.querySelectorAll("form[data-single-submit]").forEach(function (form) {
      form.addEventListener("submit", function () {
        var btn = form.querySelector('button[type="submit"]');
        if (btn) {
          btn.disabled = true;
        }
      });
    });
  }

  function syncGatewayPanel() {
    var modeRadios = document.querySelectorAll('input[name="mode"]');
    var panel = document.getElementById("online-gateway-panel");
    if (!modeRadios.length || !panel) {
      return;
    }
    function update() {
      var selected = document.querySelector('input[name="mode"]:checked');
      var isOnline = !selected || selected.value === "ONLINE_DEMO";
      panel.classList.toggle("d-none", !isOnline);
    }
    modeRadios.forEach(function (radio) {
      radio.addEventListener("change", update);
    });
    update();
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncAddressVisibility();
    initCartTotals();
    initStep1Filter();
    initSingleSubmit();
    syncGatewayPanel();
  });
})();
