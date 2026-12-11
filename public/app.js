const TOKEN_KEY = "sms_auth_token";
const USER_KEY = "sms_auth_user";

let currentSales = [];

const storageBadge = document.getElementById("storage-badge");
const userPill = document.getElementById("user-pill");
const loginLink = document.getElementById("login-link");
const logoutBtn = document.getElementById("logout-btn");
const guestOverview = document.getElementById("guest-overview");
const dashboardContent = document.getElementById("dashboard-content");

const kpiRevenue = document.getElementById("kpi-revenue");
const kpiRevenueSub = document.getElementById("kpi-revenue-sub");
const kpiHighest = document.getElementById("kpi-highest");
const kpiHighestSub = document.getElementById("kpi-highest-sub");
const kpiLowest = document.getElementById("kpi-lowest");
const kpiLowestSub = document.getElementById("kpi-lowest-sub");
const kpiBestseller = document.getElementById("kpi-bestseller");
const kpiBestsellerSub = document.getElementById("kpi-bestseller-sub");
const avgOrderBadge = document.getElementById("avg-order-badge");
const breakdownList = document.getElementById("breakdown-list");

const saleForm = document.getElementById("sale-form");
const saleAlert = document.getElementById("sale-alert");
const productNameInput = document.getElementById("product-name");
const categorySelect = document.getElementById("category");
const saleDateInput = document.getElementById("sale-date");
const quantityInput = document.getElementById("quantity");
const unitPriceInput = document.getElementById("unit-price");
const customerNameInput = document.getElementById("customer-name");
const totalPreviewValue = document.getElementById("total-preview-value");

const searchInput = document.getElementById("search-input");
const filterCategory = document.getElementById("filter-category");
const salesTbody = document.getElementById("sales-tbody");
const exportCsvBtn = document.getElementById("export-csv");

