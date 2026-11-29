"use strict";

/* ================================================================ constants */

const LANGS = { "hi-IN": "Hindi", "te-IN": "Telugu", "en-IN": "English" };
const LANG_BCP = { hi: "hi-IN", te: "te-IN", en: "en-IN" };
const ICONS = { advance: "🤝", material: "🧱", expense: "🧾", cash_in: "💰" };
const CATEGORY_LABELS = { transport: "Transport", tools: "Tools", food: "Food", other: "Other" };
const TRADES = ["mason", "helper", "beldar", "labour", "carpenter", "worker"];

const SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;
const synth = window.speechSynthesis || null;

// Spoken phrases. Hindi is in Roman script, which reads fine aloud.
const T = {
  savePrompt: { hi: "Save karoon?", en: "Shall I save?", te: "సేవ్ చేయనా?" },
  saved: { hi: "Save ho gaya.", en: "Saved.", te: "సేవ్ అయింది." },
  fix: {
    hi: "Theek hai. Poori entry dobara boliye.",
    en: "Okay. Please say the full entry again.",
    te: "సరే. మళ్ళీ పూర్తిగా చెప్పండి.",
  },
  ask: {
    amount: { hi: "Kitne rupaye?", en: "How much?", te: "ఎంత రూపాయలు?" },
    person: { hi: "Kisko diya?", en: "Who was it given to?", te: "ఎవరికి ఇచ్చారు?" },
    vendor: { hi: "Kis dukaan se?", en: "From which shop?", te: "ఏ షాప్ నుండి?" },
  },
  questionSoon: {
    hi: "Sawaal ka jawab jaldi aayega. Abhi entry boliye.",
    en: "Answering questions is coming soon. Please say an entry.",
    te: "ప్రశ్నలకు జవాబులు త్వరలో వస్తాయి. ఇప్పుడు ఎంట్రీ చెప్పండి.",
  },
};

const YES_WORDS = ["haan", "han", "haa", "ha", "hanji", "yes", "yeah", "yep", "save", "theek", "thik",
  "ok", "okay", "sahi", "karo", "kar", "हाँ", "हां", "हा", "हाँजी", "ठीक", "सेव", "ओके", "सही", "करो", "कर",
  "సరే", "అవును", "ఓకే", "సేవ్", "చేయి"];
const NO_WORDS = ["nahi", "nahin", "nai", "na", "no", "nope", "galat", "wrong", "mat",
  "नहीं", "नही", "नहि", "ना", "गलत", "मत", "కాదు", "వద్దు", "లేదు", "తప్పు"];
const CANCEL_WORDS = ["cancel", "rehne", "chhodo", "chodo", "रद्द", "कैंसल", "छोड़ो", "रहने", "రద్దు"];

const MIC_ERRORS = {
  "not-allowed": "Microphone is blocked. Allow mic access for this site, or type instead.",
  "service-not-allowed": "Microphone is blocked. Allow mic access for this site, or type instead.",
  "audio-capture": "No microphone found. You can type instead.",
  "network": "Browser voice needs internet. You can type instead.",
  "language-not-supported": "This speech language is not supported here. You can type instead.",
};

/* ================================================================ small helpers */

const $ = (id) => document.getElementById(id);
const rupees = (n) => "₹" + Number(n || 0).toLocaleString("en-IN");
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");

function speechLang() {
  const saved = localStorage.getItem("speechLang");
  return LANGS[saved] ? saved : "hi-IN";
}
function readBackOn() {
  return localStorage.getItem("readBack") !== "off";
}
function langCode(lang) {
  const base = (lang || speechLang()).slice(0, 2);
  return LANG_BCP[base] ? base : "hi";
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

let toastTimer;
function toast(message, ms = 2800) {
  const t = $("toast");
  t.textContent = message;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, ms);
}

async function api(method, url, body) {
  const opts = { method, cache: "no-store", headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    throw new Error("Could not reach the server. Check the connection and try again.");
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : `Something went wrong (${res.status}).`;
    throw new Error(detail);
  }
  return data;
}

function toNumber(value) {
  if (value == null) return null;
  const n = Number(String(value).replace(/[,₹\s]/g, ""));
  return Number.isFinite(n) && String(value).trim() !== "" ? n : null;
}

/* ================================================================ home screen */

