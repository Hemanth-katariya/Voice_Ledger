/* Voice Ledger landing page: hero animation, "try a sentence" box, menu. No outside code. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const inr = (n) => "₹" + Number(n).toLocaleString("en-IN");

  /* ------------------------------------------------------------ menu */
  const menu = $("menu-btn"), links = $("nav-links");
  menu.addEventListener("click", () => {
    const open = links.classList.toggle("open");
    menu.setAttribute("aria-expanded", String(open));
  });
  links.addEventListener("click", (ev) => {
    if (ev.target.closest("a")) { links.classList.remove("open"); menu.setAttribute("aria-expanded", "false"); }
  });

  /* ------------------------------------------------------------ already signed in? */
  fetch("/api/session", { cache: "no-store" }).then((r) => r.json()).then((s) => {
    if (s && s.pin_required && s.unlocked && s.user) {
      document.querySelectorAll(".open-app").forEach((a) => {
        a.firstChild.textContent = "Open your ledger ";
      });
    }
  }).catch(() => { /* offline: links still work */ });

  /* ------------------------------------------------------------ hero phone */
  const DEMOS = [
    { said: "Ramesh ko 500 advance diya", icon: "🤝", type: "Advance",
      fields: [["To", "Ramesh"], ["Amount", "₹500"], ["Paid by", "Cash"]],
      read: "“Ramesh ko 500 rupaye advance. Save karoon?”", spent: 500, cash: -500 },
    { said: "Balaji se 3 bag cement pandrah sau mein udhaar", icon: "🧱", type: "Material",
      fields: [["Item", "3 bag cement"], ["Shop", "Balaji Traders"], ["Amount", "₹1,500"], ["Paid by", "Udhaar"]],
      read: "“3 bag cement, Balaji Traders se, 1500 rupaye udhaar.”", spent: 1500, cash: 0 },
    { said: "aaj 5 mason aur 8 helper aaye", icon: "👷", type: "Attendance",
      fields: [["Mason", "5"], ["Helper", "8"]],
      read: "“Aaj 5 mason, 8 helper aaye.”", spent: 0, cash: 0 },
    { said: "రమేష్ కు 500 అడ్వాన్స్", icon: "🤝", type: "Advance",
      fields: [["To", "Ramesh"], ["Amount", "₹500"], ["Paid by", "Cash"]],
      read: "“రమేష్ కి 500 రూపాయలు అడ్వాన్స్.”", spent: 500, cash: -500 },
  ];
  const state = { spent: 4320, cash: 15680 };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  function showDemo(d) {
    $("demo-icon").textContent = d.icon;
    $("demo-type").textContent = d.type;
    $("demo-readback").textContent = "🔊 " + d.read;
    $("demo-fields").replaceChildren(...d.fields.flatMap(([k, v]) => [el("dt", null, k), el("dd", null, v)]));
  }

  async function bump(id, value) {
    const b = $(id);
    b.textContent = inr(value);
    b.classList.add("bump");
    await sleep(700);
    b.classList.remove("bump");
  }

  async function heroLoop() {
    const card = $("demo-card"), bubble = $("demo-bubble"), said = $("demo-said");
    if (reduced) {                       // a still picture instead of a film
      showDemo(DEMOS[0]);
      said.textContent = DEMOS[0].said;
      card.classList.add("show", "read", "saved");
      return;
    }
    for (let i = 0; ; i = (i + 1) % DEMOS.length) {
      const d = DEMOS[i];
      card.className = "ph-card";
      said.textContent = "";
      bubble.classList.add("listening");
      await sleep(500);
      for (const ch of d.said) { said.textContent += ch; await sleep(42); }
      bubble.classList.remove("listening");
      await sleep(350);
      showDemo(d);
      card.classList.add("show");
      await sleep(900);
      card.classList.add("read");
      await sleep(1600);
      card.classList.add("saved");
      if (d.spent) { state.spent += d.spent; bump("demo-spent", state.spent); }
      if (d.cash) { state.cash += d.cash; bump("demo-cash", state.cash); }
      await sleep(2200);
    }
  }
  heroLoop();

  /* ------------------------------------------------------------ try a sentence */
  const TYPE = {
    advance: ["🤝", "Advance"], wage: ["💵", "Wages"], material: ["🧱", "Material"], expense: ["🧾", "Expense"],
    shop_payment: ["🏪", "Paid to shop"], cash_in: ["💰", "Cash received"], attendance: ["👷", "Attendance"],
  };
  const PAY = { cash: "Cash", upi: "UPI / Bank", credit: "Udhaar (credit)" };
  const ASK = {
    amount: "Kitne rupaye? (How much?)", person: "Kisko diya? (To whom?)", vendor: "Kis dukaan se? (Which shop?)",
    type: "Advance ya mazdoori? (Advance or wages?)", attendance: "Kitne log aaye? (How many came?)",
  };
  const TOPIC = {
    spend_today: "How much was spent", cash_in_hand: "Cash in hand", worker_advance: "A worker's advances",
    vendor_due: "What a shop is owed", attendance_today: "Who came to work", help: "A question",
  };
  const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

  function fieldsOf(e) {
    const rows = [];
    const missing = new Set(e.missing || []);
    const add = (k, v, key) => rows.push([k, v, key && missing.has(key)]);
    if (e.type === "attendance") {
      for (const r of e.attendance || []) add(cap(r.trade), String(r.count));
      if (e.reduce) add("Change", "Take off today's count");
      return rows;
    }
    add("Amount", e.amount != null ? inr(e.amount) : "— will ask", "amount");
    if (e.type === "advance" || e.type === "wage") add("To", e.person || "— will ask", "person");
    if (e.type === "cash_in" && e.person) add("Returned by", e.person);
    if (e.type === "material" || e.type === "shop_payment") add("Shop", e.vendor || "— will ask", "vendor");
    if (e.item) add("Item", (e.quantity != null ? `${e.quantity} ${e.unit || ""} ` : "") + e.item);
    if (e.category && e.type === "expense") add("Category", cap(e.category));
    if (e.payment) add("Paid by", PAY[e.payment] || e.payment);
    if (e.calc) add("Worked out", e.calc);
    return rows;
  }

  function renderEntry(e) {
    const box = el("div", "r-entry");
    const [icon, label] = TYPE[e.type] || ["•", cap(e.type)];
    const head = el("div", "r-type");
    const asks = (e.missing || []).length > 0;
    head.append(el("span", null, icon), el("span", null, label),
      el("span", "pill" + (asks ? " ask" : ""), asks ? "Will ask" : "Ready to save"));
    const dl = el("dl", "r-fields");
    for (const [k, v, miss] of fieldsOf(e)) {
      const dd = el("dd", (miss ? "missing" : "") + (k === "Amount" && !miss ? " r-amount" : ""), v);
      dl.append(el("dt", null, k), dd);
    }
    box.append(head, dl);
    if (asks) box.append(el("p", "r-ask", "🔊 The app asks: " + (e.missing || []).map((m) => ASK[m] || m).join(" · ")));
    return box;
  }

  function render(text, data) {
    const out = $("try-result");
    const parts = [el("p", "r-heard", "Heard"), el("p", "r-said", text)];
    if (data.kind === "entries") {
      for (const e of data.entries) parts.push(renderEntry(e));
      if (data.entries.length > 1) parts.push(el("p", "r-note", `Two entries in one sentence: ${data.entries.length} cards, saved one by one.`));
      parts.push(el("p", "r-note", "In the app this card is read aloud, and saved when you say “haan”."));
    } else if (data.kind === "question") {
      const q = data.question || {};
      const box = el("div", "r-entry");
      const head = el("div", "r-type");
      head.append(el("span", null, "❓"), el("span", null, "Question"), el("span", "pill", "Answered aloud"));
      const dl = el("dl", "r-fields");
      dl.append(el("dt", null, "About"), el("dd", null, TOPIC[q.topic] || cap(q.topic || "question")));
      if (q.name) dl.append(el("dt", null, "Name"), el("dd", null, q.name));
      if (q.day) dl.append(el("dt", null, "When"), el("dd", null, cap(q.day)));
      box.append(head, dl);
      parts.push(box, el("p", "r-note", "In the app the answer comes from your own ledger, spoken in your language, for example: “Aaj kul 4,320 rupaye kharch hue.”"));
    } else if (data.kind === "command") {
      parts.push(el("p", "r-ask", "A command, like “last entry delete karo”. The app asks before doing it."));
    } else {
      const why = { not_done: "It says the money has not been paid yet, so nothing would be saved. That is on purpose.",
        left: "People leaving is not attendance, so nothing would be saved.",
        short: "A short delivery is not a purchase, so nothing would be saved." }[data.reason];
      parts.push(el("p", "r-ask", why || "Not sure what this is. The app would ask you to say it again, and never guess."));
    }
    out.replaceChildren(...parts);
  }

  async function understand(text) {
    text = (text || "").trim();
    if (!text) return;
    const out = $("try-result");
    out.setAttribute("aria-busy", "true");
    try {
      const res = await fetch("/api/try", {
        method: "POST", cache: "no-store", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || "Could not check that. Try again.");
      render(text, data);
    } catch (err) {
      out.replaceChildren(el("p", "r-error", err.message || "Could not reach the server."));
    } finally {
      out.removeAttribute("aria-busy");
    }
  }

  $("try-form").addEventListener("submit", (ev) => { ev.preventDefault(); understand($("try-input").value); });
  $("try-examples").addEventListener("click", (ev) => {
    const b = ev.target.closest(".ex");
    if (!b) return;
    $("try-input").value = b.textContent;
    understand(b.textContent);
  });

  // Speak instead of typing, where the browser can (Chrome).
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SR) {
    const mic = $("try-mic");
    mic.hidden = false;
    let rec = null;
    mic.addEventListener("click", () => {
      if (rec) { rec.stop(); return; }
      rec = new SR();
      rec.lang = "hi-IN";
      rec.interimResults = true;
      mic.classList.add("on");
      rec.onresult = (ev) => {
        const r = ev.results[ev.results.length - 1];
        $("try-input").value = r[0].transcript;
        if (r.isFinal) understand(r[0].transcript);
      };
      rec.onend = () => { mic.classList.remove("on"); rec = null; };
      rec.onerror = () => { mic.classList.remove("on"); rec = null; };
      rec.start();
    });
  }

  /* ------------------------------------------------------------ reveal on scroll */
  if (!reduced && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }, { threshold: 0.12 });
    document.querySelectorAll(".section .card, .step, .role, .sec, .stat, .faq").forEach((n) => {
      n.classList.add("reveal");
      io.observe(n);
    });
  }
})();
