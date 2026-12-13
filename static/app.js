"use strict";

/* ================================================================ constants */

const LANGS = { "hi-IN": "Hindi", "te-IN": "Telugu", "en-IN": "English" };
const LANG_BCP = { hi: "hi-IN", te: "te-IN", en: "en-IN" };
const ICONS = { advance: "🤝", wage: "💵", material: "🧱", expense: "🧾", shop_payment: "🏪",
  cash_in: "💰", attendance: "👷" };
const CATEGORY_LABELS = { transport: "Transport", tools: "Tools", food: "Food", other: "Other" };
const TRADES = ["mason", "helper", "beldar", "labour", "carpenter", "worker"];

const SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;
const synth = window.speechSynthesis || null;

// Spoken phrases. Hindi is in Roman script, which reads fine aloud.
const T = {
  savePrompt: { hi: "Save karoon?", en: "Shall I save?", te: "సేవ్ చేయనా?" },
  yesterday: { hi: "Kal ki entry.", en: "Yesterday's entry.", te: "నిన్నటి ఎంట్రీ." },
  saved: { hi: "Save ho gaya.", en: "Saved.", te: "సేవ్ అయింది." },
  fix: {
    hi: "Kya badalna hai? Sahi rakam ya naam boliye.",
    en: "What should I change? Say the right amount or name.",
    te: "ఏమి మార్చాలి? సరైన మొత్తం లేదా పేరు చెప్పండి.",
  },
  unclear: { hi: "Samjha nahi. Save karoon? Haan ya nahi?", en: "Sorry, I missed that. Save it? Yes or no?",
    te: "అర్థం కాలేదు. సేవ్ చేయనా? అవును లేదా కాదు?" },
  ask: {
    amount: { hi: "Kitne rupaye?", en: "How much?", te: "ఎంత రూపాయలు?" },
    person: { hi: "Kisko diya?", en: "Who was it given to?", te: "ఎవరికి ఇచ్చారు?" },
    vendor: { hi: "Kis dukaan se?", en: "From which shop?", te: "ఏ షాప్ నుండి?" },
    vendorTo: { hi: "Kis dukaan ko diya?", en: "Which shop was paid?", te: "ఏ షాపుకు ఇచ్చారు?" },
    type: { hi: "Advance ya mazdoori?", en: "Advance or wages?", te: "అడ్వాన్స్ లేదా కూలి?" },
  },
};

// Answers to "Advance ya mazdoori?" (lowercase; Devanagari without nukta)
const WAGE_ANSWERS = ["mazdoori", "majdoori", "mazduri", "majduri", "majoori", "majuri", "dihadi", "dihari",
  "hafta", "salary", "wage", "wages", "pagar", "tankhwah", "tankha", "मजदूरी", "दिहाडी", "हफ्ता", "तनख्वाह",
  "सैलरी", "पगार", "वेतन", "కూలి", "కూలీ", "జీతం"];
const ADVANCE_ANSWERS = ["advance", "adv", "edvance", "peshgi", "एडवांस", "अडवांस", "एडवान्स", "पेशगी",
  "అడ్వాన్స్", "అడ్వాన్సు"];

/** "mazdoori" -> "wage", "advance" -> "advance", anything else -> null. */
function typeFromAnswer(text) {
  const t = String(text || "").toLowerCase().replace(/़/g, "");
  const has = (words) => words.some((w) => t.includes(w));
  const wage = has(WAGE_ANSWERS), advance = has(ADVANCE_ANSWERS);
  if (wage === advance) return null;          // neither, or both: ask again by tap
  return wage ? "wage" : "advance";
}

// "Samjha nahi": said when a sentence is not something the ledger can record.
// The examples show the kinds of things it can record; any wording works, not just these.
const UNCLEAR = {
  hi: { text: "Samjha nahi. Phir se boliye, ya neeche se ek chuniye.",
    examples: ["Ramesh ko 500 advance diya", "3 bag cement 1200 mein", "aaj 5 mason aaye", "aaj kitna kharcha hua"] },
  en: { text: "Sorry, I did not catch that. Say it again, or pick one below.",
    examples: ["gave Ramesh 500 advance", "3 bags cement for 1200", "5 masons came today", "how much did we spend today"] },
  te: { text: "అర్థం కాలేదు. మళ్ళీ చెప్పండి, లేదా కింద ఒకటి ఎంచుకోండి.",
    examples: ["రమేష్ కు 500 అడ్వాన్స్ ఇచ్చాను", "3 బస్తాల సిమెంట్ 1200", "ఈరోజు 5 మేస్త్రీలు వచ్చారు", "ఈరోజు ఎంత ఖర్చు అయింది"] },
};
// "2 mason chale gaye": people left. Attendance counts who came, so ask for that.
const LEFT = {
  hi: { text: "Hazri mein aaye hue log likhte hain. Kitne aaye, woh boliye. Zyada likh diya ho to: 2 mason kam karo.",
    examples: ["aaj 5 mason aaye", "2 mason kam karo"] },
  en: { text: "Attendance counts who came. Tell me how many came. If too many are marked, say: reduce 2 masons.",
    examples: ["5 masons came today", "reduce 2 masons"] },
  te: { text: "హాజరులో వచ్చిన వాళ్ళనే రాస్తాము. ఎంత మంది వచ్చారో చెప్పండి. ఎక్కువ రాస్తే: 2 మేస్త్రీలు తగ్గించండి.",
    examples: ["ఈరోజు 5 మేస్త్రీలు వచ్చారు", "2 మేస్త్రీలు తగ్గించండి"] },
};
// The sentence said it has not happened: "500 nahi diya", "500 dena hai".
const NOT_DONE = {
  hi: { text: "Yeh abhi hua nahi, isliye save nahi kiya. Paise de dein tab boliye.",
    examples: ["Ramesh ko 500 advance diya"] },
  en: { text: "That has not happened yet, so nothing was saved. Tell me when the money is given.",
    examples: ["gave Ramesh 500 advance"] },
  te: { text: "ఇది ఇంకా జరగలేదు, అందుకే సేవ్ చేయలేదు. డబ్బు ఇచ్చాక చెప్పండి.",
    examples: ["రమేష్ కు 500 అడ్వాన్స్ ఇచ్చాను"] },
};
// "2 bag cement kam aaya": the delivery was short. That is not money spent.
const SHORT = {
  hi: { text: "Kam aaya maal kharcha nahi hai, isliye save nahi kiya. Jitna maal aaya aur jitne paise diye, woh boliye.",
    examples: ["Balaji Traders se 8 bag cement 3200 mein"] },
  en: { text: "Goods that came short are not money spent, so nothing was saved. Tell me what came and what you paid.",
    examples: ["8 bags cement from Balaji Traders for 3200"] },
  te: { text: "తక్కువ వచ్చిన సరుకు ఖర్చు కాదు, అందుకే సేవ్ చేయలేదు. ఎంత వచ్చింది, ఎంత ఇచ్చారో చెప్పండి.",
    examples: ["బాలాజీ ట్రేడర్స్ నుండి 8 బస్తాల సిమెంట్ 3200"] },
};
const T_NAV = {
  opening: { hi: "{screen} khol raha hoon.", en: "Opening {screen}.", te: "{screen} తెరుస్తున్నాను." },
  atHome: { hi: "Aap home par hi hain.", en: "You are already on the home screen.", te: "మీరు ఇప్పటికే హోమ్‌లో ఉన్నారు." },
  sharing: { hi: "Summary taiyaar hai. WhatsApp ka hara button dabaiye.",
    en: "The summary is ready. Tap the green WhatsApp button.",
    te: "సమ్మరీ సిద్ధంగా ఉంది. పచ్చని WhatsApp బటన్ నొక్కండి." },
  screens: {
    ledger: { hi: "Ledger", en: "the ledger", te: "లెడ్జర్" },
    people: { hi: "People", en: "People", te: "పీపుల్" },
    summary: { hi: "Summary", en: "the summary", te: "సమ్మరీ" },
    settings: { hi: "Settings", en: "Settings", te: "సెట్టింగ్స్" },
    home: { hi: "Home", en: "home", te: "హోమ్" },
  },
};
const SAID_LABEL = { hi: "Aapne kaha", en: "You said", te: "మీరు చెప్పారు" };
const ASKED_LABEL = "You asked";

// Spoken and shown when the munshi changes or deletes the entry saved a moment ago.
const T_CMD = {
  none: { hi: "Abhi koi entry nahi mili. Pehle ek entry save kijiye.",
    en: "I found no entry saved in this session. Save one first.",
    te: "ఈ సెషన్‌లో సేవ్ చేసిన ఎంట్రీ లేదు. ముందు ఒకటి సేవ్ చేయండి." },
  gone: { hi: "Woh entry ab nahi mili. Shayad pehle hi hat chuki hai.",
    en: "That entry is already gone.", te: "ఆ ఎంట్రీ ఇప్పటికే లేదు." },
  noAmount: { hi: "Is entry mein amount nahi hota.", en: "This entry has no amount to change.",
    te: "ఈ ఎంట్రీలో మార్చడానికి అమౌంట్ లేదు." },
  same: { hi: "Amount pehle se {new} rupaye hai.", en: "The amount is already {new} rupees.",
    te: "అమౌంట్ ఇప్పటికే {new} రూపాయలు." },
  deleteQ: { hi: "Yeh entry delete karoon?", en: "Delete this entry?", te: "ఈ ఎంట్రీని తొలగించనా?" },
  editQ: { hi: "Amount {old} se {new} rupaye karoon?", en: "Change the amount from {old} to {new} rupees?",
    te: "అమౌంట్ {old} నుండి {new} రూపాయలకు మార్చనా?" },
  deleted: { hi: "Entry delete ho gayi.", en: "Entry deleted.", te: "ఎంట్రీ తొలగించబడింది." },
  changed: { hi: "Amount badal diya.", en: "Amount changed.", te: "అమౌంట్ మార్చబడింది." },
  nothing: { hi: "Theek hai, kuch nahi badla.", en: "Okay, nothing was changed.", te: "సరే, ఏమీ మార్చలేదు." },
  again: { hi: "Haan ya nahi?", en: "Yes or no?", te: "అవును లేదా కాదు?" },
  yesDelete: { hi: "Haan, delete karo", en: "Yes, delete", te: "అవును, తొలగించు" },
  yesEdit: { hi: "Haan, badlo", en: "Yes, change it", te: "అవును, మార్చు" },
  no: { hi: "Nahi", en: "No", te: "వద్దు" },
};

// Hands-free mode: after a save the app asks for the next entry
const T_NEXT = {
  next: { hi: "Agla?", en: "Next?", te: "తరువాత?" },
  bye: { hi: "Theek hai, band kar diya.", en: "Okay, stopped.", te: "సరే, ఆపేశాను." },
  silent: { hi: "Kuch sunai nahi diya, isliye band kar diya.", en: "I heard nothing, so I stopped.",
    te: "ఏమీ వినిపించలేదు, అందుకే ఆపేశాను." },
};
const STOP_WORDS = ["bas", "bas karo", "ho gaya", "hogaya", "band karo", "band kar do", "band", "stop", "khatam",
  "done", "finish", "finished", "enough", "that's all", "that is all", "no more",
  "बस", "बस करो", "हो गया", "बंद करो", "बंद", "स्टॉप", "खत्म", "खतम",
  "ఆపు", "ఆపండి", "చాలు", "అయిపోయింది"];

/** Short "bas" / "stop" style sentence that ends hands-free mode. */
function isStopWord(text) {
  const t = String(text || "").toLowerCase().replace(/[.,!?।]/g, " ").replace(/\s+/g, " ").trim();
  if (!t || t.split(" ").length > 4) return false;
  return STOP_WORDS.some((w) => t === w || t.startsWith(w + " ") || t.endsWith(" " + w) || t.includes(" " + w + " "));
}

