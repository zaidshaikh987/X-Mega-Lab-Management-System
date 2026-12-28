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
    (root || document).querySelectorAll("[data-copy-path]").forEach(function (btn) {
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

  function initPasswordToggles() {
    document.querySelectorAll('input[type="password"]').forEach(function (input) {
      if (input.dataset.boundPwToggle === "1" || input.closest(".input-group")) {
        return;
      }
      input.dataset.boundPwToggle = "1";
      var group = document.createElement("div");
      group.className = "input-group";
      input.parentNode.insertBefore(group, input);
      group.appendChild(input);

      var toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "btn btn-outline-secondary";
      toggle.textContent = "Show";
      toggle.setAttribute("aria-label", "Show password");
      toggle.addEventListener("click", function () {
        var reveal = input.type === "password";
        input.type = reveal ? "text" : "password";
        toggle.textContent = reveal ? "Hide" : "Show";
        toggle.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
      });
      group.appendChild(toggle);
    });
  }

  function initRegisterChecklist() {
    var form = document.getElementById("patient-register-form");
    var box = document.getElementById("password-rules-live");
    var pw1 = document.getElementById("id_password1");
    var pw2 = document.getElementById("id_password2");
    if (!form || !box || !pw1 || !pw2) {
      return;
    }
    var lenEl = document.getElementById("rule-len");
    var alphaEl = document.getElementById("rule-alpha");
    var matchEl = document.getElementById("rule-match");

    function update() {
      box.classList.remove("d-none");
      var val1 = pw1.value || "";
      var val2 = pw2.value || "";
      if (lenEl) lenEl.classList.toggle("is-met", val1.length >= 8);
      if (alphaEl) alphaEl.classList.toggle("is-met", /[A-Za-z]/.test(val1));
      if (matchEl) matchEl.classList.toggle("is-met", Boolean(val1) && val1 === val2);
    }

    pw1.addEventListener("focus", update);
    pw1.addEventListener("input", update);
    pw2.addEventListener("input", update);
  }

  function initRegisterRoleToggle() {
    var form = document.getElementById("patient-register-form");
    var patientBox = document.getElementById("patient-only-fields");
    var staffBox = document.getElementById("staff-only-fields");
    if (!form || !patientBox || !staffBox) return;

    var sync = function () {
      var chosen = form.querySelector('input[name="account_type"]:checked');
      var isStaff = chosen && chosen.value === "STAFF";
      patientBox.classList.toggle("d-none", isStaff);
      staffBox.classList.toggle("d-none", !isStaff);
    };

    form.querySelectorAll('input[name="account_type"]').forEach(function (radio) {
      radio.addEventListener("change", sync);
    });
    sync();
  }

  function initDemoLoginFill() {
    document.querySelectorAll("[data-fill-login]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var userInput = document.querySelector('input[name="username"]');
        var passInput = document.querySelector('input[name="password"]');
        if (userInput) userInput.value = btn.dataset.fillUser || "";
        if (passInput) passInput.value = btn.dataset.fillPass || "";
        var submit = document.querySelector('form button[type="submit"]');
        if (submit) submit.focus();
      });
    });
  }

  window.CityLabCopyLinks = initCopyLinks;

  document.addEventListener("DOMContentLoaded", function () {
    initToasts();
    initConfirmModal();
    initBlurValidation();
    initFilterSkeletons();
    initCopyLinks(document);
    initPasswordToggles();
    initRegisterChecklist();
    initRegisterRoleToggle();
    initDemoLoginFill();
  });
})();
