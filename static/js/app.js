(function () {
  "use strict";

  function initToasts() {
    if (typeof bootstrap === "undefined" || !bootstrap.Toast) {
      return;
    }
    document.querySelectorAll(".toast").forEach(function (element) {
      bootstrap.Toast.getOrCreateInstance(element).show();
    });
  }

  function initConfirmModal() {
    var modalEl = document.getElementById("confirmActionModal");
    if (!modalEl || typeof bootstrap === "undefined" || !bootstrap.Modal) {
      return;
    }
    var modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    var bodyEl = document.getElementById("confirmActionBody");
    var submitBtn = document.getElementById("confirmActionSubmit");
    var pendingForm = null;

    document.querySelectorAll("[data-confirm-message]").forEach(function (trigger) {
      trigger.addEventListener("click", function (event) {
        var form = trigger.closest("form");
        if (!form) {
          return;
        }
        event.preventDefault();
        pendingForm = form;
        bodyEl.textContent = trigger.getAttribute("data-confirm-message") || "Are you sure?";
        modal.show();
      });
    });

    if (submitBtn) {
      submitBtn.addEventListener("click", function () {
        if (pendingForm) {
          var targetForm = pendingForm;
          pendingForm = null;
          modal.hide();
          targetForm.submit();
        }
      });
    }
  }

  function initBlurValidation() {
    document
      .querySelectorAll("form[data-validate-blur] input, form[data-validate-blur] select, form[data-validate-blur] textarea")
      .forEach(function (field) {
        field.addEventListener("blur", function () {
          if (!field.checkValidity()) {
            field.classList.add("is-invalid");
            field.setAttribute("aria-invalid", "true");
          } else {
            field.classList.remove("is-invalid");
            field.removeAttribute("aria-invalid");
          }
        });
      });
  }

  function initFilterSkeletons() {
    document.querySelectorAll("form[data-skeleton-form]:not([data-live-catalog-form])").forEach(function (form) {
      form.addEventListener("submit", function () {
        var panel = document.querySelector("[data-skeleton-target]");
        if (panel) {
          panel.classList.remove("d-none");
          panel.setAttribute("aria-busy", "true");
        }
      });
    });
  }

  function initCopyLinks(root) {
    var scope = root || document;
    scope.querySelectorAll("[data-copy-path]").forEach(function (btn) {
      if (btn.dataset.boundCopy === "1") {
        return;
      }
      btn.dataset.boundCopy = "1";
      btn.addEventListener("click", function () {
        var path = btn.getAttribute("data-copy-path") || "";
        var fullUrl = window.location.origin + path;
        var card = btn.closest("div.p-3") || btn.parentElement;
        var note = card ? card.querySelector("[data-copy-feedback]") : null;
        if (!navigator.clipboard || !navigator.clipboard.writeText) {
          if (note) {
            note.textContent = fullUrl;
            note.classList.remove("d-none");
          }
          return;
        }
        navigator.clipboard.writeText(fullUrl).then(function () {
          if (note) {
            note.textContent = "Tracking link copied.";
            note.classList.remove("d-none");
          }
        });
      });
    });
  }

  function initTrackerRefresh() {
    var btn = document.getElementById("refresh-tracker-btn");
    var region = document.getElementById("tracker-live-region");
    var statusEl = document.getElementById("tracker-refresh-status");
    if (!btn || !region) {
      return;
    }
    btn.addEventListener("click", function () {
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
            initCopyLinks(region);
          }
          if (statusEl) {
            statusEl.textContent = "Updated at " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          }
        })
        .catch(function () {
          window.location.reload();
        })
        .finally(function () {
          btn.disabled = false;
        });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initToasts();
    initConfirmModal();
    initBlurValidation();
    initFilterSkeletons();
    initCopyLinks(document);
    initTrackerRefresh();
  });
})();