// Who came, and daily rates
const T_WORKER = {
  status: {
    full: { hi: "{name} poora din aaya", en: "{name} came for the full day", te: "{name} పూర్తి రోజు వచ్చారు" },
    half: { hi: "{name} aadha din aaya", en: "{name} came for half a day", te: "{name} సగం రోజు వచ్చారు" },
    none: { hi: "{name} nahi aaya", en: "{name} did not come", te: "{name} రాలేదు" },
  },
  markQ: { hi: "Hazri likh doon?", en: "Save the attendance?", te: "హాజరు నమోదు చేయనా?" },
  markDone: { hi: "Hazri likh di.", en: "Attendance saved.", te: "హాజరు నమోదు అయింది." },
  yesMark: { hi: "Haan, likho", en: "Yes, save", te: "అవును, సేవ్ చేయి" },
  rateQ: { hi: "{name} ki dihadi {n} rupaye rakhoon?", en: "Set {name}'s daily rate to {n} rupees?",
    te: "{name} రోజు కూలి {n} రూపాయలుగా పెట్టనా?" },
  rateDone: { hi: "Dihadi set ho gayi.", en: "Daily rate set.", te: "రోజు కూలి సెట్ అయింది." },
  yesRate: { hi: "Haan, rakho", en: "Yes, set it", te: "అవును, పెట్టు" },
};

// A short tip on the home screen until the first entry is saved (or the munshi taps OK)
const T_HINT = {
  hi: "Mic dabaiye aur boliye: Ramesh ko 500 advance diya",
  en: "Tap the mic and say: Ramesh ko 500 advance diya",
  te: "మైక్ నొక్కి చెప్పండి: రమేష్ కు 500 అడ్వాన్స్ ఇచ్చాను",
};
function showFirstHint() {
  const seen = localStorage.getItem("hintSeen") === "yes";
  $("first-hint").hidden = seen;
  if (!seen) $("first-hint-text").textContent = T_HINT[uiLang() !== "en" ? uiLang() : langCode(speechLang())];
}
function hideFirstHint() {
  try { localStorage.setItem("hintSeen", "yes"); } catch { /* ignore */ }
  $("first-hint").hidden = true;
}
/** A short buzz on save, where the phone supports it. */
function buzz() {
  try { if (navigator.vibrate) navigator.vibrate(60); } catch { /* not supported */ }
}

const YES_WORDS = ["haan", "han", "haa", "ha", "haanji", "hanji", "haanje",
  "yes", "yeah", "yea", "yep", "yup", "yas", "yess", "sure", "right", "correct", "done", "save", "theek", "thik",
  "ok", "okay", "okey", "sahi", "karo", "kar", "accha", "acha", "achha", "chalega", "bilkul", "pakka",
  "हाँ", "हां", "हा", "हाँजी", "हांजी", "हान", "हन", "ठीक", "सेव", "ओके", "सही",
  "करो", "कर", "अच्छा", "चलेगा", "बिल्कुल", "बिलकुल", "पक्का", "यस", "डन",
  "సరే", "అవును", "ఔను", "హా", "హాఁ", "ఓకే", "సేవ్", "చేయి", "చెయ్యి", "చెయ్", "కరెక్ట్", "యస్"];
// Telugu adds respect endings ("అవునండి", "సరేనండి"): match the start of these words.
const YES_STEMS = ["అవున", "సరే", "ఔన", "చేయ", "చెయ్య", "సేవ్"];
// Only a yes when said on their own: "ji", "hmm". ("Ramesh ji ko 600" is not a yes.)
const SHORT_YES = ["ji", "jee", "जी", "hmm", "hm", "hmmm", "हम्म", "हम", "हूं", "हूँ", "हं", "ఆ", "ఆఁ"];
const NO_WORDS = ["nahi", "nahin", "nai", "na", "no", "nope", "galat", "wrong", "mat",
  "नहीं", "नही", "नहि", "ना", "गलत", "मत", "కాదు", "వద్దు", "లేదు", "తప్పు", "చేయకు", "చెయ్యకు"];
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
const rupees = (n) => {
  const v = Number(n || 0);
  return (v < 0 ? "−₹" : "₹") + Math.abs(v).toLocaleString("en-IN");
};
const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");

function speechLang() {
  const saved = localStorage.getItem("speechLang");
  return LANGS[saved] ? saved : "hi-IN";
}
function readBackOn() {
  return localStorage.getItem("readBack") !== "off";
}
function handsFreeOn() {
  return localStorage.getItem("handsFree") === "on";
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

// ---------------------------------------------------------------- site PIN
// With APP_PIN set on the server, each browser types the PIN once; the server then keeps a
// signed pass in a cookie for a year. Any "PIN needed" answer brings this screen back.
function showPinScreen() {
  const screen = $("pin-screen");
  if (!screen.hidden) return;
  screen.hidden = false;
  document.body.classList.add("sheet-open");
  $("pin-error").hidden = true;
  $("pin-input").value = "";
  setTimeout(() => $("pin-input").focus(), 50);
}

async function onPinSubmit(ev) {
  ev.preventDefault();
  const pin = $("pin-input").value.trim();
  if (!pin) return;
  $("pin-go").disabled = true;
  try {
    const res = await fetch("/api/pin", {
      method: "POST", cache: "no-store", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin }),
    });
    let data = null;
    try { data = await res.json(); } catch { /* empty */ }
    if (!res.ok) {
      $("pin-error").textContent = tr((data && data.detail) || "Could not check the PIN. Try again.");
      $("pin-error").hidden = false;
      $("pin-input").value = "";
      $("pin-input").focus();
      return;
    }
    location.reload();                 // open the app fresh, with this phone's pass
  } catch {
    $("pin-error").textContent = tr("Could not reach the server. Check the connection and try again.");
    $("pin-error").hidden = false;
  } finally {
    $("pin-go").disabled = false;
  }
}

async function lockThisPhone() {
  try { await fetch("/api/pin/lock", { method: "POST", cache: "no-store" }); } catch { /* offline */ }
  location.reload();                   // start clean: nothing of the last user's screen stays
}

// ---------------------------------------------------------------- who is signed in
// The server decides what each role may do; this only hides buttons a munshi cannot use.
const me = { name: "Owner", role: "owner", logins: false };

