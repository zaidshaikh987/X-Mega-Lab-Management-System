(function () {
  "use strict";

  var currentQuickViewItem = null;

  function syncCardButtons(items) {
    var keys = {};
    (items || []).forEach(function (row) {
      keys[row.kind + ":" + row.id] = true;
    });
    document.querySelectorAll("form[data-cart-form]").forEach(function (form) {
      var kind = form.getAttribute("data-item-kind") || "";
      var id = form.getAttribute("data-item-id") || "";
      var active = Boolean(keys[kind + ":" + id]);
      var btn = form.querySelector('button[type="submit"]');
      if (btn) {
        btn.textContent = active ? "Added" : "Add";
        btn.classList.toggle("btn-success", active);
        btn.classList.toggle("btn-primary", !active);
        btn.setAttribute("aria-pressed", active ? "true" : "false");
      }
    });
  }

  function renderDrawer(payload) {
    var cartBar = document.getElementById("catalog-cart-bar");
    var countEl = document.getElementById("catalog-cart-count");
    var totalEl = document.getElementById("catalog-cart-total");
    var drawerList = document.getElementById("drawer-cart-items");
    var drawerTotal = document.getElementById("drawer-cart-total");
    var fastingBox = document.getElementById("drawer-fasting-banner");
    var fastingHours = document.getElementById("drawer-fasting-hours");

    if (cartBar && countEl && totalEl) {
      countEl.textContent = String(payload.cart_count);
      totalEl.textContent = payload.cart_total;
      cartBar.classList.toggle("d-none", payload.cart_count === 0);
    }
    if (drawerTotal) drawerTotal.textContent = payload.cart_total;
    if (fastingBox && fastingHours) {
      var peak = parseInt(payload.cart_max_fasting || 0, 10);
      fastingHours.textContent = String(peak);
      fastingBox.classList.toggle("d-none", peak <= 0);
    }
    if (!drawerList) return;
    drawerList.innerHTML = "";
    if (!payload.cart_items || !payload.cart_items.length) {
      var empty = document.createElement("li");
      empty.className = "list-group-item px-0 text-muted small";
      empty.textContent = "No tests selected yet.";
      drawerList.appendChild(empty);
      return;
    }
    payload.cart_items.forEach(function (row) {
      var li = document.createElement("li");
      li.className = "list-group-item px-0 d-flex justify-content-between align-items-center gap-2";
      var left = document.createElement("div");
      var title = document.createElement("div");
      title.className = "fw-semibold small";
      title.textContent = row.name;
      var price = document.createElement("div");
      price.className = "price-value small text-teal";
      price.textContent = row.price;
      left.appendChild(title);
      left.appendChild(price);

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-outline-danger btn-sm";
      btn.setAttribute("data-drawer-remove", "");
      btn.setAttribute("data-item-kind", row.kind);
      btn.setAttribute("data-item-id", String(row.id));
      btn.textContent = "Remove";
      li.appendChild(left);
      li.appendChild(btn);
      drawerList.appendChild(li);
    });
    bindDrawerRemoveButtons();
  }

  function mutateCartForm(form) {
    var targetUrl = form.getAttribute("action") || "/booking/cart/add/";
    return fetch(targetUrl, {
      method: "POST",
      headers: { "X-Requested-With": "XMLHttpRequest" },
      body: new FormData(form)
    })
      .then(function (resp) {
        if (!resp.ok) throw new Error("Cart mutation failed");
        return resp.json();
      })
      .then(function (payload) {
        syncCardButtons(payload.cart_items);
        renderDrawer(payload);
        return payload;
      });
  }

  function bindDrawerRemoveButtons() {
    document.querySelectorAll("[data-drawer-remove]").forEach(function (btn) {
      if (btn.dataset.boundRemove === "1") return;
      btn.dataset.boundRemove = "1";
      btn.addEventListener("click", function () {
        var kind = btn.getAttribute("data-item-kind");
        var id = btn.getAttribute("data-item-id");
        var sel = 'form[data-cart-form][data-item-kind="' + kind + '"][data-item-id="' + id + '"]';
        var matchingForm = document.querySelector(sel);
        if (matchingForm) mutateCartForm(matchingForm);
      });
    });
  }

  function bindCartForms(root) {
    (root || document).querySelectorAll("form[data-cart-form]").forEach(function (form) {
      if (form.dataset.boundCart === "1") return;
      form.dataset.boundCart = "1";
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var btn = form.querySelector('button[type="submit"]');
        if (btn) btn.disabled = true;
        mutateCartForm(form)
          .catch(function () { form.submit(); })
          .finally(function () { if (btn) btn.disabled = false; });
      });
    });
  }

  function bindQuickViewModal(root) {
    var modalEl = document.getElementById("catalogQuickViewModal");
    if (!modalEl || typeof bootstrap === "undefined" || !bootstrap.Modal) return;
    var modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    var qvBtn = document.getElementById("qvCartToggleBtn");

    (root || document).querySelectorAll("[data-quick-view]").forEach(function (trigger) {
      if (trigger.dataset.boundQv === "1") return;
      trigger.dataset.boundQv = "1";
      trigger.addEventListener("click", function () {
        document.getElementById("qvTitle").textContent = trigger.getAttribute("data-qv-title") || "";
        document.getElementById("qvSubtitle").textContent = trigger.getAttribute("data-qv-subtitle") || "";
        document.getElementById("qvFasting").textContent = trigger.getAttribute("data-qv-fasting") || "";
        document.getElementById("qvReport").textContent = trigger.getAttribute("data-qv-report") || "";
        document.getElementById("qvNotes").textContent = trigger.getAttribute("data-qv-notes") || "";
        document.getElementById("qvPrice").textContent = trigger.getAttribute("data-qv-price") || "";
        document.getElementById("qvFullLink").href = trigger.getAttribute("data-qv-url") || "#";
        currentQuickViewItem = {
          kind: trigger.getAttribute("data-qv-kind"),
          id: trigger.getAttribute("data-qv-id")
        };
        if (qvBtn) {
          var cardForm = document.querySelector(
            'form[data-cart-form][data-item-kind="' + currentQuickViewItem.kind + '"][data-item-id="' + currentQuickViewItem.id + '"]'
          );
          var cardSubmit = cardForm ? cardForm.querySelector('button[type="submit"]') : null;
          var inCart = cardSubmit && cardSubmit.getAttribute("aria-pressed") === "true";
          qvBtn.textContent = inCart ? "Remove from booking" : "Add to booking";
        }
        modal.show();
      });
    });

    if (qvBtn && qvBtn.dataset.boundQvAction !== "1") {
      qvBtn.dataset.boundQvAction = "1";
      qvBtn.addEventListener("click", function () {
        if (!currentQuickViewItem) return;
        var targetForm = document.querySelector(
          'form[data-cart-form][data-item-kind="' + currentQuickViewItem.kind + '"][data-item-id="' + currentQuickViewItem.id + '"]'
        );
        if (targetForm) {
          mutateCartForm(targetForm).then(function () { modal.hide(); });
        }
      });
    }
  }

  window.CityLabCatalogDrawer = {
    rebind: function (root) {
      bindCartForms(root);
      bindQuickViewModal(root);
      bindDrawerRemoveButtons();
    }
  };
})();
