(function () {
  "use strict";

  function initStaffQueueFilter() {
    var searchInput = document.getElementById("staff-queue-search");
    var cards = Array.prototype.slice.call(document.querySelectorAll("[data-appt-card]"));
    var chipGroup = document.getElementById("staff-quick-chips");
    var countEl = document.getElementById("staff-queue-count");
    var emptyEl = document.getElementById("staff-queue-empty-filter");
    if (!searchInput || !cards.length) {
      return;
    }
    var activeChip = "ALL";

    function applyFilter() {
      var term = searchInput.value.trim().toLowerCase();
      var shown = 0;
      cards.forEach(function (card) {
        var text = card.getAttribute("data-appt-search") || "";
        var status = card.getAttribute("data-appt-status") || "";
        var collection = card.getAttribute("data-appt-collection") || "";
        var matchesText = !term || text.indexOf(term) !== -1;
        var matchesChip =
          activeChip === "ALL" ||
          (activeChip === "HOME" && collection === "HOME_COLLECTION") ||
          status === activeChip;
        var visible = matchesText && matchesChip;
        card.classList.toggle("d-none", !visible);
        if (visible) {
          shown += 1;
        }
      });
      if (countEl) {
        countEl.textContent = shown + " shown";
      }
      if (emptyEl) {
        emptyEl.classList.toggle("d-none", shown > 0);
      }
    }

    searchInput.addEventListener("input", applyFilter);
    if (chipGroup) {
      document.querySelectorAll("#staff-quick-chips [data-quick-filter], #staff-kpi-bar [data-quick-filter]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          activeChip = btn.getAttribute("data-quick-filter") || "ALL";
          chipGroup.querySelectorAll("[data-quick-filter]").forEach(function (other) {
            var selected = (other.getAttribute("data-quick-filter") || "") === activeChip;
            other.classList.toggle("btn-primary", selected);
            other.classList.toggle("btn-outline-secondary", !selected);
            other.setAttribute("aria-pressed", selected ? "true" : "false");
          });
          document.querySelectorAll("#staff-kpi-bar [data-quick-filter]").forEach(function (kpi) {
            var selected = (kpi.getAttribute("data-quick-filter") || "") === activeChip;
            kpi.classList.toggle("is-active", selected);
          });
          applyFilter();
        });
      });
    }
  }

  function bindRemoveButtons(tbody) {
    tbody.querySelectorAll("[data-remove-param-row]").forEach(function (btn) {
      if (btn.dataset.boundRemove === "1") {
        return;
      }
      btn.dataset.boundRemove = "1";
      btn.addEventListener("click", function () {
        var row = btn.closest("tr");
        if (!row) {
          return;
        }
        row.querySelectorAll("input").forEach(function (input) {
          input.value = "";
        });
        row.classList.add("d-none");
      });
    });
  }

  function initReportParamRows() {
    var tbody = document.getElementById("report-param-tbody");
    var template = document.getElementById("report-param-row-template");
    var addBtn = document.getElementById("add-param-row-btn");
    var prefillBtn = document.getElementById("prefill-tests-btn");
    var totalFormsInput = document.getElementById("id_params-TOTAL_FORMS");
    if (!tbody || !template || !addBtn || !totalFormsInput) {
      return;
    }

    function appendRow() {
      var idx = parseInt(totalFormsInput.value, 10);
      var html = template.innerHTML.replace(/__prefix__/g, String(idx));
      var holder = document.createElement("tbody");
      holder.innerHTML = html.trim();
      var newRow = holder.firstElementChild;
      if (!newRow) {
        return null;
      }
      tbody.appendChild(newRow);
      totalFormsInput.value = String(idx + 1);
      bindRemoveButtons(tbody);
      return newRow;
    }

    bindRemoveButtons(tbody);
    addBtn.addEventListener("click", function () {
      var row = appendRow();
      if (row) {
        var firstInput = row.querySelector("input");
        if (firstInput) {
          firstInput.focus();
        }
      }
    });

    if (prefillBtn) {
      var namesEl = document.getElementById("booked-test-names-data");
      prefillBtn.addEventListener("click", function () {
        if (!namesEl) {
          return;
        }
        var names = JSON.parse(namesEl.textContent || "[]");
        var visibleRows = Array.prototype.slice
          .call(tbody.querySelectorAll("tr[data-param-row]"))
          .filter(function (tr) {
            return !tr.classList.contains("d-none");
          });
        names.forEach(function (testName, idx) {
          while (idx >= visibleRows.length) {
            var added = appendRow();
            if (added) {
              visibleRows.push(added);
            } else {
              break;
            }
          }
          var targetRow = visibleRows[idx];
          var testInput = targetRow ? targetRow.querySelector('input[name$="-test_name"]') : null;
          if (testInput && !testInput.value.trim()) {
            testInput.value = testName;
          }
        });
      });
    }
  }

  function initCameraQrLookup() {
    var startBtn = document.getElementById("start-qr-camera-btn");
    var stopBtn = document.getElementById("stop-qr-camera-btn");
    var box = document.getElementById("qr-camera-box");
    var video = document.getElementById("qr-camera-preview");
    var statusEl = document.getElementById("qr-camera-status");
    var codeInput = document.getElementById("id_code");
    var form = document.getElementById("sample-lookup-form");
    if (!startBtn || !box || !video || !codeInput || !form) {
      return;
    }
    var activeStream = null;
    var rafId = null;

    function stopStream() {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
      }
      if (activeStream) {
        activeStream.getTracks().forEach(function (track) {
          track.stop();
        });
        activeStream = null;
      }
      box.classList.add("d-none");
    }

    function showStatus(text) {
      if (statusEl) {
        statusEl.textContent = text;
        statusEl.classList.remove("d-none");
      }
    }

    if (stopBtn) {
      stopBtn.addEventListener("click", stopStream);
    }

    startBtn.addEventListener("click", function () {
      if (!("BarcodeDetector" in window) || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showStatus("Live camera QR scanning is unavailable in this browser. Enter the CLB code or use a scanner above.");
        return;
      }
      var detector = new window.BarcodeDetector({ formats: ["qr_code"] });
      navigator.mediaDevices
        .getUserMedia({ video: { facingMode: "environment" } })
        .then(function (stream) {
          activeStream = stream;
          video.srcObject = stream;
          box.classList.remove("d-none");
          showStatus("Point the sample QR label at the camera.");
          return video.play();
        })
        .then(function () {
          function scanFrame() {
            if (!activeStream) {
              return;
            }
            detector
              .detect(video)
              .then(function (codes) {
                if (codes && codes.length && codes[0].rawValue) {
                  codeInput.value = codes[0].rawValue;
                  stopStream();
                  form.submit();
                  return;
                }
                rafId = window.requestAnimationFrame(scanFrame);
              })
              .catch(function () {
                rafId = window.requestAnimationFrame(scanFrame);
              });
          }
          scanFrame();
        })
        .catch(function () {
          stopStream();
          showStatus("Camera permission denied or no camera available. Enter the CLB sample ID above.");
        });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initStaffQueueFilter();
    initReportParamRows();
    initCameraQrLookup();
  });
})();
