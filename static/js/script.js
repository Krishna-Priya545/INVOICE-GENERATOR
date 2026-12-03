document.addEventListener("DOMContentLoaded", () => {
  const invoiceForm = document.getElementById("invoiceForm");
  const itemsContainer = document.getElementById("itemsContainer");
  const addItemBtn = document.getElementById("addItemBtn");
  const amountPaidInput = document.getElementById("amountPaid");

  const liveSubtotal = document.getElementById("liveSubtotal");
  const totalAmountDisplay = document.getElementById("totalAmountDisplay");
  const balanceAmountDisplay = document.getElementById("balanceAmountDisplay");

  const tplCardsGrid = document.querySelector(".tpl-cards-grid");
  const templateKeyInput = document.getElementById("templateKeyInput");

  const bgColorInput = document.getElementById("bgColorInput");
  const labelColorInput = document.getElementById("labelColorInput");
  const fontColorInput = document.getElementById("fontColorInput");

  const bgColorPreset = document.getElementById("bgColorPreset");
  const labelColorPreset = document.getElementById("labelColorPreset");
  const fontColorPreset = document.getElementById("fontColorPreset");

  const logoInput = document.getElementById("logoInput");
  const sigInput = document.getElementById("sigInput");
  const logoPreview = document.getElementById("logoPreview");
  const sigPreview = document.getElementById("sigPreview");
  const logoStatusText = document.getElementById("logoStatusText");
  const sigStatusText = document.getElementById("sigStatusText");
  const previewLogoImg = document.getElementById("previewLogoImg");

  const custNameInput = document.getElementById("custNameInput");
  const custIdInput = invoiceForm
    ? invoiceForm.querySelector('input[name="customer_id"]')
    : null;
  const phoneInput = invoiceForm
    ? invoiceForm.querySelector('input[name="phone_number"]')
    : null;
  const emailInput = invoiceForm
    ? invoiceForm.querySelector('input[name="email_address"]')
    : null;
  const sendEmailBox = invoiceForm
    ? invoiceForm.querySelector('input[name="send_email"]')
    : null;
  const invNumInput = document.getElementById("invNumInput");
  const billingDateInput = document.getElementById("billingDateInput");
  const dueDateInput = document.getElementById("dueDateInput");

  const previewTemplateName = document.getElementById("previewTemplateName");
  const previewSheet = document.getElementById("previewSheet");
  const previewTheadRow = document.getElementById("previewTheadRow");
  const previewCustomerName = document.getElementById("previewCustomerName");
  const previewInvNumber = document.getElementById("previewInvNumber");
  const previewBillDate = document.getElementById("previewBillDate");
  const previewDueDate = document.getElementById("previewDueDate");
  const previewItemsBody = document.getElementById("previewItemsBody");
  const previewTotalVal = document.getElementById("previewTotalVal");
  const previewBalanceVal = document.getElementById("previewBalanceVal");

  const invoiceSearchInput = document.getElementById("invoiceCustomerSearch");
  const clearInvoiceSearchBtn = document.getElementById("clearInvoiceSearchBtn");
  const noSearchMatchesMsg = document.getElementById("noSearchMatchesMsg");

  const TEMPLATE_CLASSES = [
    "tpl-view-standard",
    "tpl-view-spreadsheet",
    "tpl-view-continental",
    "tpl-view-compact",
  ];

  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  let emailStatus = document.getElementById("liveEmailStatus");
  if (!emailStatus && emailInput && emailInput.parentElement) {
    emailStatus = document.createElement("small");
    emailStatus.id = "liveEmailStatus";
    emailStatus.style.display = "block";
    emailStatus.style.marginTop = "4px";
    emailStatus.style.fontSize = "12px";
    emailInput.parentElement.appendChild(emailStatus);
  }

  function updateEmailLiveState() {
    if (!emailInput || !emailStatus) return;
    const val = emailInput.value.trim();
    if (!val) {
      emailStatus.textContent = "Email address is required.";
      emailStatus.style.color = "#b91c1c";
      emailInput.setCustomValidity("Please enter a customer email address.");
      return;
    }
    if (!emailRegex.test(val)) {
      emailStatus.textContent = "Enter a valid email address (example: name@domain.com).";
      emailStatus.style.color = "#b91c1c";
      emailInput.setCustomValidity("Please enter a valid email address.");
    } else {
      emailStatus.textContent = "Valid email format.";
      emailStatus.style.color = "#15803d";
      emailInput.setCustomValidity("");
    }
  }

  function attachLiveInputFilters() {
    if (custNameInput) {
      custNameInput.addEventListener("input", () => {
        const cleaned = custNameInput.value.replace(/[^A-Za-z ]+/g, "");
        if (custNameInput.value !== cleaned) {
          custNameInput.value = cleaned;
        }
      });
    }

    if (custIdInput) {
      custIdInput.addEventListener("input", () => {
        const cleaned = custIdInput.value.replace(/\D+/g, "");
        if (custIdInput.value !== cleaned) {
          custIdInput.value = cleaned;
        }
      });
    }

    if (phoneInput) {
      phoneInput.addEventListener("input", () => {
        const cleaned = phoneInput.value.replace(/\D+/g, "").slice(0, 10);
        if (phoneInput.value !== cleaned) {
          phoneInput.value = cleaned;
        }
      });
    }

    if (invNumInput) {
      invNumInput.addEventListener("input", () => {
        const cleaned = invNumInput.value.replace(/\D+/g, "");
        if (invNumInput.value !== cleaned) {
          invNumInput.value = cleaned;
        }
      });
    }

    if (emailInput) {
      emailInput.addEventListener("input", updateEmailLiveState);
    }

    if (sendEmailBox) {
      sendEmailBox.addEventListener("change", updateEmailLiveState);
    }

    if (billingDateInput && dueDateInput) {
      if (billingDateInput.value) {
        dueDateInput.min = billingDateInput.value;
      }
      billingDateInput.addEventListener("change", () => {
        dueDateInput.min = billingDateInput.value || "";
      });
    }
  }

  function formatINR(num) {
    const safe = Number.isFinite(num) ? num : 0;
    return (
      "₹" +
      safe.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    );
  }

  function syncPresetToPicker(pickerEl, presetEl) {
    if (!pickerEl || !presetEl) return;
    const match = Array.from(presetEl.options).find(
      (opt) => opt.value.toLowerCase() === pickerEl.value.toLowerCase()
    );
    if (match) {
      presetEl.value = match.value;
    }
  }

  function applyTemplateLayoutClass(key) {
    if (!previewSheet) return;
    TEMPLATE_CLASSES.forEach((cls) => previewSheet.classList.remove(cls));
    previewSheet.classList.add(`tpl-view-${key || "standard"}`);
  }

  function syncPreviewColorsAndItems() {
    const bg = bgColorInput ? bgColorInput.value : "#eff6ff";
    const lbl = labelColorInput ? labelColorInput.value : "#1d4ed8";
    const fnt = fontColorInput ? fontColorInput.value : "#0f172a";
    const activeTpl = (templateKeyInput && templateKeyInput.value) || "standard";

    applyTemplateLayoutClass(activeTpl);

    if (previewSheet) {
      previewSheet.style.color = fnt;
      previewSheet.style.borderColor = `${lbl}55`;
      previewSheet.querySelectorAll(".preview-lbl").forEach((el) => {
        el.style.color = lbl;
      });
    }
    if (previewTheadRow) {
      previewTheadRow.style.backgroundColor = bg;
      previewTheadRow.style.color = lbl;
    }

    if (custNameInput && previewCustomerName) {
      previewCustomerName.textContent = custNameInput.value.trim() || "Customer Name";
    }
    if (invNumInput && previewInvNumber) {
      previewInvNumber.textContent = invNumInput.value.trim()
        ? `#${invNumInput.value.trim()}`
        : "#INV-AUTO";
    }
    if (billingDateInput && previewBillDate) {
      previewBillDate.textContent = billingDateInput.value || "—";
    }
    if (dueDateInput && previewDueDate) {
      previewDueDate.textContent = dueDateInput.value || "—";
    }

    let rawSum = 0;
    const rowsHtml = [];
    const itemRows = itemsContainer ? itemsContainer.querySelectorAll(".item-row-v2") : [];

    itemRows.forEach((row, idx) => {
      const typeSel = row.querySelector(".item-type-select");
      const customInp = row.querySelector(".item-custom-type");
      const selectedType = typeSel ? typeSel.value : "Product";
      const customTypeVal = customInp ? customInp.value.trim() : "";
      const displayType =
        selectedType === "Others" && customTypeVal ? customTypeVal : selectedType;

      const desc = row.querySelector(".item-desc")?.value.trim() || "Product or service";
      const qty = parseFloat(row.querySelector(".item-qty")?.value) || 0;
      const price = parseFloat(row.querySelector(".item-price")?.value) || 0;
      const lineAmt = qty * price;
      rawSum += lineAmt;

      const rowBg = activeTpl === "spreadsheet" && idx % 2 === 1 ? bg : "transparent";
      const prefix =
        activeTpl === "spreadsheet"
          ? `<span class="spread-idx">${idx + 1}.</span> [${displayType}] `
          : selectedType === "Others"
          ? `[${displayType}] `
          : "";

      rowsHtml.push(`
        <tr style="color: ${fnt}; background-color: ${rowBg};">
          <td>${prefix}${desc}</td>
          <td>${qty}</td>
          <td>${formatINR(price)}</td>
          <td>${formatINR(lineAmt)}</td>
        </tr>
      `);
    });

    if (previewItemsBody) {
      previewItemsBody.innerHTML = rowsHtml.join("");
    }

    const paid = parseFloat(amountPaidInput?.value) || 0;
    const balance = Math.max(rawSum - paid, 0);

    if (liveSubtotal) liveSubtotal.textContent = formatINR(rawSum);
    if (totalAmountDisplay) totalAmountDisplay.value = formatINR(rawSum);
    if (balanceAmountDisplay) balanceAmountDisplay.value = formatINR(balance);

    if (previewTotalVal) previewTotalVal.textContent = formatINR(rawSum);
    if (previewBalanceVal) previewBalanceVal.textContent = formatINR(balance);
  }

  if (tplCardsGrid) {
    tplCardsGrid.addEventListener("click", (e) => {
      const card = e.target.closest(".tpl-mini-card");
      if (!card) return;

      tplCardsGrid.querySelectorAll(".tpl-mini-card").forEach((c) => {
        c.classList.remove("selected");
      });
      card.classList.add("selected");

      const key = card.dataset.tplKey || "standard";
      const name = card.dataset.tplName || "Standard";
      const bg = card.dataset.bg || "#eff6ff";
      const lbl = card.dataset.label || "#1d4ed8";
      const fnt = card.dataset.font || "#0f172a";

      if (templateKeyInput) templateKeyInput.value = key;
      if (previewTemplateName) previewTemplateName.textContent = name;

      if (bgColorInput) {
        bgColorInput.value = bg;
        syncPresetToPicker(bgColorInput, bgColorPreset);
      }
      if (labelColorInput) {
        labelColorInput.value = lbl;
        syncPresetToPicker(labelColorInput, labelColorPreset);
      }
      if (fontColorInput) {
        fontColorInput.value = fnt;
        syncPresetToPicker(fontColorInput, fontColorPreset);
      }

      syncPreviewColorsAndItems();
    });
  }

  function hookColorPair(pickerEl, presetEl) {
    if (!pickerEl || !presetEl) return;
    pickerEl.addEventListener("input", () => {
      syncPresetToPicker(pickerEl, presetEl);
      syncPreviewColorsAndItems();
    });
    presetEl.addEventListener("change", () => {
      pickerEl.value = presetEl.value;
      syncPreviewColorsAndItems();
    });
  }

  hookColorPair(bgColorInput, bgColorPreset);
  hookColorPair(labelColorInput, labelColorPreset);
  hookColorPair(fontColorInput, fontColorPreset);

  function bindImagePreview(inputEl, imgEl, previewImgEl, statusEl) {
    if (!inputEl || !imgEl) return;
    inputEl.addEventListener("change", () => {
      const file = inputEl.files && inputEl.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = (ev) => {
        imgEl.src = ev.target.result;
        imgEl.classList.remove("hidden");
        if (previewImgEl) {
          previewImgEl.src = ev.target.result;
          previewImgEl.classList.remove("hidden");
        }
        if (statusEl) {
          statusEl.textContent = `Selected: ${file.name} (will auto-save)`;
        }
      };
      reader.readAsDataURL(file);
    });
  }

  bindImagePreview(logoInput, logoPreview, previewLogoImg, logoStatusText);
  bindImagePreview(sigInput, sigPreview, null, sigStatusText);

  function syncCustomTypeField(selectEl) {
    const row = selectEl.closest(".item-row-v2");
    if (!row) return;
    const customInput = row.querySelector(".item-custom-type");
    if (!customInput) return;

    if (selectEl.value === "Others") {
      customInput.classList.remove("hidden");
      customInput.required = true;
      customInput.focus();
    } else {
      customInput.classList.add("hidden");
      customInput.required = false;
      customInput.value = "";
    }
  }

  if (addItemBtn && itemsContainer) {
    addItemBtn.addEventListener("click", () => {
      const row = document.createElement("div");
      row.className = "item-row-v2";
      row.innerHTML = `
        <div class="type-col">
          <select name="item_type[]" class="item-type-select">
            <option value="Product" selected>Product</option>
            <option value="Service">Service</option>
            <option value="EdTech">EdTech</option>
            <option value="Others">Others</option>
          </select>
          <input
            type="text"
            name="item_custom_type[]"
            class="item-custom-type hidden"
            placeholder="Enter other type *"
          />
        </div>
        <input type="text" name="item_description[]" class="item-desc" placeholder="Product or service" required />
        <input type="number" name="item_qty[]" class="item-qty" value="1" min="0.01" step="any" required />
        <input type="number" name="item_price[]" class="item-price" placeholder="0.00" min="0" step="0.01" required />
        <button type="button" class="btn-remove-item" title="Remove item">✕</button>
      `;
      itemsContainer.appendChild(row);
      syncPreviewColorsAndItems();
    });
  }

  if (itemsContainer) {
    itemsContainer.addEventListener("change", (e) => {
      if (e.target.classList.contains("item-type-select")) {
        syncCustomTypeField(e.target);
        syncPreviewColorsAndItems();
      }
    });

    itemsContainer.addEventListener("input", syncPreviewColorsAndItems);

    itemsContainer.addEventListener("click", (e) => {
      if (e.target.classList.contains("btn-remove-item")) {
        const rows = itemsContainer.querySelectorAll(".item-row-v2");
        if (rows.length > 1) {
          e.target.closest(".item-row-v2").remove();
          syncPreviewColorsAndItems();
        }
      }
    });
  }

  if (invoiceForm) {
    invoiceForm.addEventListener("input", syncPreviewColorsAndItems);
    invoiceForm.addEventListener("change", syncPreviewColorsAndItems);

    invoiceForm.addEventListener("submit", (e) => {
      updateEmailLiveState();

      const errors = [];
      const nameVal = (custNameInput?.value || "").trim();
      const custIdVal = (custIdInput?.value || "").trim();
      const phoneVal = (phoneInput?.value || "").trim();
      const emailVal = (emailInput?.value || "").trim();
      const invNumVal = (invNumInput?.value || "").trim();
      const billVal = billingDateInput?.value || "";
      const dueVal = dueDateInput?.value || "";

      if (!nameVal || !/^[A-Za-z ]+$/.test(nameVal)) {
        errors.push("Customer name is required and must contain only alphabets and spaces.");
      }
      if (custIdVal && !/^\d+$/.test(custIdVal)) {
        errors.push("Customer ID must contain integers only.");
      }
      if (!phoneVal || !/^\d{10}$/.test(phoneVal)) {
        errors.push("Phone number is required and must be exactly 10 digits.");
      }
      if (!emailVal) {
        errors.push("Customer email address is required.");
      } else if (!emailRegex.test(emailVal)) {
        errors.push("Please enter a valid email address.");
      }
      if (invNumVal && !/^\d+$/.test(invNumVal)) {
        errors.push("Invoice number must contain integers only.");
      }
      if (billVal && dueVal && dueVal < billVal) {
        errors.push("Due date must be on or after the billing date.");
      }

      const rows = itemsContainer ? itemsContainer.querySelectorAll(".item-row-v2") : [];
      for (const row of rows) {
        const typeSel = row.querySelector(".item-type-select");
        const customInp = row.querySelector(".item-custom-type");
        if (typeSel && typeSel.value === "Others" && customInp) {
          customInp.classList.remove("hidden");
          customInp.required = true;
          if (!customInp.value.trim()) {
            errors.push("Please enter a custom value for 'Others' in the invoice item type.");
            customInp.focus();
            break;
          }
        }
      }

      if (errors.length > 0) {
        e.preventDefault();
        alert(errors.join("\n"));
        return;
      }

      syncPreviewColorsAndItems();
    });
  }

  function filterInvoicesByCustomer() {
    if (!invoiceSearchInput) return;
    const query = invoiceSearchInput.value.trim().toLowerCase();
    const rows = document.querySelectorAll(".records-table tbody tr");
    let visibleCount = 0;

    rows.forEach((row) => {
      const customerCell = row.querySelector("td:nth-child(2)");
      const customerName = (customerCell ? customerCell.textContent : "")
        .trim()
        .toLowerCase();
      const matches = !query || customerName.includes(query);
      row.classList.toggle("hidden", !matches);
      if (matches) visibleCount += 1;
    });

    if (noSearchMatchesMsg) {
      noSearchMatchesMsg.classList.toggle("hidden", visibleCount > 0);
    }
  }

  if (invoiceSearchInput) {
    invoiceSearchInput.addEventListener("input", filterInvoicesByCustomer);
  }

  if (clearInvoiceSearchBtn && invoiceSearchInput) {
    clearInvoiceSearchBtn.addEventListener("click", () => {
      invoiceSearchInput.value = "";
      filterInvoicesByCustomer();
      invoiceSearchInput.focus();
    });
  }

  function updateDashboardKpis(stats) {
    if (!stats) return;
    const kpiValues = document.querySelectorAll(".kpi-grid .kpi-value");
    if (kpiValues.length >= 4) {
      kpiValues[0].textContent = String(stats.total_count ?? 0);
      kpiValues[1].textContent = formatINR(Number(stats.total_billed) || 0);
      kpiValues[2].textContent = formatINR(Number(stats.total_collected) || 0);
      kpiValues[3].textContent = formatINR(Number(stats.total_pending) || 0);
    }
    const countBadge = document.getElementById("invoiceCountBadge");
    if (countBadge) {
      const cnt = Number(stats.total_count) || 0;
      countBadge.textContent = `${cnt} ${cnt === 1 ? "invoice" : "invoices"}`;
    }
  }

  document.querySelectorAll(".btn-delete-invoice").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      const invNum = btn.dataset.invoiceNumber || "this invoice";
      const confirmed = confirm(`Remove invoice ${invNum}? This action cannot be undone.`);
      if (!confirmed) return;

      const origText = btn.textContent;
      btn.textContent = "Removing...";
      btn.disabled = true;

      try {
        const res = await fetch(`/delete-invoice/${id}`, { method: "POST" });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          alert(data.message || "Failed to remove invoice.");
          return;
        }
        const row = btn.closest("tr");
        if (row) row.remove();
        updateDashboardKpis(data.stats);
        filterInvoicesByCustomer();
      } catch (err) {
        alert("Failed to remove invoice.");
      } finally {
        btn.textContent = origText;
        btn.disabled = false;
      }
    });
  });

  document.querySelectorAll(".btn-email").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      const origText = btn.textContent;
      btn.textContent = "Sending...";
      btn.disabled = true;

      try {
        const res = await fetch(`/email-invoice/${id}`, { method: "POST" });
        const data = await res.json();
        alert(data.message);
      } catch (err) {
        alert("Failed to send email.");
      } finally {
        btn.textContent = origText;
        btn.disabled = false;
      }
    });
  });

  attachLiveInputFilters();
  document.querySelectorAll(".item-type-select").forEach(syncCustomTypeField);
  syncPreviewColorsAndItems();
});