function formatDate(iso) {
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

async function loadHome() {
  try {
    const [status, today] = await Promise.all([api("GET", "/api/status"), api("GET", "/api/today")]);
    $("load-error").hidden = true;
    renderStatus(status);
    renderToday(today);
  } catch (err) {
    console.error(err);
    $("load-error").hidden = false;
    $("status-line").textContent = "Offline: could not reach the server.";
  }
}

/* ================================================================ speaking */

let voices = [];
function loadVoices() { voices = synth ? synth.getVoices() : []; }
if (synth) {
  loadVoices();
  if (synth.addEventListener) synth.addEventListener("voiceschanged", loadVoices);
}

function pickVoice(bcp) {
  const norm = (v) => v.lang.replace("_", "-");
  return voices.find((v) => norm(v) === bcp)
    || voices.find((v) => norm(v).startsWith(bcp.slice(0, 2)))
    || null;
}

/** Speak text; resolves when finished (or at once if read-back is off). */
function speak(text, lang) {
  return new Promise((resolve) => {
    if (!synth || !readBackOn() || !text) return resolve();
    synth.cancel();
    const u = new SpeechSynthesisUtterance(text);
    const bcp = LANG_BCP[langCode(lang)];
    // Roman Hindi sounds fine in an Indian English voice if no Hindi voice is installed.
    const voice = pickVoice(bcp) || (bcp === "hi-IN" ? pickVoice("en-IN") : null);
    if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = bcp; }
    u.rate = 0.95;
    let done = false;
    const finish = () => { if (!done) { done = true; clearTimeout(timer); resolve(); } };
    // Chrome sometimes never fires "end", so never wait forever.
    const timer = setTimeout(finish, 2500 + text.length * 110);
    u.onend = finish;
    u.onerror = finish;
    synth.speak(u);
  });
}

/* ================================================================ listening */

let activeRec = null;

function stopListening() {
  if (activeRec) {
    try { activeRec.abort(); } catch { /* already stopped */ }
    activeRec = null;
  }
}

// How long a pause means "I'm done talking". Chrome on its own stops at the
// first short pause, which cuts people off mid-sentence, so we decide instead.
const PAUSE = { entry: 2200, field: 1800, yesno: 1500 };
const WAIT_FOR_FIRST_WORD_MS = 8000;
const MAX_LISTEN_MS = 20000;

/**
 * Listen for one phrase. Resolves with the text ("" if nothing heard),
 * or null if cancelled. Rejects with a readable message on mic errors.
 * Keeps listening until the speaker pauses for `pauseMs`, or taps stop.
 */
function listen(onInterim, pauseMs = PAUSE.entry) {
  return new Promise((resolve, reject) => {
    const rec = new SR();
    rec.lang = speechLang();
    rec.interimResults = true;
    rec.continuous = true;
    rec.maxAlternatives = 1;
    let finalText = "";
    let interimText = "";
    let error = null;

    let pauseTimer = setTimeout(() => rec.stop(), WAIT_FOR_FIRST_WORD_MS);
    const maxTimer = setTimeout(() => rec.stop(), MAX_LISTEN_MS);

    rec.onresult = (ev) => {
      // Rebuild from all results each time: correct on desktop and Android.
      finalText = "";
      interimText = "";
      for (let i = 0; i < ev.results.length; i++) {
        const r = ev.results[i];
        if (r.isFinal) finalText += r[0].transcript + " ";
        else interimText += r[0].transcript;
      }
      if (onInterim) onInterim((finalText + interimText).trim());
      clearTimeout(pauseTimer);
      pauseTimer = setTimeout(() => rec.stop(), pauseMs);
    };
    rec.onerror = (ev) => { error = ev.error; };
    rec.onend = () => {
      clearTimeout(pauseTimer);
      clearTimeout(maxTimer);
      if (activeRec === rec) activeRec = null;
      if (error === "aborted") return resolve(null);
      if (error && error !== "no-speech") {
        return reject(new Error(MIC_ERRORS[error] || `Voice stopped (${error}). You can type instead.`));
      }
      resolve((finalText || interimText).trim());
    };

    activeRec = rec;
    try {
      rec.start();
    } catch (e) {
      activeRec = null;
      reject(new Error("Could not start the microphone. You can type instead."));
    }
  });
}

