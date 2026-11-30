// Set window.PRICE_SUGGEST_API_URL before this script when deployed.
const API_URL = window.PRICE_SUGGEST_API_URL || "http://127.0.0.1:8000";
const CONDITION_IDS = { New: 1, "Like new": 2, Good: 3, Fair: 4, Poor: 5 };
const $ = (selector) => document.querySelector(selector);

const form = $("#suggest-form");
const title = $("#title");
const category1 = $("#category-level-1");
const category2 = $("#category-level-2");
const category3 = $("#category-level-3");
const condition = $("#condition");
const brand = $("#brand");
const submitButton = $("#submit-button");
const exampleButton = $("#example-button");
const status = $("#status");
const results = $("#results");
const priceTiers = $("#price-tiers");
const listingPrice = $("#listing-price");
const similarItems = $("#similar-items");
const noSimilar = $("#no-similar");
const categoryPath = $("#category-path");

let categories = {};
let brands = {};

function showStatus(message, isError = false) {
  status.textContent = message;
  status.classList.toggle("error", isError);
  status.hidden = false;
}

function startWaiting(message) {
  showStatus(message);
  return setTimeout(() => showStatus("Waking up the model…"), 5000);
}

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, options);
  const text = await response.text();
  let data;

  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }

  if (!response.ok) {
    const detail = data.detail;
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join("; ") : detail || `Request failed (${response.status})`);
  }
  return data;
}

function setOptions(select, items, placeholder) {
  select.replaceChildren(new Option(placeholder, ""));
  for (const [label, value] of items) select.add(new Option(label, value));
  select.disabled = items.length === 0;
}

function updateSubcategories() {
  const subcategories = Object.keys(categories[category1.value] || {});
  setOptions(category2, subcategories.map((name) => [name, name]), "Choose a subcategory");
  setOptions(category3, [], "Choose a subcategory first");
  category3.closest("label").hidden = false;

  $("#brand-options").replaceChildren(
    ...(brands[category1.value] || []).map((name) => new Option(name, name)),
  );
}

function updateLeafCategories() {
  const leaves = categories[category1.value]?.[category2.value] || [];
  setOptions(category3, leaves.map((item) => [item.label, item.value]), "Choose a category");

  // only "General" -> no real choice: select it and hide the third dropdown
  const onlyGeneral = leaves.length === 1;
  if (onlyGeneral) category3.value = leaves[0].value;
  category3.closest("label").hidden = onlyGeneral;
}

function formatPrice(value) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function renderPrices(prices) {
  const tiers = [
    ["bargain", "Bargain"],
    ["optimal", "Optimal"],
    ["premium", "Premium"],
  ];

  priceTiers.replaceChildren(element("span", "price-gradient", ""));
  for (const [key, label] of tiers) {
    const button = element("button", "tier-point", "");
    button.type = "button";
    button.setAttribute("aria-pressed", String(key === "optimal"));
    button.append(
      element("span", "tier-marker", ""),
      element("span", "tier-label", label),
      element("span", "tier-price", formatPrice(prices[key])),
    );
    button.firstChild.setAttribute("aria-hidden", "true");
    button.addEventListener("click", () => {
      listingPrice.value = Number(prices[key]).toFixed(2);
      for (const point of priceTiers.querySelectorAll(".tier-point")) {
        point.setAttribute("aria-pressed", String(point === button));
      }
    });
    priceTiers.append(button);
  }
}

function renderSimilar(items) {
  similarItems.replaceChildren();
  noSimilar.hidden = items.length > 0;

  for (const item of items) {
    const info = element("div", "similar-info", "");
    info.append(
      element("p", "similar-name", item.name),
      element("p", "similar-condition", item.condition || "Condition not listed"),
    );

    const badgeText = item.source === "Sold" ? "Sold" : "Listed";
    const meta = element("div", "similar-meta", "");
    meta.append(
      element("span", "similar-price", formatPrice(item.price)),
      element("span", `source-badge ${badgeText.toLowerCase()}`, badgeText),
    );

    const card = element("article", "similar-card", "");
    card.append(info, meta);
    similarItems.append(card);
  }
}

function renderResults(data) {
  renderPrices(data.prices);
  renderSimilar(data.similar || []);
  listingPrice.value = Number(data.prices.optimal).toFixed(2);
  categoryPath.textContent = category3.value;
  results.hidden = false;
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function loadOptions() {
  const timer = startWaiting("Loading categories…");
  try {
    const options = await request("/options");
    categories = options.categories;
    brands = options.brands;

    setOptions(
      category1,
      Object.keys(categories).sort().map((name) => [name, name]),
      "Choose a category",
    );
    setOptions(category2, [], "Choose a main category first");
    setOptions(category3, [], "Choose a subcategory first");

    for (const [name, id] of Object.entries(CONDITION_IDS)) {
      condition.add(new Option(`${name} · ${id}`, name));
    }
    submitButton.disabled = false;
    exampleButton.disabled = false;
    status.hidden = true;
  } catch (error) {
    showStatus(`Couldn't load categories: ${error.message}`, true);
  } finally {
    clearTimeout(timer);
  }
}

category1.addEventListener("change", updateSubcategories);
category2.addEventListener("change", updateLeafCategories);

exampleButton.addEventListener("click", () => {
  results.hidden = true;
  status.hidden = true;
  title.value = "iPhone 13 128GB unlocked";
  brand.value = "Apple";
  condition.value = "Good";
  category1.value = "Electronics";
  category1.dispatchEvent(new Event("change"));
  category2.value = "Cell phones & accessories";
  category2.dispatchEvent(new Event("change"));
  category3.value = "Electronics > Cell phones & accessories > Cell phones & smartphones";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;

  results.hidden = true;
  submitButton.disabled = true;
  const timer = startWaiting("Calculating…");
  try {
    const data = await request("/suggest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: title.value.trim(),
        category: category3.value,
        condition: condition.value,
        brand: brand.value.trim() || null,
      }),
    });
    status.hidden = true;
    renderResults(data);
  } catch (error) {
    showStatus(error.message || "Something went wrong, try again.", true);
  } finally {
    clearTimeout(timer);
    submitButton.disabled = false;
  }
});

loadOptions();
