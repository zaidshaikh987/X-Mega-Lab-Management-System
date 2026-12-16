(function () {
  "use strict";

  function bindCartForms(root) {
    var scope = root || document;
    var cartBar = document.getElementById("catalog-cart-bar");
    var countEl = document.getElementById("catalog-cart-count");
    var totalEl = document.getElementById("catalog-cart-total");

    scope.querySelectorAll("form[data-cart-form]").forEach(function (form) {
      if (form.dataset.boundCart === "1") {
        return;
      }
      form.dataset.boundCart = "1";
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var submitBtn = form.querySelector('button[type="submit"]');
        var targetUrl = form.getAttribute("action") || "/booking/cart/add/";
        if (submitBtn) {
          submitBtn.disabled = true;
        }
        fetch(targetUrl, {
          method: "POST",
          headers: { "X-Requested-With": "XMLHttpRequest" },
          body: new FormData(form)
        })
          .then(function (resp) {
            if (!resp.ok) {
              throw new Error("Cart request failed");
            }
            return resp.json();
          })
          .then(function (payload) {
            if (submitBtn) {
              submitBtn.textContent = payload.in_cart ? "Added" : "Add";
              submitBtn.classList.toggle("btn-success", Boolean(payload.in_cart));
              submitBtn.classList.toggle("btn-primary", !payload.in_cart);
              submitBtn.setAttribute("aria-pressed", payload.in_cart ? "true" : "false");
            }
            if (cartBar && countEl && totalEl) {
              countEl.textContent = String(payload.cart_count);
              totalEl.textContent = payload.cart_total;
              cartBar.classList.toggle("d-none", payload.cart_count === 0);
            }
          })
          .catch(function () {
            form.submit();
          })
          .finally(function () {
            if (submitBtn) {
              submitBtn.disabled = false;
            }
          });
      });
    });
  }

  function initLiveCatalogFilter() {
    var form = document.querySelector("form[data-live-catalog-form]");
    var container = document.getElementById("catalog-results-container");
    if (!form || !container) {
      return;
    }
    var searchInput = form.querySelector('input[name="q"]');
    var selects = form.querySelectorAll("select");
    var timer = null;

    function runFilter(urlOverride) {
      var targetUrl = urlOverride;
      if (!targetUrl) {
        var params = new URLSearchParams(new FormData(form));
        var query = params.toString();
        targetUrl = window.location.pathname + (query ? "?" + query : "");
      }
      container.setAttribute("aria-busy", "true");
      fetch(targetUrl, { headers: { "X-Requested-With": "XMLHttpRequest" } })
        .then(function (resp) {
          if (!resp.ok) {
            throw new Error("Catalog filter failed");
          }
          return resp.text();
        })
        .then(function (html) {
          container.innerHTML = html;
          window.history.replaceState(null, "", targetUrl);
          bindCartForms(container);
          bindResetLinks();
        })
        .catch(function () {
          form.submit();
        })
        .finally(function () {
          container.removeAttribute("aria-busy");
        });
    }

    function bindResetLinks() {
      container.querySelectorAll("a[data-catalog-reset]").forEach(function (link) {
        link.addEventListener("click", function (event) {
          event.preventDefault();
          if (searchInput) {
            searchInput.value = "";
          }
          selects.forEach(function (sel) {
            sel.value = "";
          });
          runFilter(window.location.pathname);
        });
      });
    }

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () {
          runFilter();
        }, 250);
      });
    }
    selects.forEach(function (sel) {
      sel.addEventListener("change", function () {
        runFilter();
      });
    });
    bindResetLinks();
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindCartForms(document);
    initLiveCatalogFilter();
  });
})();