/* A "flow" is one voice conversation. Starting a new one, or touching the
   card by hand, cancels the old one so two never talk over each other. */
let flow = 0;
function newFlow() {
  flow += 1;
  stopListening();
  if (synth) synth.cancel();
  return flow;
}
const alive = (id) => id === flow;

function yesNo(text) {
  const t = " " + String(text || "").toLowerCase().replace(/[.,!?।]/g, " ") + " ";
  const has = (words) => words.some((w) => t.includes(" " + w + " "));
  if (has(CANCEL_WORDS)) return "cancel";
  if (has(NO_WORDS)) return "no";
  if (has(YES_WORDS)) return "yes";
  return null;
}

/* ================================================================ mic + typing on home */

let homeListening = false;

function setMicState(state) {
  const mic = $("mic-btn");
  mic.classList.toggle("listening", state === "listening");
  mic.classList.toggle("busy", state === "busy");
  $("mic-hint").textContent = state === "listening" ? "Listening… tap to stop"
    : state === "busy" ? "Understanding…"
    : "Tap and speak";
  mic.setAttribute("aria-label", state === "listening" ? "Stop listening" : "Tap to speak");
}

function showLive(text) {
  const live = $("live-text");
  live.hidden = !text;
  live.textContent = text || "";
}

async function onMicTap() {
  if (!SR) {
    $("no-voice").hidden = false;
    $("type-input").focus();
    return;
  }
  if (homeListening && activeRec) {
    activeRec.stop();          // finish now and use what was heard
    return;
  }
  const id = newFlow();
  homeListening = true;
  setMicState("listening");
  showLive("Listening…");
  let heard;
  try {
    heard = await listen((t) => { if (alive(id)) showLive(t || "Listening…"); });
  } catch (err) {
    homeListening = false;
    setMicState("idle");
    showLive("");
    toast(err.message, 4000);
    return;
  }
  homeListening = false;
  setMicState("idle");
  if (!alive(id) || heard === null) { showLive(""); return; }
  if (!heard) { showLive("Didn't hear anything. Tap the mic and try again."); return; }
  showLive(heard);
  await understand(heard, { voice: true, id });
}

async function onTypeSubmit(ev) {
  ev.preventDefault();
  const text = $("type-input").value.trim();
  if (!text) { $("type-input").focus(); return; }
  const id = newFlow();
  await understand(text, { voice: false, id });
}

async function parseText(text) {
  return api("POST", "/api/parse", { text, language: speechLang() });
}

async function understand(text, { voice, id }) {
  setMicState("busy");
  let result;
  try {
    result = await parseText(text);
  } catch (err) {
    setMicState("idle");
    toast(err.message, 4000);
    return;
  }
  setMicState("idle");
  if (!alive(id)) return;

  const lang = langCode(result.language);
  if (result.kind === "question") {
    toast(T.questionSoon.en, 4000);
    if (voice) speak(T.questionSoon[lang], lang);
    return;
  }
  if (!result.entries || !result.entries.length) {
    toast("Sorry, I did not understand. Try again or type it.", 4000);
    return;
  }
  showLive("");
  openCard(result.entries[0], text, lang);
  if (voice && voiceFlowOn()) {
    runVoiceConfirm(id);
  } else {
    focusFirstMissing();
  }
}

const voiceFlowOn = () => Boolean(SR && synth && readBackOn());

/* ================================================================ confirm card */

const card = { heard: "", lang: "hi", note: null, saving: false };

const form = () => $("card-form");
const currentType = () => $("f-type").value;

function setPayment(value) {
  for (const r of form().querySelectorAll('input[name="payment"]')) r.checked = r.value === value;
}
function getPayment() {
  const r = form().querySelector('input[name="payment"]:checked');
  return r ? r.value : "cash";
}

function addAttendanceRow(trade = "", count = "") {
  const row = el("div", "att-row");
  const tradeInput = el("input");
  tradeInput.type = "text";
  tradeInput.value = trade;
  tradeInput.placeholder = "trade";
  tradeInput.setAttribute("list", "trade-options");
  tradeInput.setAttribute("aria-label", "Trade");
  tradeInput.className = "att-trade";
  const countInput = el("input");
  countInput.type = "text";
  countInput.inputMode = "numeric";
  countInput.value = count;
  countInput.placeholder = "0";
  countInput.setAttribute("aria-label", "How many");
  countInput.className = "att-count";
  const remove = el("button", "btn btn-light remove", "✕");
  remove.type = "button";
  remove.setAttribute("aria-label", "Remove this trade");
  remove.addEventListener("click", () => { row.remove(); refreshMissing(); });
  row.append(tradeInput, countInput, remove);
  $("att-rows").append(row);
}

