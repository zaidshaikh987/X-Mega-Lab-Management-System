(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var collectionRadios = document.querySelectorAll('input[name="collection_type"]');
    var addressGroup = document.getElementById("home-address-group");
    if (!collectionRadios.length || !addressGroup) {
      return;
    }

    function syncAddressVisibility() {
      var selected = document.querySelector('input[name="collection_type"]:checked');
      var isHome = selected && selected.value === "HOME_COLLECTION";
      addressGroup.classList.toggle("d-none", !isHome);
      var addressInput = addressGroup.querySelector("textarea, input");
      if (addressInput) {
        addressInput.required = Boolean(isHome);
      }
    }

    collectionRadios.forEach(function (radio) {
      radio.addEventListener("change", syncAddressVisibility);
    });
    syncAddressVisibility();
  });
})();