function initials(name) {
  return (name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
}

function applyRole() {
  document.body.dataset.role = me.role;
  const owner = me.role === "owner";
  $("user-chip").hidden = !me.logins;
  $("user-name").textContent = me.name;
  // "Owner / Owner" says nothing twice: the second line says what the person can do.
  $("user-role").textContent = owner ? tr("Full access") : tr("Munshi");
  $("user-avatar").textContent = initials(me.name);
  $("account-block").hidden = !me.logins;
  $("acct-avatar").textContent = initials(me.name);
  $("acct-name").textContent = me.name;
  $("acct-role").textContent = owner ? tr("Owner · full access") : tr("Munshi · site entries");
  $("acct-can").textContent = owner
    ? tr("You can change any day, download the ledger, add munshi logins and read the activity log.")
    : tr("You can add entries and fix today's. Ask the owner to change earlier days.");
  $("team-block").hidden = !(owner && me.logins);
  $("security-block").hidden = !(owner && me.logins);
  const who = owner && me.name === "Owner" ? "Maalik" : me.name;
  $("hello").textContent = me.logins ? `Namaste, ${who} 🙏` : "Namaste 🙏";
}

async function loadSession() {
  try {
    const res = await fetch("/api/session", { cache: "no-store" });
    const s = await res.json();
    me.logins = Boolean(s.pin_required);
    if (s.user) { me.name = s.user.name; me.role = s.user.role; }
  } catch { /* offline: keep the defaults; the server still checks every request */ }
  applyRole();
}

// ---------------------------------------------------------------- team logins (owner)
function confirmTwice(btn, label, action) {
  // First tap arms the button, second tap within 4 s does it. No browser confirm() pop-ups.
  if (btn.dataset.armed) { delete btn.dataset.armed; btn.textContent = label; return action(); }
  btn.dataset.armed = "1";
  btn.textContent = tr("Tap again to confirm");
  setTimeout(() => { if (btn.dataset.armed) { delete btn.dataset.armed; btn.textContent = label; } }, 4000);
  return null;
}

function whenText(iso) {
  if (!iso) return tr("never");
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" });
}

async function loadTeam() {
  if (!(me.logins && me.role === "owner")) return;
  try {
    const data = await api("GET", "/api/users");
    $("team-list").replaceChildren(...data.users.map((u) => {
      const li = el("li", "team-row");
      li.append(el("span", "user-avatar", initials(u.name)));
      const text = el("span", "team-text");
      text.append(el("b", null, u.name),
        el("small", null, u.role === "owner" ? tr("Owner · site PIN") : `${tr("Munshi")} · ${tr("last sign-in")} ${whenText(u.last_login)}`));
      li.append(text);
      if (u.role !== "owner") {
        const label = tr("Remove");
        const rm = el("button", "btn btn-danger-light btn-sm", label);
        rm.type = "button";
        rm.setAttribute("aria-label", `${tr("Remove")} ${u.name}`);
        rm.addEventListener("click", () => confirmTwice(rm, label, async () => {
          try { await api("DELETE", `/api/users/${u.id}`); toast(`${u.name}: ${tr("login removed, phone signed out")} ✓`); loadTeam(); }
          catch (err) { toast(err.message, 4000); }
        }));
        li.append(rm);
      }
      return li;
    }));
  } catch (err) {
    if (!err.pin) toast(err.message, 4000);
  }
}

async function addTeamMember(ev) {
  ev.preventDefault();
  const name = $("team-name").value.trim(), pin = $("team-pin").value.trim();
  $("team-error").hidden = true;
  try {
    await api("POST", "/api/users", { name, pin });
    $("team-name").value = ""; $("team-pin").value = "";
    toast(`${name}: ${tr("can now sign in with their PIN")} ✓`, 3500);
    loadTeam();
  } catch (err) {
    $("team-error").textContent = err.message;
    $("team-error").hidden = false;
  }
}

async function revokeAll() {
  try {
    await api("POST", "/api/sessions/revoke");
    toast(tr("Every other phone is signed out ✓"), 3500);
  } catch (err) { toast(err.message, 4000); }
}

// ---------------------------------------------------------------- activity log (owner)
const ACTIVITY_ICONS = { login: "🔓", login_failed: "⛔", logout: "🔒", entry_added: "➕", entry_edited: "✏️",
  entry_deleted: "🗑", attendance_edited: "✏️", attendance_deleted: "🗑", attendance_reduced: "➖",
  user_added: "👤", user_removed: "🚫", signed_out_all: "📵", settings_changed: "⚙️", rate_set: "💵",
  export: "⬇", demo_reset: "♻️" };

async function loadActivity() {
  $("activity-error").hidden = true;
  try {
    const data = await api("GET", "/api/activity?limit=200");
    $("activity-alert").hidden = !data.failed_last_day;
    $("activity-alert").textContent = `⚠ ${data.failed_last_day} ${tr("wrong PIN tries in the last 24 hours.")}`;
    $("activity-empty").hidden = data.rows.length > 0;
    $("activity-list").replaceChildren(...data.rows.map((r) => {
      const li = el("li", "act" + (r.action === "login_failed" ? " act-bad" : r.action.endsWith("deleted") ? " act-warn" : ""));
      li.append(el("span", "act-icon", ACTIVITY_ICONS[r.action] || "•"));
      const main = el("span", "act-main");
      main.append(el("b", null, `${tr(r.label)}${r.detail ? " · " + r.detail : ""}`),
        el("small", null, `${r.user_name || tr("Unknown phone")}${r.role ? " (" + tr(r.role === "owner" ? "Owner" : "Munshi") + ")" : ""} · ${whenText(r.at)}`));
      li.append(main);
      return li;
    }));
  } catch (err) {
    if (err.pin) return;
    $("activity-error").textContent = err.message;
    $("activity-error").hidden = false;
  }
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
    const down = new Error("Could not reach the server. Check the connection and try again.");
    down.network = true;               // the request never arrived: a save can wait on the phone
    throw down;
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (res.status === 401 && data && data.pin) {
    showPinScreen();
    const locked = new Error(tr("Enter the site PIN."));
    locked.pin = true;                 // not a real failure: the PIN screen is showing
    throw locked;
  }
  if (!res.ok) {
    const d = data && data.detail;
    const message = typeof d === "string" ? d
      : d && typeof d.message === "string" ? d.message
      : `Something went wrong (${res.status}). Please try again.`;
    const err = new Error(message);
    err.status = res.status;
    if (d && Array.isArray(d.warnings)) err.warnings = d.warnings;   // 409: check before saving
    throw err;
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
  const unknown = tr("Unknown");
  switch (e.type) {
    case "advance":
      return `${tr("Advance")} · ${e.person || unknown}`;
    case "wage":
      return `${tr("Wages")} · ${e.person || unknown}`;
    case "shop_payment":
      return `${tr("Paid to shop")} · ${e.vendor || unknown}`;
    case "material": {
      const qty = e.quantity != null ? `${Number(e.quantity)} ${e.unit || ""}`.trim() + " " : "";
      const what = `${qty}${e.item || tr("Material")}`;
      return e.vendor ? `${cap(what)} · ${e.vendor}` : cap(what);
    }
    case "expense":
      return cap(e.item) || tr(CATEGORY_LABELS[e.category]) || tr("Expense");
    case "cash_in":
      if (e.person) return `${tr("Advance returned")} · ${e.person}`;   // takes it off his advance
      return e.note ? `${tr("Cash received")} · ${e.note}` : tr("Cash received");
    default:
      return cap(e.type);
  }
}

/** One tappable row. Works for money entries and attendance rows. Tap opens the edit card. */
function entryRow(e) {
  const li = el("li");
  const btn = el("button", "entry entry-btn");
  btn.type = "button";
  btn.append(el("span", "entry-icon", ICONS[e.type] || "•"));

  const main = el("span", "entry-main");
  const meta = el("span", "entry-meta");
  let amount;
  if (e.type === "attendance") {
    main.append(el("span", "entry-title", `${tr("Attendance")} · ${cap(e.trade)}`));
    if (e.edits) meta.append(el("span", "badge badge-edited", "edited"));
    meta.append(document.createTextNode(tr("Workers present")));
    if (me.logins && e.created_by) meta.append(el("span", "by", ` · ${tr("by")} ${e.created_by}`));
    amount = el("span", "entry-amount count", `${e.count} ${e.count === 1 ? "person" : "people"}`);
    btn.setAttribute("aria-label", `Attendance, ${e.count} ${e.trade}. Tap to edit.`);
  } else {
    main.append(el("span", "entry-title", entryTitle(e)));
    if (e.edits) meta.append(el("span", "badge badge-edited", "edited"));
    if (e.payment === "upi") meta.append(el("span", "badge badge-upi", "UPI"));
    if (e.payment === "credit") meta.append(el("span", "badge badge-credit", "Udhaar"));
    if (e.type === "expense" && e.category && e.item) {
      meta.append(document.createTextNode(`${CATEGORY_LABELS[e.category] || cap(e.category)} · `));
    }
    meta.append(document.createTextNode(formatTime(e.created_at)));
    if (me.logins && e.created_by) meta.append(el("span", "by", ` · ${tr("by")} ${e.created_by}`));
    const isIn = e.type === "cash_in";
    amount = el("span", "entry-amount" + (isIn ? " in" : ""), (isIn ? "+" : "") + rupees(e.amount));
    btn.setAttribute("aria-label", `${entryTitle(e)}, ${rupees(e.amount)}. Tap to edit.`);
  }
  main.append(meta);
  btn.append(main, amount);
  btn.addEventListener("click", () => openEdit(e));
  li.append(btn);
  return li;
}

function renderEntries(entries) {
  const list = $("entry-list");
  list.replaceChildren(...entries.map(entryRow));
  $("entries-empty").hidden = entries.length > 0;
}

function renderToday(data) {
  $("site-name").textContent = data.site_name;
  $("today-date").textContent = formatDate(data.date);
  $("tile-spent").textContent = rupees(data.spent_today);
  $("tile-cash").textContent = rupees(data.cash_in_hand);
  $("tile-cash").classList.toggle("negative", data.cash_in_hand < 0);
  $("tile-workers").textContent = String(data.attendance.total);
  $("tile-workers-sub").textContent = data.attendance.by_trade
    .map((t) => `${t.count} ${t.trade}`)
    .concat(data.attendance.named ? [tr("{n} by name").replace("{n}", data.attendance.named)] : [])
    .join(" · ");
  renderSplit(data.by_category || {}, data.spent_today);
  renderEntries(data.entries);
}

// "Where today's money went": one bar split by type, with the amounts under it.
const SPLIT = [
  ["material", "🧱", "Material"], ["advance", "🤝", "Advance"], ["wage", "💵", "Wages"],
  ["expense", "🧾", "Expense"], ["shop_payment", "🏪", "Paid to shop"],
];

function renderSplit(byType, total) {
  const parts = SPLIT.filter(([key]) => (byType[key] || 0) > 0);
  $("split-card").hidden = !total || !parts.length;
  if ($("split-card").hidden) return;
  $("split-bar").replaceChildren(...parts.map(([key]) => {
    const seg = el("span", `seg seg-${key}`);
    seg.style.width = `${Math.max(2, (byType[key] / total) * 100)}%`;   // CSSOM: allowed by the CSP
    return seg;
  }));
  $("split-legend").replaceChildren(...parts.map(([key, icon, label]) => {
    const li = el("li");
    li.append(el("span", `dot seg-${key}`), el("span", "split-name", `${icon} ${tr(label)}`),
      el("b", null, rupees(byType[key])));
    return li;
  }));
}

function renderStatus(status) {
  speechMode = status.modes.speech;
  $("no-voice").hidden = voiceAvailable();
  let speech;
  if (useSarvam()) speech = "Sarvam (auto language)";
  else if (speechMode === "sarvam" && sarvamSpeechFailed) speech = `browser (${LANGS[speechLang()]}), Sarvam speech failed`;
  else if (speechMode === "sarvam") speech = "browser (this browser cannot record for Sarvam)";
  else speech = `browser (${LANGS[speechLang()]})`;
  const u = status.modes.understanding;
  const understanding = u === "rules"
    ? "basic rules (AI key not set)"
    : u === "sarvam+gemini" ? "Sarvam AI, Gemini backup"
    : u === "sarvam" ? "Sarvam AI"
    : "Gemini";
  $("status-line").textContent = `Speech: ${speech} · Understanding: ${understanding}`;
}

let serverToday = null;   // YYYY-MM-DD in IST, from the server
let lastStatus = null;
function refreshStatusLine() { if (lastStatus) renderStatus(lastStatus); }

async function loadHome() {
  try {
    const [status, today] = await Promise.all([api("GET", "/api/status"), api("GET", "/api/today")]);
    serverToday = status.today;
    lastStatus = status;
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
    const u = new SpeechSynthesisUtterance(text);
    const bcp = LANG_BCP[langCode(lang)];
    // Roman Hindi sounds fine in an Indian English voice if no Hindi voice is installed.
    const voice = pickVoice(bcp) || (bcp === "hi-IN" ? pickVoice("en-IN") : null);
    if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = bcp; }
    u.rate = 0.95;
    let done = false, timer = null;
    const finish = () => { if (!done) { done = true; clearTimeout(timer); resolve(); } };
    u.onend = finish;
    u.onerror = finish;
    const start = () => {
      // Chrome sometimes never fires "end", so never wait forever.
      timer = setTimeout(finish, 2500 + text.length * 110);
      synth.resume();               // Chrome can be left "paused", and then says nothing
      synth.speak(u);
    };
    // Chrome on Android drops a sentence spoken straight after cancel(): stop, wait a moment, then speak.
    stopSpeaking();
    const wait = lastCancelAt + 150 - Date.now();
    if (wait > 0) setTimeout(start, wait); else start();
  });
}

let lastCancelAt = 0;
function stopSpeaking() {
  if (synth && (synth.speaking || synth.pending)) {
    synth.cancel();
    lastCancelAt = Date.now();
  }
}

/* Phones only let a page talk after a tap. Say nothing, quietly, on the first tap, so the
   read-back that comes seconds later (after recording and the server) is allowed. */
let speechUnlocked = false;
function unlockSpeech() {
  if (speechUnlocked || !synth || !readBackOn()) return;
  speechUnlocked = true;
  try {
    const u = new SpeechSynthesisUtterance(" ");
    u.volume = 0;
    synth.speak(u);
  } catch { /* not supported: nothing to unlock */ }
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
/* Which speech engine to use. Sarvam (key set) records audio and sends it to the
   server; otherwise Chrome's own speech recognition. If Sarvam fails once, we
   switch to the browser for the rest of the visit so the supervisor is not stuck. */
let speechMode = "browser";          // from /api/status
let sarvamSpeechFailed = false;
let lastSpeechLang = null;           // language Sarvam detected for the last recording

const canRecord = () => Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
const useSarvam = () => speechMode === "sarvam" && !sarvamSpeechFailed && canRecord();
const voiceAvailable = () => useSarvam() || Boolean(SR);

/** Listen for one answer. Resolves the text ("" if nothing was said, null if cancelled). */
function listen(onInterim, pauseMs = PAUSE.entry) {
  lastSpeechLang = null;
  return useSarvam() ? listenSarvam(onInterim, pauseMs) : listenBrowser(onInterim, pauseMs);
}

const MAX_RECORD_MS = 25000;         // Sarvam takes up to 30 s per request

function micError(err) {
  const name = err && err.name;
  if (name === "NotAllowedError" || name === "SecurityError") return MIC_ERRORS["not-allowed"];
  if (name === "NotFoundError" || name === "OverconstrainedError") return MIC_ERRORS["audio-capture"];
  return "Could not start the microphone. You can type instead.";
}

/** Record with MediaRecorder, stop after a pause in speech, then transcribe with Sarvam. */
async function listenSarvam(onInterim, pauseMs) {
  const startFlow = flow;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
  } catch (err) {
    throw new Error(micError(err));
  }
  if (startFlow !== flow) {          // cancelled while the mic was opening
    stream.getTracks().forEach((t) => t.stop());
    return null;
  }

  const text = await new Promise((resolve, reject) => {
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"]
      .find((t) => MediaRecorder.isTypeSupported(t)) || "";
    const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks = [];
    recorder.ondataavailable = (ev) => { if (ev.data && ev.data.size) chunks.push(ev.data); };

    // Simple voice detector: loudness above the room's noise level counts as speech.
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = Ctx ? new Ctx() : null;
    const analyser = ctx ? ctx.createAnalyser() : null;
    if (ctx) { analyser.fftSize = 1024; ctx.createMediaStreamSource(stream).connect(analyser); }
    const buf = new Float32Array(1024);
    const started = performance.now();
    let noise = 0.01, samples = 0, heardVoice = !ctx, lastVoice = started;
    let stopped = false, aborted = false;

    const tick = setInterval(() => {
      const now = performance.now();
      if (analyser) {
        analyser.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        // First 0.4 s: learn the room noise from the quietest moment, so a quick
        // "haan" said straight away is heard as speech, not taken as the noise level.
        const learning = samples < 4;
        if (learning) { noise = samples === 0 ? rms : Math.min(noise, rms); noise = Math.min(Math.max(noise, 0.008), 0.04); samples++; }
        if (rms > (learning ? 0.03 : Math.max(0.02, noise * 2.5))) {
          if (!heardVoice && onInterim) onInterim("Listening… (hearing you)");
          heardVoice = true;
          lastVoice = now;
        }
      }
      if (!heardVoice && now - started > WAIT_FOR_FIRST_WORD_MS) finish();
      else if (heardVoice && analyser && now - lastVoice > pauseMs) finish();
      else if (now - started > MAX_RECORD_MS) finish();
    }, 100);

    function cleanup() {
      clearInterval(tick);
      stream.getTracks().forEach((t) => t.stop());
      if (ctx) ctx.close().catch(() => {});
      if (activeRec === handle) activeRec = null;
    }
    function finish() {
      if (stopped) return;
      stopped = true;
      clearInterval(tick);
      if (recorder.state !== "inactive") recorder.stop(); else recorder.onstop();
    }
    recorder.onstop = async () => {
      cleanup();
      if (aborted) return resolve(null);
      if (!heardVoice || !chunks.length) return resolve("");
      if (onInterim) onInterim("Understanding your voice…");
      const blob = new Blob(chunks, { type: recorder.mimeType || mime || "audio/webm" });
      const ext = /ogg/.test(blob.type) ? "ogg" : /mp4/.test(blob.type) ? "m4a" : "webm";
      const form = new FormData();
      form.append("audio", blob, `speech.${ext}`);
      try {
        const res = await fetch("/api/transcribe", { method: "POST", body: form, cache: "no-store" });
        let data = null;
        try { data = await res.json(); } catch { /* empty */ }
        if (aborted) return resolve(null);
        if (res.status === 401 && data && data.pin) { showPinScreen(); return resolve(null); }
        if (!res.ok) throw new Error((data && data.detail) || `Sarvam speech failed (${res.status})`);
        lastSpeechLang = data.language || null;
        resolve((data.text || "").trim());
      } catch (err) {
        if (aborted) return resolve(null);
        let message = err.message || "Sarvam speech failed";
        if (err instanceof TypeError) message = "Could not reach the server";
        if (SR) {
          sarvamSpeechFailed = true;          // use Chrome's speech from now on
          refreshStatusLine();
          message += ". Switched to browser voice: please say it again.";
        } else {
          message += ". Please type it instead.";
        }
        reject(new Error(message));
      }
    };

    // Same interface as browser recognition: stop() = finish now, abort() = throw away.
    const handle = {
      stop: finish,
      abort: () => { aborted = true; finish(); },
    };
    activeRec = handle;
    try {
      recorder.start(250);
    } catch {
      cleanup();
      reject(new Error("Could not start recording. You can type instead."));
    }
    if (onInterim) onInterim("Listening… speak now");
  });
  return text;
}

