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
    document.querySelectorAll("form[data-validate-blur] input, form[data-validate-blur] select, form[data-validate-blur] textarea").forEach(function (field) {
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

  document.addEventListener("DOMContentLoaded", function () {
    initToasts();
    initConfirmModal();
    initBlurValidation();
  });
})();
