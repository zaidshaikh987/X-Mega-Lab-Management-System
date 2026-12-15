(function () {
  "use strict";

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
    }
    collectionRadios.forEach(function (radio) {
      radio.addEventListener("change", update);
    });
    update();
  }

  function initCartTotals() {
    var checkboxes = document.querySelectorAll('input[data-price]');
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
      totalEl.textContent = sum.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      }) + " INR";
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
    checkboxes.forEach(function (box) {
      box.addEventListener("change", recalc);
    });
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
    initSingleSubmit();
    syncGatewayPanel();
  });
})();