/** Chrome's built-in speech recognition (no key needed). */
function listenBrowser(onInterim, pauseMs) {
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
  stopSpeaking();
  return flow;
}
const alive = (id) => id === flow;

/** "yes", "no", "cancel", or null. A yes that also has a number ("haan, 600") is not a plain
    yes: it returns null so the caller can treat it as a correction. */
function yesNo(text) {
  const t = String(text || "").normalize("NFC").toLowerCase().replace(/[.,!?।॥"'“”‘’\-:;()]/g, " ");
  const words = t.split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const has = (list) => words.some((w) => list.includes(w));
  if (has(CANCEL_WORDS)) return "cancel";
  const yes = words.some((w) => YES_WORDS.includes(w) || YES_STEMS.some((s) => w.startsWith(s)))
    || (words.length <= 2 && words.every((w) => SHORT_YES.includes(w) || YES_WORDS.includes(w)));
  // "haan na", "theek hai na": a "na" at the end is a tag, not a no.
  const no = words.filter((w) => NO_WORDS.includes(w) && !(yes && (w === "na" || w === "ना")));
  if (no.length) return "no";
  if (yes && /\d/.test(t)) return null;
  return yes ? "yes" : null;
}

/* ================================================================ answers to questions */

const lastAnswer = { text: "", lang: "hi" };

async function answerQuestion(result, heard, { voice, id }) {
  setMicState("busy");
  let a;
  try {
    a = await api("POST", "/api/ask", { text: heard, language: result.language, question: result.question });
  } catch (err) {
    setMicState("idle");
    toast(err.message, 4000);
    return;
  }
  setMicState("idle");
  if (!alive(id)) return;
  showLive("");
  $("type-input").value = "";
  lastAnswer.text = a.answer_text;
  lastAnswer.lang = a.language;
  $("answer-examples").hidden = true;
  $("answer-label").textContent = ASKED_LABEL;
  $("answer-q").textContent = heard;
  $("answer-text").textContent = a.answer_text;
  $("answer").hidden = false;
  $("answer").scrollIntoView({ block: "nearest", behavior: "smooth" });
  if (voice) speak(a.answer_text, a.language);   // typed questions: tap "Say again" to hear it
}

/* ================================================================ change the last entry by voice */

// The newest entry saved in this browser tab. Kept in sessionStorage so a page reload does not lose it.
function rememberSaved(saved) {
  if (!saved) return;
  const isAtt = saved.type === "attendance";
  const ids = isAtt ? (saved.attendance || []).map((r) => r.id) : [saved.id];
  if (!ids.length || ids.some((x) => x == null)) return;
  try { sessionStorage.setItem("lastSaved", JSON.stringify({ kind: isAtt ? "attendance" : "entry", ids, date: saved.date })); }
  catch { /* storage blocked: the command just says nothing was saved */ }
}
function readLastSaved() {
  try { return JSON.parse(sessionStorage.getItem("lastSaved") || "null"); } catch { return null; }
}
function forgetLastSaved() {
  try { sessionStorage.removeItem("lastSaved"); } catch { /* ignore */ }
}

/** Say a short message in the answer box (no question, no examples). */
function showMessage(heard, text, lang, voice) {
  showLive("");
  hideAnswer();
  lastAnswer.text = text;
  lastAnswer.lang = lang;
  $("answer-label").textContent = SAID_LABEL[lang] || SAID_LABEL.hi;
  $("answer-q").textContent = heard;
  $("answer-text").textContent = text;
  $("answer-examples").hidden = true;
  $("answer").hidden = false;
  $("answer").scrollIntoView({ block: "nearest", behavior: "smooth" });
  if (voice) speak(text, lang);
}

/** "Yeh entry delete karoon?" Listen for haan / nahi. Returns "yes", "no", or null (no clear answer). */
async function askYesNoHome(prompt, lang, id) {
  for (let attempt = 0; attempt < 2; attempt++) {
    await speak(attempt === 0 ? prompt : T_CMD.again[lang], lang);
    if (!alive(id)) return null;
    showLive("Listening… say haan (yes) or nahi (no)");
    let answer;
    try {
      answer = await listen((t) => { if (alive(id)) showLive(t || "Listening…"); }, PAUSE.yesno);
    } catch { return null; }
    if (!alive(id) || answer === null) return null;
    const said = yesNo(answer);
    if (said === "yes") return "yes";
    if (said === "no" || said === "cancel") return "no";
  }
  return null;
}

function newestRow(rows, last) {
  const found = rows.filter((r) => r.kind === last.kind && last.ids.includes(r.id));
  return found.length ? found : null;
}

/** "ledger kholo", "summary bhejo": go to the screen. Sharing opens the summary; WhatsApp needs a tap. */
function runNavigation(cmd, say, lang) {
  const screen = cmd.action === "share_summary" ? "summary" : cmd.screen;
  if (screen === "home") return say(T_NAV.atHome[lang]);
  const name = (T_NAV.screens[screen] || {})[lang] || screen;
  if (cmd.action === "share_summary") {
    location.hash = "#summary";
    toast(T_NAV.sharing.en, 5000);
    setTimeout(() => speak(T_NAV.sharing[lang], lang), 250);   // after the screen change, which stops speech
    return;
  }
  toast(T_NAV.opening.en.replace("{screen}", name), 2000);
  location.hash = "#" + screen;
  setTimeout(() => speak(T_NAV.opening[lang].replace("{screen}", name), lang), 250);
}

/** "last entry delete karo", "nahi 600 tha": read the entry out and change it only after a yes. */
async function runCommand(result, heard, { voice, id }) {
  const lang = langCode(result.language);
  const cmd = result.command || {};
  const say = (text) => showMessage(heard, text, lang, voice);
  if (cmd.action === "open" || cmd.action === "share_summary") return runNavigation(cmd, say, lang);
  if (cmd.action === "mark_present" || cmd.action === "set_rate") {
    return runWorkerCommand(cmd, heard, { voice, id }, lang, say);
  }
  const last = readLastSaved();
  if (!last) return say(T_CMD.none[lang]);

  setMicState("busy");
  let rows;
  try {
    rows = newestRow(await api("GET", `/api/entries?date=${encodeURIComponent(last.date)}`), last);
  } catch (err) {
    setMicState("idle");
    toast(err.message, 4000);
    return;
  }
  setMicState("idle");
  if (!alive(id)) return;
  if (!rows) { forgetLastSaved(); return say(T_CMD.gone[lang]); }

  const isAtt = last.kind === "attendance";
  const row = isAtt ? { type: "attendance", attendance: rows.map((r) => ({ trade: r.trade, count: r.count })) } : rows[0];
  const editing = cmd.action === "edit_last_amount";
  if (editing && isAtt) return say(T_CMD.noAmount[lang]);
  if (editing && Number(row.amount) === Number(cmd.amount)) {
    return say(T_CMD.same[lang].replace("{new}", cmd.amount));
  }

  const question = editing
    ? T_CMD.editQ[lang].replace("{old}", row.amount).replace("{new}", cmd.amount)
    : T_CMD.deleteQ[lang];
  const prompt = `${readbackText(row, lang)} ${question}`;

  const run = async () => {
    if (editing) {
      const { id: rowId, kind, site, created_at, spoken_text, language, person_id, vendor_id, ...fields } = row;
      await api("PUT", `/api/entries/${rowId}`, { ...fields, amount: cmd.amount });
    } else {
      for (const rowId of last.ids) {
        await api("DELETE", isAtt ? `/api/attendance/${rowId}` : `/api/entries/${rowId}`);
      }
      forgetLastSaved();
    }
  };
  return confirmCommand({
    heard, prompt, lang, voice, id, say, run,
    yesLabel: editing ? T_CMD.yesEdit[lang] : T_CMD.yesDelete[lang],
    yesClass: editing ? "btn-save" : "btn-danger",
    doneText: editing ? T_CMD.changed[lang] : T_CMD.deleted[lang],
  });
}

/** Show a yes/no panel for a command, ask it aloud when the munshi spoke, and do `run` only after a yes. */
async function confirmCommand({ heard, prompt, lang, voice, id, say, run, yesLabel, yesClass, doneText }) {
  hideAnswer();
  showLive("");
  $("last-cmd-heard").textContent = heard;
  $("last-cmd-text").textContent = prompt;
  $("last-cmd-yes").textContent = yesLabel;
  $("last-cmd-yes").className = "btn " + yesClass;
  $("last-cmd-no").textContent = T_CMD.no[lang];
  const finish = async (yes) => {
    newFlow();
    $("last-cmd").hidden = true;
    if (!yes) return say(T_CMD.nothing[lang]);
    try {
      await run();
    } catch (err) {
      toast(err.message, 4000);
      return;
    }
    refreshAfterChange();
    say(doneText);
  };
  $("last-cmd-yes").onclick = () => finish(true);
  $("last-cmd-no").onclick = () => finish(false);
  $("last-cmd").hidden = false;
  $("last-cmd").scrollIntoView({ block: "nearest", behavior: "smooth" });

  if (voice && voiceFlowOn()) {
    const reply = await askYesNoHome(prompt, lang, id);
    if (!alive(id)) return;
    showLive("");
    if (reply === "yes") return finish(true);
    if (reply === "no") return finish(false);
    toast("Tap Yes or No.", 3000);
  } else {
    showLive("");
  }
}

/** "Ramesh aaj aaya", "Ramesh ki dihadi 800 hai": mark attendance or set a rate, after a yes. */
function runWorkerCommand(cmd, heard, { voice, id }, lang, say) {
  const base = { heard, lang, voice, id, say };
  if (cmd.action === "set_rate") {
    return confirmCommand({
      ...base,
      prompt: T_WORKER.rateQ[lang].replace("{name}", cmd.name).replace("{n}", cmd.amount),
      yesLabel: T_WORKER.yesRate[lang], yesClass: "btn-save", doneText: T_WORKER.rateDone[lang],
      run: () => api("POST", "/api/workers/rate", { name: cmd.name, rate: cmd.amount }),
    });
  }
  const phrase = (p) => T_WORKER.status[p.present === 1 ? "full" : p.present === 0.5 ? "half" : "none"][lang]
    .replace("{name}", p.name);
  const prompt = `${cmd.people.map(phrase).join(", ")}. ${T_WORKER.markQ[lang]}`;
  return confirmCommand({
    ...base, prompt,
    yesLabel: T_WORKER.yesMark[lang], yesClass: "btn-save", doneText: T_WORKER.markDone[lang],
    run: () => api("POST", "/api/worker-attendance", { people: cmd.people, spoken_text: heard }),
  });
}

/** The sentence was not something we can record: say so, and show what to say instead. */
function showUnclear(result, heard, { voice }) {
  const lang = langCode(result.language);
  const table = { not_done: NOT_DONE, left: LEFT, short: SHORT }[result.reason] || UNCLEAR;
  const msg = table[lang] || table.hi;
  showLive("");
  lastAnswer.text = msg.text;
  lastAnswer.lang = lang;
  $("answer-label").textContent = SAID_LABEL[lang] || SAID_LABEL.hi;
  $("answer-q").textContent = heard;
  $("answer-text").textContent = msg.text;
  const list = $("answer-examples");
  list.replaceChildren();
  for (const example of msg.examples) {
    const li = el("li");
    const btn = el("button", null, example);
    btn.type = "button";
    btn.addEventListener("click", () => { $("type-input").value = example; $("type-input").focus(); });
    li.appendChild(btn);
    list.appendChild(li);
  }
  list.hidden = false;
  $("answer").hidden = false;
  $("answer").scrollIntoView({ block: "nearest", behavior: "smooth" });
  if (voice) speak(msg.text, lang);
}

function hideAnswer() {
  $("last-cmd").hidden = true;
  $("answer").hidden = true;
  $("answer-examples").hidden = true;
  $("answer-label").textContent = ASKED_LABEL;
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
  if (!voiceAvailable()) {
    $("no-voice").hidden = false;
    $("type-input").focus();
    return;
  }
  if (homeListening && activeRec) {
    activeRec.stop();          // finish now and use what was heard
    return;
  }
  const id = newFlow();
  hideAnswer();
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
  await understand(heard, { voice: true, id, language: lastSpeechLang });
}

/** Hands-free: say "Agla?" and listen once more. A stop word or one silent wait ends it. */
async function handsFreeNext(lang) {
  const id = newFlow();
  hideAnswer();
  await speak(T_NEXT.next[lang], lang);
  if (!alive(id)) return;
  homeListening = true;
  setMicState("listening");
  showLive("Listening… say bas to stop");
  let heard;
  try {
    heard = await listen((t) => { if (alive(id)) showLive(t || "Listening… say bas to stop"); });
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
  if (!heard) {
    showLive("");
    toast(T_NEXT.silent.en, 3500);
    speak(T_NEXT.silent[lang], lang);
    return;
  }
  if (isStopWord(heard)) {
    showLive("");
    speak(T_NEXT.bye[lang], lang);
    return;
  }
  showLive(heard);
  await understand(heard, { voice: true, id, language: lastSpeechLang });
}

async function onTypeSubmit(ev) {
  ev.preventDefault();
  const text = $("type-input").value.trim();
  if (!text) { $("type-input").focus(); return; }
  const id = newFlow();
  hideAnswer();
  lastSpeechLang = null;
  await understand(text, { voice: false, id });
}

async function parseText(text, language) {
  return api("POST", "/api/parse", { text, language: language || lastSpeechLang || speechLang() });
}

async function understand(text, { voice, id, language }) {
  setMicState("busy");
  let result;
  try {
    result = await parseText(text, language);
  } catch (err) {
    setMicState("idle");
    toast(err.message, 4000);
    return;
  }
  setMicState("idle");
  if (!alive(id)) return;

  const lang = langCode(result.language);
  const noTopic = result.kind === "question" && result.question && result.question.topic === "help";
  if (result.kind === "unclear" || noTopic) {
    return showUnclear(result, text, { voice });
  }
  if (result.kind === "command") {
    return runCommand(result, text, { voice, id });
  }
  if (result.kind === "question") {
    if (result.ai_note) toast(result.ai_note, 5000);
    return answerQuestion(result, text, { voice, id });
  }
  if (!result.entries || !result.entries.length) {
    toast("Sorry, I did not understand. Try again or type it.", 4000);
    return;
  }
  showLive("");
  if (result.ai_note) toast(result.ai_note, 5000);
  openCard(result.entries[0], text, lang);
  card.voice = voice;
  card.queue = result.entries.slice(1);   // "Ramesh ko 500 aur Suresh ko 300": one card each
  if (card.queue.length && !result.ai_note) toast(`Heard ${result.entries.length} entries. Check them one by one.`, 3500);
  if (voice && voiceFlowOn()) {
    runVoiceConfirm(id);
  } else {
    focusFirstMissing();
  }
}

const voiceFlowOn = () => Boolean(voiceAvailable() && synth && readBackOn());

/* ================================================================ confirm card */

// mode "new": a fresh entry from voice or typing. mode "edit": an existing row from Home or Ledger.
// askType: the sentence gave money to a worker without saying advance or wages, so the card asks.
const card = { heard: "", lang: "hi", note: null, saving: false, mode: "new", target: null, voice: false,
  queue: [], confirmed: false, askType: false };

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
  $("f-vendor-label").textContent = type === "shop_payment" ? "Paid to shop" : "From shop";
  $("f-person-label").textContent = type === "wage" ? "Wages paid to"
    : type === "cash_in" ? "Advance returned by (worker)" : "Given to";
  $("f-person").placeholder = type === "cash_in" ? tr("Leave empty if not a worker") : tr("Worker name");
  // "2 mason kam karo": only an attendance card can take people off.
  $("card-reduce").hidden = !(card.reduce && type === "attendance");
  // Wages and shop payments are never udhaar: paying a shop clears udhaar.
  const noCredit = type === "wage" || type === "shop_payment";
  const credit = form().querySelector('input[name="payment"][value="credit"]');
  credit.closest("label").hidden = noCredit;
  credit.closest(".segmented").classList.toggle("segmented-two", noCredit);
  if (noCredit && credit.checked) setPayment("cash");
}

/** Answer to "Advance ya mazdoori?", by tap or voice. */
function chooseType(type) {
  card.askType = false;
  $("f-type").value = type;
  applyTypeVisibility();
  refreshMissing();
}

/** A new id for each card. Sending the same save twice then makes one entry, not two. */
function newSaveId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function fillForm(entry) {
  card.when = entry.when === "yesterday" ? "yesterday" : null;   // "kal ..." is saved on yesterday's date
  $("card-when").hidden = !card.when;
  // What the app understood, before the munshi changes anything: a corrected spelling is learned from it.
  card.parsed = { person: entry.person || null, vendor: entry.vendor || null, item: entry.item || null };
  card.askType = (entry.missing || []).includes("type");
  card.reduce = Boolean(entry.reduce);                    // "2 mason kam karo"
  card.saveId = newSaveId();
  $("amount-calc").textContent = entry.calc || "";      // "10 bag × ₹350 = ₹3,500"
  $("amount-calc").hidden = !entry.calc;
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
    reduce: type === "attendance" && Boolean(card.reduce),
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
  if ((e.type === "advance" || e.type === "wage") && !e.person) missing.push("person");
  if ((e.type === "material" || e.type === "shop_payment") && !e.vendor) missing.push("vendor");
  if (card.askType && e.type === "advance") missing.push("type");
  return missing;
}

function refreshMissing() {
  const missing = computeMissing(readForm());
  for (const node of form().querySelectorAll("[data-field]")) {
    node.classList.toggle("missing", missing.includes(node.dataset.field));
  }
  $("type-ask").hidden = !missing.includes("type");
  return missing;
}

function focusFirstMissing() {
  const missing = refreshMissing();
  const ids = { amount: "f-amount", person: "f-person", vendor: "f-vendor", type: "type-ask-advance" };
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

const saveLabel = () => (card.confirmed ? "Save anyway" : card.mode === "edit" ? "Save changes" : "Save");

function setCardMode(mode, target = null) {
  card.mode = mode;
  card.target = target;
  clearWarnings();
  const edit = mode === "edit";
  const editingAttendance = edit && target.kind === "attendance";
  $("card-title").textContent = edit ? "Edit entry" : "Check and save";
  $("card-heard-label").textContent = edit ? "Originally heard" : "Heard";
  $("date-field").hidden = !edit;
  $("btn-fix").hidden = edit;
  $("btn-delete").hidden = !edit;
  $("btn-save").textContent = saveLabel();
  // An attendance row stays attendance; a money entry cannot become attendance.
  $("f-type").disabled = editingAttendance;
  $("f-type").querySelector('option[value="attendance"]').disabled = edit && !editingAttendance;
  $("att-add").hidden = editingAttendance;
  hideDeleteConfirm();
  $("card-history").hidden = true;
  if (edit) loadHistory(target);
}

/** The edit card lists what this entry looked like before each change. */
async function loadHistory(target) {
  const box = $("card-history");
  try {
    const path = target.kind === "attendance" ? "attendance" : "entries";
    const rows = await api("GET", `/api/${path}/${target.id}/history`);
    if (!rows.length || card.target !== target) return;
    $("card-history-list").replaceChildren(...rows.map((h) => {
      const when = `${shortDate(h.changed_at.slice(0, 10))}, ${formatTime(h.changed_at)}`;
      const old = h.old;
      const what = old.type === "attendance" || old.trade
        ? `${old.count} ${old.trade}`
        : `${entryTitle(old)} · ${rupees(old.amount)}`;
      return el("li", null, `${when}: ${h.kind === "delete" ? "deleted" : "was"} ${what}`);
    }));
    box.hidden = false;
  } catch {
    box.hidden = true;               // the history is a bonus: never block editing
  }
}

function showCard(heard) {
  $("card-heard").textContent = heard || "—";
  showCardError("");
  setPill("");
  $("card").hidden = false;
  document.body.classList.add("sheet-open");
  $("card").querySelector(".sheet-inner").scrollTop = 0;
}

function openCard(entry, heard, lang) {
  card.heard = heard;
  card.lang = lang;
  setCardMode("new");
  fillForm(entry);
  showCard(heard);
}

function shortDate(iso) {
  if (iso === serverToday) return "today";
  if (serverToday && iso === addDays(serverToday, -1)) return "yesterday";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function describeRow(e) {
  if (e.type === "attendance") return `${tr("Attendance")} · ${e.count} ${e.trade} · ${shortDate(e.date)}`;
  return `${entryTitle(e)} · ${rupees(e.amount)} · ${shortDate(e.date)}`;
}

/** Open an existing entry or attendance row for editing. No voice here: it is all taps. */
function openEdit(e) {
  newFlow();
  const isAttendance = e.type === "attendance";
  card.heard = e.spoken_text || "";
  card.lang = e.language || langCode();
  setCardMode("edit", { kind: isAttendance ? "attendance" : "entry", id: e.id, summary: describeRow(e) });
  fillForm(isAttendance ? { type: "attendance", attendance: [{ trade: e.trade, count: e.count }] } : e);
  if (isAttendance) {
    for (const b of $("att-rows").querySelectorAll(".remove")) b.hidden = true;  // use Delete instead
  }
  $("f-date").value = e.date;
  if (serverToday) $("f-date").max = serverToday;
  showCard(e.spoken_text || "(added without voice)");
}

function closeCard() {
  newFlow();
  card.queue = [];
  $("card").hidden = true;
  document.body.classList.remove("sheet-open");
  setPill("");
  showCardError("");
  hideDeleteConfirm();
}

/* ---------------------------------------------------------------- delete (in-page confirm) */

function showDeleteConfirm() {
  if (card.mode !== "edit") return;
  showCardError("");
  $("delete-what").textContent = card.target.summary;
  $("card-actions").hidden = true;
  $("delete-confirm").hidden = false;
  $("delete-confirm").scrollIntoView({ block: "nearest" });
  $("btn-delete-no").focus();
}

function hideDeleteConfirm() {
  $("delete-confirm").hidden = true;
  $("card-actions").hidden = false;
}

async function deleteTarget() {
  if (card.saving || card.mode !== "edit") return;
  const { kind, id } = card.target;
  const yes = $("btn-delete-yes");
  card.saving = true;
  yes.disabled = true;
  yes.textContent = "Deleting…";
  try {
    await api("DELETE", kind === "attendance" ? `/api/attendance/${id}` : `/api/entries/${id}`);
  } catch (err) {
    hideDeleteConfirm();
    showCardError(err.message);
    return;
  } finally {
    card.saving = false;
    yes.disabled = false;
    yes.textContent = "Yes, delete";
  }
  closeCard();
  toast("Deleted ✓");
  refreshAfterChange();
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
      case "wage": return `Wages of ${amt} rupees to ${e.person}${pay}.`;
      case "shop_payment": return `Paid ${amt} rupees to ${e.vendor}${pay}, to clear udhaar.`;
      case "material": return `${qty}${e.item || "material"}${e.vendor ? " from " + e.vendor : ""} for ${amt} rupees${pay}.`;
      case "expense": return `${e.item || CATEGORY_LABELS[e.category] || "Expense"} ${amt} rupees${pay}.`;
      case "cash_in": return e.person ? `${e.person} gave back ${amt} rupees${pay}.`
        : `Received ${amt} rupees${pay ? pay : " cash"}.`;
      default: return e.reduce ? `Take ${rows} off the attendance.` : `Today ${rows} present.`;
    }
  }
  if (lang === "te") {
    const pay = { upi: " UPI ద్వారా", credit: " అప్పు" }[e.payment] || "";
    switch (e.type) {
      case "advance": return `${e.person} కి ${amt} రూపాయలు అడ్వాన్స్${pay}.`;
      case "wage": return `${e.person} కి ${amt} రూపాయలు కూలి${pay}.`;
      case "shop_payment": return `${e.vendor} కి ${amt} రూపాయలు బాకీ చెల్లింపు${pay}.`;
      case "material": return `${qty}${e.item || ""}${e.vendor ? ", " + e.vendor + " నుండి" : ""}, ${amt} రూపాయలు${pay}.`;
      case "expense": return `${e.item || CATEGORY_LABELS[e.category] || ""} ${amt} రూపాయలు${pay}.`;
      case "cash_in": return e.person ? `${e.person} ${amt} రూపాయలు తిరిగి ఇచ్చారు.` : `${amt} రూపాయలు వచ్చాయి.`;
      default: return e.reduce ? `హాజరు నుండి ${rows} తగ్గించాలి.` : `ఈరోజు ${rows} వచ్చారు.`;
    }
  }
  const pay = { upi: " UPI se", credit: " udhaar" }[e.payment] || "";
  switch (e.type) {
    case "advance": return `${e.person} ko ${amt} rupaye advance${pay}.`;
    case "wage": return `${e.person} ko ${amt} rupaye mazdoori${pay}.`;
    case "shop_payment": return `${e.vendor} ko ${amt} rupaye diye${pay}, udhaar mein se.`;
    case "material": {
      const item = ITEM_HI[e.item] || e.item || "maal";
      return `${qty}${item}${e.vendor ? ", " + e.vendor + " se" : ""}, ${amt} rupaye${pay}.`;
    }
    case "expense": return `${e.item || CATEGORY_HI[e.category] || "kharcha"} ${amt} rupaye${pay}.`;
    case "cash_in": return e.person ? `${e.person} ne ${amt} rupaye wapas diye${pay}.`
      : `${amt} rupaye${pay || " cash"} mila.`;
    default: return e.reduce ? `Hazri se ${rows} kam karna hai.` : `Aaj ${rows} aaye.`;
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
  if (field === "type") {
    const type = typeFromAnswer(answer);
    if (type) chooseType(type);
    return;
  }
  // "paanch sau", "ఆరు వందలు", "Suresh ko": read on the server by the same rules.
  const a = await readAnswer(answer, field !== "amount");
  let value = a ? (field === "amount" ? a.amount : a.name) : null;

  if (field === "amount") {
    if (value == null) {
      const digits = answer.replace(/[,\s]/g, "").match(/\d+/);
      value = digits ? Number(digits[0]) : null;
    }
    if (value) { $("f-amount").value = String(value); $("amount-calc").hidden = true; }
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
    const key = field === "vendor" && currentType() === "shop_payment" ? "vendorTo" : field;
    if (!T.ask[key]) break;
    const hint = field === "type" ? "Listening… say advance or mazdoori" : "Listening…";
    const answer = await speakThenListen(T.ask[key][card.lang], id, hint, PAUSE.field);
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
  const prompt = (card.when ? T.yesterday[card.lang] + " " : "") + readbackText(readForm(), card.lang)
    + " " + T.savePrompt[card.lang];
  let next = prompt;
  for (let attempt = 0; attempt < 3; attempt++) {
    const answer = await speakThenListen(next, id, "Listening… say haan (yes) or nahi (no)", PAUSE.yesno);
    if (!alive(id) || answer === null) return;
    const said = yesNo(answer);
    if (said === "yes") return saveCard();
    if (said === "cancel") return closeCard();
    if (answer) {
      // "Nahi, 600 tha" or "Suresh ko": change just that, then read it back again.
      const fixed = await applyCorrection(answer);
      if (!alive(id)) return;
      if (fixed) return runVoiceConfirm(id);
      if (said === "no") return fixByVoice(id);
      next = T.unclear[card.lang];          // heard something, not a yes or no: ask again
    } else {
      next = T.savePrompt[card.lang];       // heard nothing: ask again
    }
  }
  setPill("Didn't catch a yes. Tap Save, or Fix by voice to change something.");
}

/**
 * A spoken correction on the card. A full sentence ("Suresh ko 600 advance") replaces the
 * card; a part ("600", "nahi 600 tha", "mazdoori", "UPI se", "Suresh ko 600") changes only
 * that box. Returns true if something changed.
 */
async function applyCorrection(answer) {
  const now = readForm();
  const kind = now.type;
  const wantsName = ["advance", "wage", "material", "shop_payment"].includes(kind);
  const a = await readAnswer(answer, false);
  let changed = false;
  if (a) {
    if (a.amount > 0 && a.amount !== now.amount) {
      $("f-amount").value = String(a.amount);
      $("amount-calc").hidden = true;           // the sum shown no longer matches
      changed = true;
    }
    if (a.type && a.type !== kind && (kind === "advance" || kind === "wage")) { chooseType(a.type); changed = true; }
    if (a.payment && a.payment !== now.payment) { setPayment(a.payment); changed = true; }
    if (a.name && wantsName) {
      const box = kind === "advance" || kind === "wage" ? "f-person" : "f-vendor";
      if (a.name !== $(box).value.trim()) { $(box).value = a.name; changed = true; }
    }
  }
  if (!changed) {
    // Not a part: maybe a whole new entry ("nahi, 5 bag cement 1200 ka").
    let result = null;
    try { result = await parseText(answer); } catch { result = null; }
    const e = result && result.kind === "entries" && result.entries.length === 1 && result.entries[0];
    if (e && e.amount != null && (e.person || e.vendor || e.item || e.type === "attendance")) {
      card.heard = answer;
      card.lang = langCode(result.language);
      $("card-heard").textContent = answer;
      fillForm(e);
      return true;
    }
  }
  if (changed) {
    if (card.confirmed) clearWarnings();     // changed: check again on save
    refreshMissing();
  }
  return changed;
}

/** Amount, name, type and payment from a short answer. Rules on the server, no AI call. */
async function readAnswer(text, wantName) {
  try {
    return await api("POST", "/api/answer", { text, language: card.lang, want_name: Boolean(wantName) });
  } catch {
    return null;
  }
}

async function fixByVoice(id) {
  let next = T.fix[card.lang];
  for (let attempt = 0; attempt < 2; attempt++) {
    const answer = await speakThenListen(next, id, "Listening… say what to change, like 600 or Suresh");
    if (!alive(id) || answer === null) return;
    next = T.fix[card.lang];
    if (!answer) continue;
    const said = yesNo(answer);
    if (said === "yes") return saveCard();   // nothing to change after all
    if (said === "cancel") return closeCard();
    const fixed = await applyCorrection(answer);
    if (!alive(id)) return;
    if (fixed) {
      if (voiceFlowOn()) return runVoiceConfirm(id);
      setPill("");
      return;
    }
  }
  setPill("Didn't understand that. Edit the boxes, or tap Fix by voice.");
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
  const editing = card.mode === "edit";
  const btn = $("btn-save");
  btn.disabled = true;
  btn.textContent = "Saving…";
  try {
    if (editing) {
      await saveEdit(entry);
    } else {
      const payload = {
        ...entry, spoken_text: card.heard, language: card.lang, confirm: card.confirmed, checks: true,
        heard_as: card.parsed, save_id: card.saveId, date: card.when ? addDays(istToday(), -1) : istToday(),
      };
      let saved = null;
      try {
        saved = await api("POST", "/api/entries", payload);
      } catch (err) {
        if (!err.network) throw err;
        queuePending(payload);          // no internet: keep it on the phone, send it later
        card.queued = true;
      }
      rememberSaved(saved);
      buzz();
      hideFirstHint();
    }
  } catch (err) {
    setPill("");
    if (err.warnings) {
      showWarnings(err.warnings);
      if (card.voice && voiceFlowOn()) confirmWarningByVoice(newFlow(), err.warnings, entry);
      return;
    }
    showCardError(err.message);
    return;
  } finally {
    card.saving = false;
    btn.disabled = false;
    btn.textContent = saveLabel();
  }
  const lang = card.lang;
  const { queue, voice, heard } = card;
  closeCard();
  if (editing) {
    toast("Changes saved ✓");
  } else {
    $("type-input").value = "";
    showLive("");
    if (card.queued) {
      card.queued = false;
      toast("Saved on this phone. It will be sent when the internet is back.", 4500);
    } else {
      toast(entry.reduce ? "Attendance reduced ✓" : entry.type === "attendance" ? "Attendance saved ✓" : "Saved ✓");
    }
    refreshAfterChange();
    if (queue.length) return openNextQueued(queue, voice, heard, lang);
    if (voice && handsFreeOn() && voiceFlowOn()) {
      await speak(T.saved[lang], lang);
      return handsFreeNext(lang);
    }
    speak(T.saved[lang], lang);
    return;
  }
  refreshAfterChange();
}

/* ---------------------------------------------------------------- no internet */

// Saves made while offline wait here (in this browser) and are sent when the connection is back.
const PENDING_KEY = "pendingSaves";
let flushing = false;

function readPending() {
  try { return JSON.parse(localStorage.getItem(PENDING_KEY) || "[]"); } catch { return []; }
}
function writePending(list) {
  try { localStorage.setItem(PENDING_KEY, JSON.stringify(list)); } catch { /* storage full or blocked */ }
  showPending();
}
function queuePending(payload) {
  writePending([...readPending(), payload]);
}

function showPending() {
  const n = readPending().length;
  const box = $("pending-banner");
  box.hidden = n === 0;
  if (n) box.textContent = n === 1 ? "1 entry is waiting to be sent. It is safe on this phone."
    : `${n} entries are waiting to be sent. They are safe on this phone.`;
}
function showOffline() {
  $("offline-banner").hidden = navigator.onLine !== false;
}

/** Send the saved-while-offline entries, oldest first. Stops at the first sign the network is still down. */
async function flushPending() {
  if (flushing || navigator.onLine === false) return;
  let list = readPending();
  if (!list.length) return;
  flushing = true;
  let sent = 0;
  let refused = null;
  try {
    while (list.length) {
      const payload = list[0];
      try {
        await api("POST", "/api/entries", payload);
        sent += 1;
      } catch (err) {
        // No connection, no PIN, or the server is restarting or busy: keep it on the phone
        const wait = (e) => e.network || e.pin || e.status >= 500 || e.status === 429;
        if (wait(err)) break;
        const codes = (err.warnings || []).map((w) => w.code);
        if (err.warnings && codes.includes("duplicate") && !payload.save_id) {
          // The first try reached the server before the connection dropped: it is already saved.
        } else if (err.warnings) {
          try { await api("POST", "/api/entries", { ...payload, confirm: true }); sent += 1; }
          catch (again) { if (wait(again)) break; refused = [payload, again]; }
        } else {
          refused = [payload, err];          // cannot be saved as it is: say so, do not block the rest
        }
      }
      list = list.slice(1);
      writePending(list);
    }
  } finally {
    flushing = false;
    showPending();
  }
  if (refused) {
    toast(`Could not save "${refused[0].spoken_text}": ${refused[1].message} Please say it again.`, 8000);
  } else if (sent) {
    toast(`${sent} saved ${sent === 1 ? "entry" : "entries"} sent ✓`, 3500);
  }
  if (sent) refreshAfterChange();
}

/* ---------------------------------------------------------------- save warnings */

const T_WARN = {
  large_amount: { hi: "Yeh bada amount hai, {amt} rupaye.", en: "That is a large amount, {amt} rupees.",
                  te: "ఇది పెద్ద మొత్తం, {amt} రూపాయలు." },
  duplicate: { hi: "Yahi entry abhi save hui thi.", en: "The same entry was just saved.",
               te: "ఇదే ఎంట్రీ ఇప్పుడే సేవ్ అయింది." },
  rate_high: { hi: "{item} ka rate zyada lag raha hai: {per} rupaye {unit}, aam taur par {usual}.",
    en: "The {item} rate looks high: {per} rupees a {unit}, usually about {usual}.",
    te: "{item} రేటు ఎక్కువగా ఉంది: {unit}కు {per} రూపాయలు, సాధారణంగా {usual}." },
  rate_low: { hi: "{item} ka rate kam lag raha hai: {per} rupaye {unit}, aam taur par {usual}.",
    en: "The {item} rate looks low: {per} rupees a {unit}, usually about {usual}.",
    te: "{item} రేటు తక్కువగా ఉంది: {unit}కు {per} రూపాయలు, సాధారణంగా {usual}." },
  cash_low: { hi: "Haath mein itna cash nahi hai, sirf {left} rupaye hai. Pehle cash mila likh lijiye.",
    en: "There is not enough cash in hand, only {left} rupees. Record the cash received first.",
    te: "చేతిలో అంత క్యాష్ లేదు, {left} రూపాయలు మాత్రమే ఉంది. ముందు వచ్చిన క్యాష్ నమోదు చేయండి." },
  attendance_again: { hi: "Aaj pehle se likha hai: {marked}. Save karne par {total} ho jayega.",
    en: "Already marked: {marked}. Saving makes it {total}.",
    te: "ఇప్పటికే నమోదైంది: {marked}. సేవ్ చేస్తే {total} అవుతుంది." },
  again: { hi: "Phir bhi save karoon?", en: "Save anyway?", te: "అయినా సేవ్ చేయనా?" },
};

/** Large amount or a repeat: show why, and turn Save into "Save anyway". */
function showWarnings(warnings) {
  const box = $("card-warn");
  box.replaceChildren(...warnings.map((w) => el("p", null, "⚠ " + w.message)));
  box.hidden = false;
  card.confirmed = true;
  $("btn-save").textContent = saveLabel();
  box.scrollIntoView({ block: "nearest" });
}

function clearWarnings() {
  card.confirmed = false;
  $("card-warn").hidden = true;
  if (!card.saving) $("btn-save").textContent = saveLabel();
}

async function confirmWarningByVoice(id, warnings, entry) {
  const lang = card.lang;
  const said = warnings
    .map((w) => ((T_WARN[w.code] || {})[lang] || "").replace(/\{(\w+)\}/g,
      (_, k) => (k === "amt" ? entry.amount : (w.data || {})[k] ?? "")))
    .join(" ");
  let next = `${said} ${T_WARN.again[lang]}`;
  for (let attempt = 0; attempt < 2; attempt++) {
    const answer = await speakThenListen(next, id, "Listening… say haan (yes) or nahi (no)", PAUSE.yesno);
    if (!alive(id) || answer === null) return;
    const reply = yesNo(answer);
    if (reply === "yes") return saveCard();
    if (reply === "cancel") return closeCard();
    if (answer && await applyCorrection(answer)) {   // "nahi, 5000" fixes the amount instead
      if (!alive(id)) return;
      return runVoiceConfirm(id);
    }
    if (!alive(id)) return;
    if (reply === "no") return fixByVoice(id);
    next = T_WARN.again[lang];
  }
  setPill("Tap Save anyway, or fix the boxes.");
}

/** After saving one entry of a multi-entry sentence, show the next one. */
async function openNextQueued(queue, voice, heard, lang) {
  const id = newFlow();
  if (voice) await speak(T.saved[lang], lang);
  if (!alive(id)) return;
  openCard(queue[0], heard, lang);
  card.voice = voice;
  card.queue = queue.slice(1);
  toast(`Next entry (${queue.length} left)`, 2500);
  if (voice && voiceFlowOn()) runVoiceConfirm(id);
  else focusFirstMissing();
}

function saveEdit(entry) {
  const date = $("f-date").value || null;
  const { kind, id } = card.target;
  if (kind === "attendance") {
    const row = entry.attendance[0];
    return api("PUT", `/api/attendance/${id}`, { trade: row.trade, count: row.count, date });
  }
  return api("PUT", `/api/entries/${id}`, { ...entry, date, checks: true, confirm: card.confirmed });
}

/** After any save, edit or delete: refresh the tiles, and the ledger if it is open. */
function refreshAfterChange() {
  loadHome();
  if (!$("view-ledger").hidden) loadLedger();
}

/* ================================================================ ledger screen */

const ledger = { type: "", seq: 0, timer: null };

function istToday() {
  return serverToday || new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

function addDays(iso, n) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

function ledgerQuery() {
  const p = new URLSearchParams();
  const today = istToday();
  const range = $("lf-range").value;
  if (range === "today") p.set("date", today);
  else if (range === "yesterday") p.set("date", addDays(today, -1));
  else if (range === "week") { p.set("from", addDays(today, -6)); p.set("to", today); }
  else if (range === "pick" && $("lf-date").value) p.set("date", $("lf-date").value);
  if (ledger.type) p.set("type", ledger.type);
  const q = $("lf-q").value.trim();
  if (q) p.set("q", q);
  return p.toString();
}

async function loadLedger() {
  const seq = ++ledger.seq;
  if (!serverToday) {
    try { serverToday = (await api("GET", "/api/status")).today; } catch { /* fall back to the phone's clock */ }
  }
  let rows;
  try {
    rows = await api("GET", "/api/entries?" + ledgerQuery());
  } catch (err) {
    if (seq !== ledger.seq) return;
    $("ledger-error").textContent = err.message;
    $("ledger-error").hidden = false;
    $("ledger-summary").textContent = "";
    $("ledger-list").replaceChildren();
    $("ledger-empty").hidden = true;
    return;
  }
  if (seq !== ledger.seq) return;   // a newer search already finished
  $("ledger-export").href = "/api/export.csv?" + ledgerQuery();   // exports what the filters show
  $("ledger-error").hidden = true;
  renderLedger(rows);
}

// Shop payments are not new spending: they pay off material already counted.
const SPENDING = ["advance", "wage", "material", "expense"];

function renderLedger(rows) {
  const money = rows.filter((r) => r.type !== "attendance");
  const spent = money.filter((r) => SPENDING.includes(r.type)).reduce((t, r) => t + r.amount, 0);
  const received = money.filter((r) => r.type === "cash_in").reduce((t, r) => t + r.amount, 0);
  const workers = rows.filter((r) => r.type === "attendance").reduce((t, r) => t + r.count, 0);

  const parts = [];
  if (money.length) parts.push(`${money.length} ${money.length === 1 ? "entry" : "entries"}`);
  if (spent) parts.push(`Spent ${rupees(spent)}`);
  if (received) parts.push(`Received ${rupees(received)}`);
  if (workers) parts.push(`${workers} workers`);
  $("ledger-summary").textContent = parts.join(" · ");
  $("ledger-empty").hidden = rows.length > 0;

  const days = new Map();
  for (const r of rows) {
    if (!days.has(r.date)) days.set(r.date, []);
    days.get(r.date).push(r);
  }
  const sections = [];
  for (const [date, dayRows] of days) {
    const section = el("section", "day");
    const head = el("h2", "day-head");
    head.append(el("span", null, cap(shortDate(date))));
    const daySpent = dayRows.filter((r) => SPENDING.includes(r.type)).reduce((t, r) => t + r.amount, 0);
    if (daySpent) head.append(el("span", "day-total", `Spent ${rupees(daySpent)}`));
    const list = el("ul", "entry-list");
    list.append(...dayRows.map(entryRow));
    section.append(head, list);
    sections.push(section);
  }
  $("ledger-list").replaceChildren(...sections);
}

function setLedgerType(type) {
  ledger.type = type;
  for (const chip of $("lf-type").querySelectorAll(".chip")) {
    chip.setAttribute("aria-pressed", String(chip.dataset.type === type));
  }
  loadLedger();
}

function onRangeChange() {
  const pick = $("lf-range").value === "pick";
  const input = $("lf-date");
  input.hidden = !pick;
  input.max = istToday();
  if (pick && !input.value) input.value = istToday();
  loadLedger();
}

/* ================================================================ people screen */

function personRow({ icon, title, meta, amount, amountClass, sub, label, onTap }) {
  const li = el("li");
  const btn = el("button", "entry entry-btn");
  btn.type = "button";
  btn.setAttribute("aria-label", label);
  const main = el("span", "entry-main");
  main.append(el("span", "entry-title", title), el("span", "entry-meta", meta));
  const right = el("span", "entry-amount " + (amountClass || ""), amount);
  if (sub) right.append(el("span", "sub", sub));
  btn.append(el("span", "entry-icon", icon), main, right);
  btn.addEventListener("click", onTap);
  li.append(btn);
  return li;
}

/** Open the Ledger searching for one person or shop ("" = everything). */
function openLedgerFor(name) {
  $("lf-q").value = name;
  $("lf-range").value = "all";
  $("lf-date").hidden = true;
  ledger.type = "";
  for (const chip of $("lf-type").querySelectorAll(".chip")) {
    chip.setAttribute("aria-pressed", String(chip.dataset.type === ""));
  }
  location.hash = "ledger";
}

const daysText = (n) => `${Number(n)} ${Number(n) === 1 ? "day" : "days"}`;

/** One worker on the People screen: days, rate, what is still to pay, and a box to set the rate. */
function workerItem(w) {
  const today = w.advance_today ? `Today ${rupees(w.advance_today)} · ` : "";
  const wages = (w.total_wages ? `Wages ${rupees(w.total_wages)} · ` : "") +
    (w.advance_returned ? `Gave back ${rupees(w.advance_returned)} · ` : "");
  const hasRate = Boolean(w.daily_rate);
  let row;
  if (hasRate) {
    const owes = w.due > 0, over = w.due < 0;
    const worked = `${daysText(w.days_worked)} × ${rupees(w.daily_rate)} = ${rupees(w.earned)}`;
    row = personRow({
      icon: "👷",
      title: w.trade ? `${w.name} · ${cap(w.trade)}` : w.name,
      meta: `${worked} · Advance ${rupees(w.total_advance)} · ${wages}`.replace(/ · $/, ""),
      amount: rupees(Math.abs(w.due)),
      amountClass: owes ? "owed" : "clear",
      sub: owes ? "to pay" : over ? "paid extra" : "settled",
      label: `${w.name}, ${worked}, advance ${rupees(w.total_advance)}, wages ${rupees(w.total_wages)}. ` +
        `${owes ? "Still to pay " + rupees(w.due) : over ? "Paid extra " + rupees(-w.due) : "Settled"}. Tap to see entries.`,
      onTap: () => openLedgerFor(w.name),
    });
  } else {
    const days = `${w.days_present} ${w.days_present === 1 ? "day" : "days"} present`;
    row = personRow({
      icon: "👷",
      title: w.trade ? `${w.name} · ${cap(w.trade)}` : w.name,
      meta: wages + today + (w.trade ? days : "Trade not set") + " · Daily rate not set",
      amount: rupees(w.total_advance),
      sub: "advance",
      label: `${w.name}, total advance ${rupees(w.total_advance)}, ` +
        `${w.total_wages ? "wages paid " + rupees(w.total_wages) + ", " : ""}${days}. Daily rate not set. Tap to see entries.`,
      onTap: () => openLedgerFor(w.name),
    });
  }

  const form = el("form", "rate-form");
  const input = el("input");
  input.type = "text";
  input.inputMode = "numeric";
  input.placeholder = "Daily rate ₹";
  input.value = hasRate ? String(w.daily_rate) : "";
  input.setAttribute("aria-label", `${w.name} daily rate in rupees`);
  const save = el("button", "btn btn-light", "Save rate");
  save.type = "submit";
  form.append(input, save);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const raw = input.value.trim();
    const rate = raw === "" ? null : toNumber(raw);
    if (raw !== "" && (!rate || rate <= 0)) { toast("Type the daily rate in rupees, for example 800."); input.focus(); return; }
    save.disabled = true;
    try {
      await api("PUT", `/api/workers/${w.id}/rate`, { rate });
      toast(rate ? "Daily rate saved ✓" : "Daily rate cleared");
      loadPeople();
    } catch (err) {
      toast(err.message, 4000);
    } finally {
      save.disabled = false;
    }
  });
  row.append(form);
  return row;
}

async function loadPeople() {
  let workers, vendors;
  try {
    [workers, vendors] = await Promise.all([api("GET", "/api/workers"), api("GET", "/api/vendors")]);
  } catch (err) {
    $("people-error").textContent = err.message;
    $("people-error").hidden = false;
    return;
  }
  $("people-error").hidden = true;
  $("worker-list").replaceChildren(...workers.map((w) => workerItem(w)));
  $("vendor-list").replaceChildren(...vendors.map((v) => {
    const owes = v.owed > 0;
    const paid = v.paid ? ` · Paid ${rupees(v.paid)}` : "";
    return personRow({
      icon: "🏪",
      title: v.name,
      meta: `Bought ${rupees(v.total_bought)} · ${v.purchases} ${v.purchases === 1 ? "purchase" : "purchases"}${paid}`,
      amount: owes ? rupees(v.owed) : v.owed < 0 ? rupees(-v.owed) : "No udhaar",
      amountClass: owes ? "owed" : "clear",
      sub: owes ? "udhaar" : v.owed < 0 ? "paid ahead" : "",
      label: `${v.name}, bought ${rupees(v.total_bought)}, ` +
        `${owes ? "owed " + rupees(v.owed) : v.owed < 0 ? "paid ahead " + rupees(-v.owed) : "nothing owed"}. Tap to see entries.`,
      onTap: () => openLedgerFor(v.name),
    });
  }));
}

/* ================================================================ daily summary screen */

async function loadSummary() {
  const dateInput = $("sum-date");
  const today = istToday();
  dateInput.max = today;
  if (!dateInput.value) dateInput.value = today;
  if (!$("sum-lang").dataset.touched) $("sum-lang").value = langCode(speechLang());
  const share = $("sum-share");
  let data;
  try {
    const q = new URLSearchParams({ date: dateInput.value || today, lang: $("sum-lang").value });
    data = await api("GET", "/api/summary?" + q);
  } catch (err) {
    $("summary-error").textContent = err.message;
    $("summary-error").hidden = false;
    return;
  }
  $("summary-error").hidden = true;
  $("sum-text").textContent = data.text;
  share.href = "https://wa.me/?text=" + encodeURIComponent(data.text);
}

async function copySummary() {
  const text = $("sum-text").textContent;
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied ✓ Paste it in any chat.");
  } catch {
    const range = document.createRange();          // fallback: select it for a manual copy
    range.selectNodeContents($("sum-text"));
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    toast("Text selected. Press copy.");
  }
}

/* ================================================================ settings screen */

const TEST_PHRASE = {
  hi: "Ramesh ko 500 rupaye advance. Save karoon?",
  en: "Advance of 500 rupees to Ramesh. Shall I save?",
  te: "రమేష్ కి 500 రూపాయలు అడ్వాన్స్. సేవ్ చేయనా?",
};

function setRadio(name, value) {
  for (const r of document.querySelectorAll(`input[name="${name}"]`)) r.checked = r.value === value;
}

async function loadSettings() {
  setRadio("speechlang", speechLang());
  setRadio("readback", readBackOn() ? "on" : "off");
  setRadio("uilang", uiLang());
  setRadio("handsfree", handsFreeOn() ? "on" : "off");
  try {
    const [settings, status] = await Promise.all([api("GET", "/api/settings"), api("GET", "/api/status")]);
    $("set-site").value = settings.site_name;
    $("set-site").placeholder = settings.site_name_default;
    lastStatus = status;
    const keys = [
      ["Sarvam (voice + understanding)", status.keys.sarvam],
      ["Gemini (backup understanding)", status.keys.gemini],
    ];
    $("reset-btn").disabled = !status.demo_reset;
    $("reset-off").hidden = Boolean(status.demo_reset);
    $("reset-confirm").hidden = true;
    $("set-keys").replaceChildren(...keys.map(([name, set]) => {
      const li = el("li");
      li.append(el("span", set ? "yes" : "no", set ? "✓ " : "✗ "), document.createTextNode(`${name}: ${set ? "key set" : "key not set"}`));
      return li;
    }));
  } catch (err) {
    toast(err.message, 4000);
  }
}

async function resetDemo() {
  $("reset-yes").disabled = true;
  try {
    await api("POST", "/api/demo/reset", { confirm: true });
    forgetLastSaved();
    $("reset-confirm").hidden = true;
    toast("Demo data restored ✓", 3500);
    refreshAfterChange();
  } catch (err) {
    toast(err.message, 5000);
  } finally {
    $("reset-yes").disabled = false;
  }
}

async function saveSiteName(ev) {
  ev.preventDefault();
  const name = $("set-site").value.trim();
  if (!name) { toast("Site name cannot be empty."); $("set-site").focus(); return; }
  try {
    const saved = await api("PUT", "/api/settings", { site_name: name });
    $("set-site").value = saved.site_name;
    $("site-name").textContent = saved.site_name;
    toast("Site name saved ✓");
  } catch (err) {
    toast(err.message, 4000);
  }
}

/* ================================================================ screens */

const VIEWS = {
  "": { id: "view-home", load: () => loadHome() },
  "#ledger": { id: "view-ledger", load: () => loadLedger() },
  "#people": { id: "view-people", load: () => loadPeople() },
  "#summary": { id: "view-summary", load: () => loadSummary() },
  "#settings": { id: "view-settings", load: () => { loadSettings(); loadTeam(); } },
  "#activity": { id: "view-activity", load: () => loadActivity() },
};
const SCREEN_HASH = { Home: "", Ledger: "ledger", People: "people", "Daily summary": "summary",
  Settings: "settings", Activity: "activity" };
// Which tab lights up for each screen. Summary, settings and activity live under "More".
const TAB_OF = { "": "Home", "#ledger": "Ledger", "#people": "People", "#summary": "More",
  "#settings": "More", "#activity": "More" };

let openedFromHome = false;     // so the back arrow can use the browser's history

function showView() {
  let hash = VIEWS[location.hash] ? location.hash : "";
  if (hash === "#activity" && me.role !== "owner") hash = "";
  newFlow();                      // leaving a screen stops any voice conversation
  if (!$("card").hidden) closeCard();
  closeMore();
  if (!hash) { openedFromHome = false; showLive(""); }
  for (const [h, view] of Object.entries(VIEWS)) $(view.id).hidden = h !== hash;
  for (const tab of document.querySelectorAll(".tab")) {
    if (tab.dataset.screen === TAB_OF[hash]) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  VIEWS[hash].load();
}

function openMore() {
  $("more-sheet").hidden = false;
  document.body.classList.add("sheet-open");
  const first = $("more-sheet").querySelector(".more-item");
  if (first) first.focus();
}

function closeMore() {
  if ($("more-sheet").hidden) return;
  $("more-sheet").hidden = true;
  if ($("card").hidden) document.body.classList.remove("sheet-open");
}

function goScreen(screen) {
  if (screen === "More") { openMore(); return; }
  closeMore();
  if (screen === "Mic") {                 // the middle tab: back to today and start listening
    const elsewhere = Boolean(location.hash);
    if (elsewhere) location.hash = "";
    unlockSpeech();
    // After the screen change has run (it stops any voice flow), not before.
    setTimeout(onMicTap, elsewhere ? 150 : 0);
    return;
  }
  openedFromHome = !location.hash;
  if (screen === "Ledger") openLedgerFor("");   // always start with no filters
  else location.hash = SCREEN_HASH[screen];
}

function goHome(ev) {
  ev.preventDefault();
  if (openedFromHome) history.back();
  else location.hash = "";
}

/* ================================================================ wiring */

function init() {
  ensureTradeList();
  $("no-voice").hidden = voiceAvailable();

  showFirstHint();
  showPending();
  showOffline();
  window.addEventListener("offline", showOffline);
  window.addEventListener("online", () => { showOffline(); toast("Back online ✓", 2500); flushPending(); });
  setInterval(flushPending, 20000);
  flushPending();
  $("first-hint-close").addEventListener("click", hideFirstHint);
  $("card-when-today").addEventListener("click", () => { card.when = null; $("card-when").hidden = true; });
  $("mic-btn").addEventListener("click", () => { unlockSpeech(); onMicTap(); });
  $("type-form").addEventListener("submit", onTypeSubmit);

  $("f-type").addEventListener("change", () => { chooseType(currentType()); });
  $("type-ask-advance").addEventListener("click", () => chooseType("advance"));
  $("type-ask-wage").addEventListener("click", () => chooseType("wage"));
  form().addEventListener("input", () => {
    showCardError("");
    $("amount-calc").hidden = true;        // the sum shown no longer matches
    if (card.confirmed) clearWarnings();   // changed something: check again on Save
    refreshMissing();
  });
  form().addEventListener("submit", (ev) => { ev.preventDefault(); saveCard(); });
  // Touching the card by hand stops the voice conversation.
  form().addEventListener("focusin", () => { newFlow(); setPill(""); });
  $("att-add").addEventListener("click", () => { addAttendanceRow(); refreshMissing(); });

  $("btn-save").addEventListener("click", saveCard);
  $("btn-cancel").addEventListener("click", closeCard);
  $("btn-fix").addEventListener("click", () => {
    unlockSpeech();
    if (!voiceAvailable()) { showCardError("Voice works in Chrome. Edit the boxes instead."); return; }
    showCardError("");
    fixByVoice(newFlow());
  });
  $("answer-say").addEventListener("click", () => {
    newFlow();
    speak(lastAnswer.text, lastAnswer.lang).then(() => {
      if (!readBackOn() || !synth) toast("Voice read-back is off or not available here.");
    });
  });
  $("answer-close").addEventListener("click", () => { newFlow(); hideAnswer(); });
  $("btn-delete").addEventListener("click", showDeleteConfirm);
  $("btn-delete-no").addEventListener("click", () => { hideDeleteConfirm(); $("btn-delete").focus(); });
  $("btn-delete-yes").addEventListener("click", deleteTarget);
  $("pin-form").addEventListener("submit", onPinSubmit);
  $("lock-btn").addEventListener("click", lockThisPhone);
  $("reset-btn").addEventListener("click", () => { $("reset-confirm").hidden = false; $("reset-no").focus(); });
  $("reset-no").addEventListener("click", () => { $("reset-confirm").hidden = true; $("reset-btn").focus(); });
  $("reset-yes").addEventListener("click", resetDemo);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !$("more-sheet").hidden) { closeMore(); return; }
    if (ev.key !== "Escape" || $("card").hidden) return;
    if (!$("delete-confirm").hidden) hideDeleteConfirm();
    else closeCard();
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => goScreen(btn.dataset.screen));
  });
  $("more-close").addEventListener("click", closeMore);
  $("say-chips").addEventListener("click", (ev) => {
    const chip = ev.target.closest(".say");
    if (!chip) return;
    $("type-input").value = chip.textContent.trim();
    $("type-form").requestSubmit();                 // the same path as typing it: card, read-back, yes
  });
  $("more-sheet").addEventListener("click", (ev) => { if (ev.target === $("more-sheet")) closeMore(); });
  document.querySelector("[data-home]").addEventListener("click", (ev) => { ev.preventDefault(); goScreen("Home"); });
  $("user-chip").addEventListener("click", () => goScreen("Settings"));
  $("team-form").addEventListener("submit", addTeamMember);
  $("activity-btn").addEventListener("click", () => goScreen("Activity"));
  const revokeLabel = $("revoke-btn").textContent;
  $("revoke-btn").addEventListener("click", () => confirmTwice($("revoke-btn"), revokeLabel, revokeAll));

  document.querySelectorAll(".back-btn").forEach((a) => a.addEventListener("click", goHome));

  // Daily summary
  $("sum-date").addEventListener("change", loadSummary);
  $("sum-lang").addEventListener("change", () => { $("sum-lang").dataset.touched = "1"; loadSummary(); });
  $("sum-copy").addEventListener("click", copySummary);

  // Settings
  $("settings-form").addEventListener("submit", saveSiteName);
  document.querySelectorAll('input[name="speechlang"]').forEach((r) => r.addEventListener("change", () => {
    localStorage.setItem("speechLang", r.value);
    refreshStatusLine();
    toast(`Speech language: ${LANGS[r.value]}`);
  }));
  document.querySelectorAll('input[name="readback"]').forEach((r) => r.addEventListener("change", () => {
    localStorage.setItem("readBack", r.value);
    toast(r.value === "on" ? "Read-back on" : "Read-back off");
  }));
  document.querySelectorAll('input[name="uilang"]').forEach((r) => r.addEventListener("change", () => {
    setUiLang(r.value);
    showFirstHint();
    refreshAfterChange();            // rows built by the app use the new language too
  }));
  document.querySelectorAll('input[name="handsfree"]').forEach((r) => r.addEventListener("change", () => {
    localStorage.setItem("handsFree", r.value);
    toast(r.value === "on" ? "Hands-free on: it will ask \"Agla?\" after each save" : "Hands-free off");
  }));
  $("set-test-voice").addEventListener("click", () => {
    if (!synth) { toast("This browser cannot speak. Try Chrome."); return; }
    if (!readBackOn()) { toast("Read-back is off. Turn it on to hear entries."); return; }
    const lang = langCode(speechLang());
    speak(TEST_PHRASE[lang], lang);
  });

  // Ledger filters
  $("lf-q").addEventListener("input", () => {
    clearTimeout(ledger.timer);
    ledger.timer = setTimeout(loadLedger, 300);
  });
  $("lf-q").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") { clearTimeout(ledger.timer); loadLedger(); ev.target.blur(); }
  });
  $("lf-range").addEventListener("change", onRangeChange);
  $("lf-date").addEventListener("change", loadLedger);
  $("lf-type").addEventListener("click", (ev) => {
    const chip = ev.target.closest(".chip");
    if (chip) setLedgerType(chip.dataset.type);
  });

  window.addEventListener("hashchange", showView);
  loadSession().finally(showView);      // know who is signed in before drawing the screen
}

init();