function ensureTradeList() {
  if ($("trade-options")) return;
  const list = el("datalist");
  list.id = "trade-options";
  for (const t of TRADES) { const o = el("option"); o.value = t; list.append(o); }
  document.body.append(list);
}

function applyTypeVisibility() {
  const type = currentType();
  for (const node of form().querySelectorAll("[data-for]")) {
    node.hidden = !node.dataset.for.split(" ").includes(type);
  }
  if (type === "attendance" && !$("att-rows").children.length) addAttendanceRow();
}

function fillForm(entry) {
  $("f-type").value = entry.type || "expense";
  $("f-amount").value = entry.amount != null ? String(entry.amount) : "";
  $("f-person").value = entry.person || "";
  $("f-vendor").value = entry.vendor || "";
  $("f-item").value = entry.item || "";
  $("f-quantity").value = entry.quantity != null ? String(entry.quantity) : "";
  $("f-unit").value = entry.unit || "";
  $("f-category").value = entry.category || "other";
  setPayment(entry.payment || "cash");
  card.note = entry.note || null;
  $("att-rows").replaceChildren();
  for (const row of entry.attendance || []) addAttendanceRow(row.trade, String(row.count));
  applyTypeVisibility();
  refreshMissing();
}

function readForm() {
  const type = currentType();
  const entry = {
    type,
    amount: toNumber($("f-amount").value),
    person: $("f-person").value.trim() || null,
    vendor: $("f-vendor").value.trim() || null,
    item: $("f-item").value.trim() || null,
    quantity: toNumber($("f-quantity").value),
    unit: $("f-unit").value.trim() || null,
    category: type === "expense" ? $("f-category").value : null,
    payment: getPayment(),
    note: card.note,
    attendance: null,
  };
  if (type === "attendance") {
    entry.attendance = [...$("att-rows").children]
      .map((row) => ({
        trade: row.querySelector(".att-trade").value.trim().toLowerCase(),
        count: toNumber(row.querySelector(".att-count").value),
      }))
      .filter((r) => r.trade && r.count > 0);
  }
  return entry;
}

/** Same rules as the server: what still has to be filled in. */
function computeMissing(e) {
  if (e.type === "attendance") return e.attendance && e.attendance.length ? [] : ["attendance"];
  const missing = [];
  if (!(e.amount > 0)) missing.push("amount");
  if (e.type === "advance" && !e.person) missing.push("person");
  if (e.type === "material" && !e.vendor) missing.push("vendor");
  return missing;
}

function refreshMissing() {
  const missing = computeMissing(readForm());
  for (const node of form().querySelectorAll("[data-field]")) {
    node.classList.toggle("missing", missing.includes(node.dataset.field));
  }
  return missing;
}

function focusFirstMissing() {
  const missing = refreshMissing();
  const ids = { amount: "f-amount", person: "f-person", vendor: "f-vendor" };
  if (missing.length && ids[missing[0]]) $(ids[missing[0]]).focus();
}

function showCardError(message) {
  const box = $("card-error");
  box.textContent = message || "";
  box.hidden = !message;
}

function setPill(text, listening = false) {
  const pill = $("card-voice");
  pill.hidden = !text;
  pill.classList.toggle("listening", listening);
  $("card-voice-text").textContent = text || "";
}

function openCard(entry, heard, lang) {
  card.heard = heard;
  card.lang = lang;
  $("card-heard").textContent = heard;
  showCardError("");
  setPill("");
  fillForm(entry);
  $("card").hidden = false;
  document.body.classList.add("sheet-open");
  $("card").querySelector(".sheet-inner").scrollTop = 0;
}

function closeCard() {
  newFlow();
  $("card").hidden = true;
  document.body.classList.remove("sheet-open");
  setPill("");
  showCardError("");
}

/* ---------------------------------------------------------------- read-back */

const ITEM_HI = { sand: "ret", brick: "eent", "stone chips": "gitti", "steel rod": "sariya" };
const CATEGORY_HI = { transport: "bhada", food: "khana", tools: "auzaar", other: "kharcha" };

