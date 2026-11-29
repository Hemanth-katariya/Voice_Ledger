"use strict";

const LANGS = { "hi-IN": "Hindi", "te-IN": "Telugu", "en-IN": "English" };
const ICONS = { advance: "🤝", material: "🧱", expense: "🧾", cash_in: "💰" };
const CATEGORY_LABELS = { transport: "Transport", tools: "Tools", food: "Food", other: "Other" };

const rupees = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
const $ = (id) => document.getElementById(id);

function speechLang() {
  const saved = localStorage.getItem("speechLang");
  return LANGS[saved] ? saved : "hi-IN";
}

function formatDate(iso) {
  // iso is YYYY-MM-DD in IST from the server; build it as a local calendar date.
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", {
    weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
}

function formatTime(isoDateTime) {
  const t = new Date(isoDateTime);
  if (isNaN(t)) return "";
  return t.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" });
}

function entryTitle(e) {
  switch (e.type) {
    case "advance":
      return `Advance · ${e.person || "Unknown"}`;
    case "material": {
      const qty = e.quantity != null ? `${Number(e.quantity)} ${e.unit || ""}`.trim() + " " : "";
      const what = `${qty}${e.item || "Material"}`;
      return e.vendor ? `${cap(what)} · ${e.vendor}` : cap(what);
    }
    case "expense":
      return cap(e.item) || CATEGORY_LABELS[e.category] || "Expense";
    case "cash_in":
      return e.note ? `Cash received · ${e.note}` : "Cash received";
    default:
      return cap(e.type);
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function renderEntries(entries) {
  const list = $("entry-list");
  list.replaceChildren();
  $("entries-empty").hidden = entries.length > 0;

  for (const e of entries) {
    const li = el("li", "entry");
    li.append(el("span", "entry-icon", ICONS[e.type] || "•"));

    const main = el("div", "entry-main");
    main.append(el("div", "entry-title", entryTitle(e)));
    const meta = el("div", "entry-meta");
    if (e.payment === "upi") meta.append(el("span", "badge badge-upi", "UPI"));
    if (e.payment === "credit") meta.append(el("span", "badge badge-credit", "Udhaar"));
    if (e.type === "expense" && e.category && e.item) {
      meta.append(document.createTextNode(`${CATEGORY_LABELS[e.category] || cap(e.category)} · `));
    }
    meta.append(document.createTextNode(formatTime(e.created_at)));
    main.append(meta);
    li.append(main);

    const isIn = e.type === "cash_in";
    li.append(el("span", "entry-amount" + (isIn ? " in" : ""), (isIn ? "+" : "") + rupees(e.amount)));
    list.append(li);
  }
}

function renderToday(data) {
  $("site-name").textContent = data.site_name;
  $("today-date").textContent = formatDate(data.date);
  $("tile-spent").textContent = rupees(data.spent_today);
  $("tile-cash").textContent = rupees(data.cash_in_hand);
  $("tile-workers").textContent = String(data.attendance.total);
  $("tile-workers-sub").textContent = data.attendance.by_trade
    .map((t) => `${t.count} ${t.trade}`)
    .join(" · ");
  renderEntries(data.entries);
}

function renderStatus(status) {
  const speech = status.modes.speech === "sarvam"
    ? "Sarvam (auto language)"
    : `browser (${LANGS[speechLang()]})`;
  const u = status.modes.understanding;
  const understanding = u === "rules"
    ? "basic rules (AI key not set)"
    : u === "sarvam+gemini" ? "Sarvam AI, Gemini backup"
    : u === "sarvam" ? "Sarvam AI"
    : "Gemini";
  $("status-line").textContent = `Speech: ${speech} · Understanding: ${understanding}`;
}

let toastTimer;
function toast(message) {
  const t = $("toast");
  t.textContent = message;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, 2600);
}

async function getJSON(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(`${url} -> ${res.status}`);
  return res.json();
}

async function loadHome() {
  try {
    const [status, today] = await Promise.all([getJSON("/api/status"), getJSON("/api/today")]);
    $("load-error").hidden = true;
    renderStatus(status);
    renderToday(today);
  } catch (err) {
    console.error(err);
    $("load-error").hidden = false;
    $("status-line").textContent = "Offline: could not reach the server.";
  }
}

// Voice entry and the other screens arrive in later build steps.
$("mic-btn").addEventListener("click", () => toast("Voice entry is coming in the next build step."));
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => toast(`${btn.dataset.screen} screen is coming soon.`));
});

loadHome();