function formatCurrency(value) {
  const num = Number(value || 0);
  return `₹${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function redirectToLogin() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  window.location.href = "/login.html";
}

async function apiFetch(url, options = {}) {
  const token = getToken();
  if (!token) {
    redirectToLogin();
    throw new Error("No session token.");
  }

  const headers = {
    ...(options.headers || {}),
    Authorization: `Bearer ${token}`,
  };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    redirectToLogin();
    throw new Error("Session expired.");
  }

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.detail || "Request failed.");
  }
  return data;
}

function showSaleAlert(message, type = "error") {
  saleAlert.textContent = message;
  saleAlert.className = `alert visible ${type === "success" ? "alert-success" : "alert-error"}`;
}

function clearSaleAlert() {
  saleAlert.className = "alert";
  saleAlert.textContent = "";
}

function updateTotalPreview() {
  const qty = Number(quantityInput.value || 0);
  const price = Number(unitPriceInput.value || 0);
  totalPreviewValue.textContent = formatCurrency(qty * price);
}

function updateStorageBadge(mode) {
  if (String(mode || "").startsWith("supabase")) {
    storageBadge.textContent = "Supabase Connected";
    storageBadge.className = "badge badge-supabase";
  } else {
    storageBadge.textContent = "Local Demo Store";
    storageBadge.className = "badge badge-local";
  }
}

function renderAnalytics(analytics) {
  kpiRevenue.textContent = formatCurrency(analytics.total_revenue);
  kpiRevenueSub.textContent = `${analytics.total_transactions} transactions · ${analytics.total_units_sold} units`;
  avgOrderBadge.textContent = `Avg Sale: ${formatCurrency(analytics.average_sale_value)}`;

  if (analytics.highest_sale) {
    kpiHighest.textContent = formatCurrency(analytics.highest_sale.total_amount);
    kpiHighestSub.textContent = `${analytics.highest_sale.product_name} (${analytics.highest_sale.customer_name})`;
  } else {
    kpiHighest.textContent = formatCurrency(0);
    kpiHighestSub.textContent = "No records yet";
  }

  if (analytics.lowest_sale) {
    kpiLowest.textContent = formatCurrency(analytics.lowest_sale.total_amount);
    kpiLowestSub.textContent = `${analytics.lowest_sale.product_name} (${analytics.lowest_sale.customer_name})`;
  } else {
    kpiLowest.textContent = formatCurrency(0);
    kpiLowestSub.textContent = "No records yet";
  }

  if (analytics.best_selling_product) {
    kpiBestseller.textContent = analytics.best_selling_product.product_name;
    kpiBestsellerSub.textContent = `${analytics.best_selling_product.total_units} units · ${formatCurrency(analytics.best_selling_product.total_revenue)}`;
  } else {
    kpiBestseller.textContent = "—";
    kpiBestsellerSub.textContent = "0 units sold";
  }

  const breakdown = analytics.product_breakdown || [];
  if (breakdown.length === 0) {
    breakdownList.innerHTML = `<p class="card-subtitle">Add sales records to view product breakdown.</p>`;
    return;
  }

  const maxRevenue = Math.max(...breakdown.map((item) => item.total_revenue), 1);
  breakdownList.innerHTML = breakdown
    .map((item) => {
      const pct = Math.max(6, Math.round((item.total_revenue / maxRevenue) * 100));
      return `
        <div class="breakdown-item">
          <div class="breakdown-meta">
            <span class="breakdown-name">${escapeHtml(item.product_name)}</span>
            <span class="breakdown-stats tabular-nums">
              ${item.total_units} units · ${formatCurrency(item.total_revenue)}
            </span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width: ${pct}%"></div>
          </div>
        </div>
      `;
    })
    .join("");
}

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderSalesTable(sales) {
  if (!sales.length) {
    salesTbody.innerHTML = `
      <tr>
        <td colspan="9" style="text-align: center; color: var(--text-muted); padding: 2rem;">
          No matching sales records found.
        </td>
      </tr>
    `;
    return;
  }

  salesTbody.innerHTML = sales
    .map(
      (sale) => `
      <tr>
        <td class="tabular-nums">#${escapeHtml(sale.id)}</td>
        <td class="tabular-nums">${escapeHtml(sale.sale_date)}</td>
        <td><strong>${escapeHtml(sale.product_name)}</strong></td>
        <td><span class="category-chip">${escapeHtml(sale.category)}</span></td>
        <td>${escapeHtml(sale.customer_name)}</td>
        <td class="tabular-nums">${escapeHtml(sale.quantity)}</td>
        <td class="tabular-nums">${formatCurrency(sale.unit_price)}</td>
        <td class="tabular-nums"><strong>${formatCurrency(sale.total_amount)}</strong></td>
        <td>
          <button type="button" class="btn btn-danger-ghost" data-delete-id="${escapeHtml(sale.id)}">
            Delete
          </button>
        </td>
      </tr>
    `
    )
    .join("");
}

async function loadSales() {
  const params = new URLSearchParams();
  const search = searchInput.value.trim();
  const category = filterCategory.value;
  if (search) params.set("search", search);
  if (category && category !== "all") params.set("category", category);

  const query = params.toString() ? `?${params.toString()}` : "";
  const data = await apiFetch(`/api/sales${query}`);
  currentSales = data.sales || [];
  updateStorageBadge(data.storage_mode);
  renderSalesTable(currentSales);
}

async function loadAnalytics() {
  const data = await apiFetch("/api/analytics");
  updateStorageBadge(data.storage_mode);
  renderAnalytics(data.analytics);
}

async function refreshDashboard() {
  await Promise.all([loadSales(), loadAnalytics()]);
}

saleForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearSaleAlert();
  const submitBtn = document.getElementById("sale-submit");
  submitBtn.disabled = true;
  submitBtn.textContent = "Saving...";

  try {
    await apiFetch("/api/sales", {
      method: "POST",
      body: JSON.stringify({
        product_name: productNameInput.value.trim(),
        category: categorySelect.value,
        quantity: Number(quantityInput.value),
        unit_price: Number(unitPriceInput.value),
        customer_name: customerNameInput.value.trim() || "Walk-in Customer",
        sale_date: saleDateInput.value,
      }),
    });

    saleForm.reset();
    quantityInput.value = "1";
    saleDateInput.value = new Date().toISOString().slice(0, 10);
    updateTotalPreview();
    showSaleAlert("Sale record stored successfully.", "success");
    await refreshDashboard();
  } catch (err) {
    showSaleAlert(err.message || "Could not save sale record.");
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Save Sale Record";
  }
});

salesTbody.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-delete-id]");
  if (!button) return;
  const saleId = button.getAttribute("data-delete-id");
  button.disabled = true;

  try {
    await apiFetch(`/api/sales/${encodeURIComponent(saleId)}`, { method: "DELETE" });
    await refreshDashboard();
  } catch (err) {
    showSaleAlert(err.message || "Failed to delete sale record.");
    button.disabled = false;
  }
});

exportCsvBtn.addEventListener("click", () => {
  if (!currentSales.length) return;
  const headers = ["ID", "Date", "Product", "Category", "Customer", "Quantity", "Unit Price", "Total Amount"];
  const rows = currentSales.map((s) => [
    s.id,
    s.sale_date,
    `"${String(s.product_name).replaceAll('"', '""')}"`,
    `"${String(s.category).replaceAll('"', '""')}"`,
    `"${String(s.customer_name).replaceAll('"', '""')}"`,
    s.quantity,
    s.unit_price,
    s.total_amount,
  ]);
  const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "store_sales_records.csv";
  link.click();
});

quantityInput.addEventListener("input", updateTotalPreview);
unitPriceInput.addEventListener("input", updateTotalPreview);
searchInput.addEventListener("input", () => loadSales().catch(console.error));
filterCategory.addEventListener("change", () => loadSales().catch(console.error));
logoutBtn.addEventListener("click", redirectToLogin);

async function showGuestView() {
  guestOverview?.classList.remove("hidden");
  dashboardContent?.classList.add("hidden");
  loginLink?.classList.remove("hidden");
  logoutBtn?.classList.add("hidden");
  userPill.textContent = "Guest View";
  try {
    const res = await fetch("/api/health");
    if (res.ok) {
      const data = await res.json();
      updateStorageBadge(data.storage_mode);
    }
  } catch {
    // Ignore transient health check errors
  }
}

function showAuthenticatedView(user) {
  guestOverview?.classList.add("hidden");
  dashboardContent?.classList.remove("hidden");
  loginLink?.classList.add("hidden");
  logoutBtn?.classList.remove("hidden");
  userPill.textContent = user.full_name || user.email || "Authenticated User";
}

async function init() {
  if (!getToken()) {
    await showGuestView();
    return;
  }
  saleDateInput.value = new Date().toISOString().slice(0, 10);
  updateTotalPreview();

  try {
    const meData = await apiFetch("/api/auth/me");
    const user = meData.user || {};
    showAuthenticatedView(user);
    await refreshDashboard();
  } catch {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    await showGuestView();
  }
}

init();