function readbackText(e, lang) {
  const amt = e.amount != null ? String(e.amount) : "";
  const qty = e.quantity != null ? `${Number(e.quantity)} ${e.unit || ""} `.replace(/\s+/g, " ") : "";
  const rows = (e.attendance || []).map((r) => `${r.count} ${r.trade}`).join(", ");
  if (lang === "en") {
    const pay = { upi: " by UPI", credit: " on credit" }[e.payment] || "";
    switch (e.type) {
      case "advance": return `Advance of ${amt} rupees to ${e.person}${pay}.`;
      case "material": return `${qty}${e.item || "material"}${e.vendor ? " from " + e.vendor : ""} for ${amt} rupees${pay}.`;
      case "expense": return `${e.item || CATEGORY_LABELS[e.category] || "Expense"} ${amt} rupees${pay}.`;
      case "cash_in": return `Received ${amt} rupees${pay ? pay : " cash"}.`;
      default: return `Today ${rows} present.`;
    }
  }
  if (lang === "te") {
    const pay = { upi: " UPI ద్వారా", credit: " అప్పు" }[e.payment] || "";
    switch (e.type) {
      case "advance": return `${e.person} కి ${amt} రూపాయలు అడ్వాన్స్${pay}.`;
      case "material": return `${qty}${e.item || ""}${e.vendor ? ", " + e.vendor + " నుండి" : ""}, ${amt} రూపాయలు${pay}.`;
      case "expense": return `${e.item || CATEGORY_LABELS[e.category] || ""} ${amt} రూపాయలు${pay}.`;
      case "cash_in": return `${amt} రూపాయలు వచ్చాయి.`;
      default: return `ఈరోజు ${rows} వచ్చారు.`;
    }
  }
  const pay = { upi: " UPI se", credit: " udhaar" }[e.payment] || "";
  switch (e.type) {
    case "advance": return `${e.person} ko ${amt} rupaye advance${pay}.`;
    case "material": {
      const item = ITEM_HI[e.item] || e.item || "maal";
      return `${qty}${item}${e.vendor ? ", " + e.vendor + " se" : ""}, ${amt} rupaye${pay}.`;
    }
    case "expense": return `${e.item || CATEGORY_HI[e.category] || "kharcha"} ${amt} rupaye${pay}.`;
    case "cash_in": return `${amt} rupaye${pay || " cash"} mila.`;
    default: return `Aaj ${rows} aaye.`;
  }
}

/* ---------------------------------------------------------------- voice on the card */

/** Say something, then listen for the answer. Returns text, "" or null (stop). */
async function speakThenListen(prompt, id, listenHint, pauseMs = PAUSE.entry) {
  setPill("🔊 " + prompt);
  await speak(prompt, card.lang);
  if (!alive(id)) return null;
  setPill(listenHint || "Listening…", true);
  try {
    const answer = await listen((t) => { if (alive(id)) setPill("🎙 " + t, true); }, pauseMs);
    if (!alive(id)) return null;
    return answer;
  } catch (err) {
    if (alive(id)) setPill(err.message);
    return null;
  }
}

async function fillFieldFromSpeech(field, answer) {
  let value = null;
  try {
    const result = await parseText(answer);
    const entry = result.entries && result.entries[0];
    if (entry && entry[field] != null) value = entry[field];
  } catch { /* fall back below */ }

  if (field === "amount") {
    if (value == null) {
      const digits = answer.replace(/[,\s]/g, "").match(/\d+/);
      value = digits ? Number(digits[0]) : null;
    }
    if (value) $("f-amount").value = String(value);
  } else {
    if (!value) {
      // Use the words as the name, minus trailing "ko"/"se" and honorifics.
      value = answer
        .split(/\s+/)
        .filter((w) => !["ko", "se", "को", "से", "bhai", "ji", "भाई", "जी"].includes(w.toLowerCase()))
        .map((w) => (/^[a-z]+$/.test(w) ? cap(w) : w))
        .join(" ")
        .trim();
    }
    if (value) $(field === "person" ? "f-person" : "f-vendor").value = value;
  }
  refreshMissing();
}

async function runVoiceConfirm(id) {
  // 1. Ask for anything missing, one field at a time.
  for (const field of computeMissing(readForm())) {
    if (!T.ask[field]) break;
    const answer = await speakThenListen(T.ask[field][card.lang], id, "Listening…", PAUSE.field);
    if (!alive(id) || answer === null) return;
    if (!answer || yesNo(answer) === "no") continue;
    await fillFieldFromSpeech(field, answer);
    if (!alive(id)) return;
  }
  if (computeMissing(readForm()).length) {
    setPill("Fill the highlighted box, then tap Save.");
    return;
  }
  // 2. Read it back and wait for yes / no.
  await confirmByVoice(id);
}

async function confirmByVoice(id) {
  const prompt = readbackText(readForm(), card.lang) + " " + T.savePrompt[card.lang];
  for (let attempt = 0; attempt < 2; attempt++) {
    const answer = await speakThenListen(
      attempt === 0 ? prompt : T.savePrompt[card.lang], id, "Listening… say haan (yes) or nahi (no)",
      PAUSE.yesno);
    if (!alive(id) || answer === null) return;
    const said = yesNo(answer);
    if (said === "yes") return saveCard();
    if (said === "no") return fixByVoice(id);
    if (said === "cancel") return closeCard();
    if (answer) { setPill(`Heard "${answer}". Tap Save, or Fix by voice.`); return; }
  }
  setPill("Tap Save when ready.");
}

async function fixByVoice(id) {
  const answer = await speakThenListen(T.fix[card.lang], id, "Listening… say the full entry again");
  if (!alive(id) || answer === null) return;
  if (!answer) { setPill("Didn't hear anything. Tap Fix by voice to try again."); return; }
  let result;
  try {
    result = await parseText(answer);
  } catch (err) {
    setPill(err.message);
    return;
  }
  if (!alive(id)) return;
  if (result.kind !== "entries" || !result.entries.length) {
    setPill("Didn't understand that. Edit the boxes, or tap Fix by voice.");
    return;
  }
  card.heard = answer;
  card.lang = langCode(result.language);
  $("card-heard").textContent = answer;
  fillForm(result.entries[0]);
  if (voiceFlowOn()) await runVoiceConfirm(id);
  else setPill("");
}

/* ---------------------------------------------------------------- save */

async function saveCard() {
  if (card.saving) return;
  newFlow();
  const entry = readForm();
  const missing = refreshMissing();
  if (missing.length) {
    setPill("");
    showCardError("Fill the highlighted box first.");
    focusFirstMissing();
    return;
  }
  card.saving = true;
  const btn = $("btn-save");
  btn.disabled = true;
  btn.textContent = "Saving…";
  try {
    await api("POST", "/api/entries", { ...entry, spoken_text: card.heard, language: card.lang });
  } catch (err) {
    setPill("");
    showCardError(err.message);
    return;
  } finally {
    card.saving = false;
    btn.disabled = false;
    btn.textContent = "Save";
  }
  const lang = card.lang;
  closeCard();
  $("type-input").value = "";
  showLive("");
  toast(entry.type === "attendance" ? "Attendance saved ✓" : "Saved ✓");
  speak(T.saved[lang], lang);
  loadHome();
}

/* ================================================================ wiring */

function init() {
  ensureTradeList();
  if (!SR) $("no-voice").hidden = false;

  $("mic-btn").addEventListener("click", onMicTap);
  $("type-form").addEventListener("submit", onTypeSubmit);

  $("f-type").addEventListener("change", () => { applyTypeVisibility(); refreshMissing(); });
  form().addEventListener("input", () => { showCardError(""); refreshMissing(); });
  form().addEventListener("submit", (ev) => { ev.preventDefault(); saveCard(); });
  // Touching the card by hand stops the voice conversation.
  form().addEventListener("focusin", () => { newFlow(); setPill(""); });
  $("att-add").addEventListener("click", () => { addAttendanceRow(); refreshMissing(); });

  $("btn-save").addEventListener("click", saveCard);
  $("btn-cancel").addEventListener("click", closeCard);
  $("btn-fix").addEventListener("click", () => {
    if (!SR) { showCardError("Voice works in Chrome. Edit the boxes instead."); return; }
    showCardError("");
    fixByVoice(newFlow());
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !$("card").hidden) closeCard();
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => toast(`${btn.dataset.screen} screen is coming soon.`));
  });

  loadHome();
}

init();
