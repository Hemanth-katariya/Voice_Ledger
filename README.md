# Voice Ledger

**A voice-first expense ledger for construction sites in India.** The site supervisor (munshi) taps the mic and says one sentence in Hindi, Telugu, English or a mix, for example *"Ramesh ko 500 advance diya"*. The app turns it into a ledger entry, shows it on a card, reads it back aloud, and saves it only after the supervisor says *"haan"* or taps Save. They can also ask *"aaj kitna kharcha hua?"* and hear the answer.

Built for the Scaler x Wispr Flow **"India Runs on Voice"** hackathon (theme: Livelihoods and small business).

**Live demo:** https://65-2-57-111.sslip.io (open in Chrome). The link opens the product page, which has a box to try a sentence without signing in. **Open the app** asks for the site PIN. The live server uses Sarvam for speech and, when the rules are unsure, for understanding.

![Voice Ledger product page](docs/images/landing.jpg)

| Today | Confirm before saving | Workers and shops |
|---|---|---|
| <img src="docs/images/home.jpg" width="260" alt="Home screen with totals and a big mic button"> | <img src="docs/images/confirm.jpg" width="260" alt="Confirm card for a cement purchase on credit"> | <img src="docs/images/people.jpg" width="260" alt="People screen with advances and dues"> |

## A two-minute demo

1. **Speak an entry** (Hindi, Telugu, English or a mix): *"Ramesh ko 500 advance diya"*. Watch the card fill, hear it read back, say *"haan"*.
2. **Say something messy:** *"Raju ko 700 aur Suresh ko 300 advance"* gives two cards. *"chai pani"* with no amount makes the app ask *"Kitne rupaye?"* aloud. *"hello"* gets a polite *"Samjha nahi"* with examples, never a wrong entry.
3. **Fix a mistake by voice:** *"nahi 600 tha"* changes the last entry, but only after a spoken yes. *"last entry delete karo"* does the same for delete.
4. **Ask questions:** *"aaj kitna kharcha hua"*, *"is hafte kitna"*, *"cement pe kitna kharcha hua"*, *"Balaji ka kitna baaki hai"*.
5. **The wage ledger:** *"Ramesh aaj aaya"*, *"Lakshmi aadha din"*, *"Ramesh ki dihadi 800 hai"*, then *"Ramesh ka hisaab"*: days × rate − advances − wages = what is still to pay.
6. **Hands-free:** turn on "Keep listening after save" and speak five entries in a row, ending with *"bas"*.
7. **Show the safety net:** a ₹40,000 bill for 10 bags of cement is flagged as too high; every edit keeps the old version; the CSV opens in Excel.
8. **Switch the language** in Settings to Telugu or Hindi, and add the app to the home screen.

Why voice wins here: the munshi's hands are dusty, the sun is bright, he speaks three languages in one sentence, and he cannot type on a phone mid-task. The rule parser reads all 397 sentences in the test bank with **no AI at all**, so the app keeps working with no key and no cloud model.

## The problem

On most small and mid-size building sites, the munshi keeps the day's money in a pocket diary: advances to workers, cement and sand bought on credit, tractor hire, chai, cash received from the owner. Entries are written late, from memory, in mixed languages, and the owner only sees a total at the end of the week, if at all. Typing into an accounting app on a phone, in the sun, with dusty hands, does not happen.

Voice Ledger lets the munshi speak each payment the moment it happens, the way they would say it to a person, and keeps a clean, searchable ledger with live totals: spent today, cash in hand, workers present, and how much is owed to each shop.

## Architecture

```mermaid
flowchart LR
    subgraph Phone["Phone browser"]
        MIC["Mic or typing box"]
        CARD["Confirm card<br/>read aloud"]
        UI["Today, Ledger, People,<br/>WhatsApp summary"]
    end
    subgraph Server["One Docker container: FastAPI"]
        SEC["Security<br/>PIN, roles, rate limits, headers"]
        RULES["Rule parser<br/>Hindi, Telugu, English"]
        CHECK["Cross-check and validation"]
        DB[("SQLite<br/>ledger, history, activity log")]
    end
    subgraph AI["Optional AI services"]
        STT["Sarvam speech to text"]
        LLM["Sarvam chat, then Gemini"]
    end
    MIC --> SEC
    SEC -. audio .-> STT
    STT --> RULES
    SEC --> RULES
    RULES -- sure --> CHECK
    RULES -. unsure .-> LLM
    LLM -.-> CHECK
    CHECK --> CARD
    CARD -- "haan / Save" --> DB
    DB --> UI
```

### How one sentence becomes an entry

```mermaid
sequenceDiagram
    actor M as Munshi
    participant P as Phone
    participant S as Server
    M->>P: "Ramesh ko 500 advance diya"
    P->>S: text or audio
    S->>S: rules read it, AI only if unsure
    S-->>P: advance, 500, Ramesh, cash
    P->>M: card, "Save karoon?"
    M->>P: "haan"
    P->>S: save
    S-->>P: saved, totals updated
```

## Run it

You need Docker. No keys and no `.env` file are needed.

```bash
git clone https://github.com/Hemanth-katariya/Voice_Ledger.git
cd Voice_Ledger
docker compose up
```

Open **http://localhost:3000** in **Chrome**. You see the product page; press **Open the app** (or go to http://localhost:3000/app). With no `APP_PIN` there is no sign-in. Voice in no-key mode uses Chrome's built-in speech recognition; any browser can use the typing box.

The first start creates a demo site with three workers, two shops and about eight entries for today and yesterday, so the home screen is never empty. Data is kept in a Docker volume. To start again from the demo data: `docker compose down -v` and then `docker compose up`.

> The microphone only works on `localhost` or HTTPS, which is a browser rule.

## Try these sentences

Tap the mic and speak, or type them in the box under the mic.

| Say | What happens |
|---|---|
| Ramesh ko 500 advance diya | Advance ₹500 to Ramesh, paid in cash |
| रमेश को 500 एडवांस दिया | The same, in Devanagari |
| Suresh ko pandrah sau advance | ₹1,500: Hindi number words work |
| 3 bag cement Balaji Traders se 1200 mein | Material: cement, 3 bags, from Balaji Traders, ₹1,200 |
| ek trolley ret 2500 udhaar | Sand bought on credit. The app asks *"Kis dukaan se?"* (which shop?) |
| tractor ka bhada 800 | Expense, transport |
| chai 120 | Expense, food |
| sir se 20000 cash mila | Cash received. Cash in hand goes up |
| aaj 5 mason aur 8 helper aaye | Attendance: 5 masons, 8 helpers |
| Ramesh ko 500 mazdoori di | Wages ₹500 to Ramesh (not an advance) |
| Ramesh ko 500 diya | Advance or wages was not said, so the app asks *"Advance ya mazdoori?"* |
| Balaji ko 5000 diye | Paid to shop: Balaji Traders' udhaar goes down by ₹5,000 |
| Balaji ka udhaar chukaya 2000 PhonePe se | Paid to shop by UPI |
| dhai hazaar Ramesh ko UPI se | ₹2,500 to Ramesh by UPI; the app asks advance or wages |
| Ramesh ko advance diya | Amount is missing, so the app asks *"Kitne rupaye?"* (how much?) |
| aaj kitna kharcha hua | Spoken answer: today's total, split into material, advance and other |
| Ramesh ko kitna advance diya | Ramesh's total advance so far |
| Balaji ka kitna baaki hai | How much is owed to Balaji Traders |
| aaj kitne log aaye | Who came today |
| Raju ko 700 aur Suresh ko 300 advance | Two entries from one sentence, one card each (aur, and or a comma splits them) |
| Ramesh aaj aaya / Ramesh aadha din / Lakshmi aaj nahi aayi | Marks one worker's day: full, half, or not there |
| Ramesh ki dihadi 800 hai | Sets Ramesh's daily rate to ₹800 |
| Ramesh ka hisaab | Days × rate, advances, wages and what is still to pay, in one answer |
| is hafte kitna kharcha hua / kal kitna / 12 tarikh ko kitna | Spending this week (last 7 days), yesterday, or on a date |
| cement pe kitna kharcha hua / material kitna aaya | Spending on one item or kind |
| sabse zyada kharcha kis pe hua | The biggest spending this week |
| kitna udhaar baaki hai | Udhaar owed to all shops |
| Ramesh ne 500 wapas kiye | Ramesh returns advance: cash in hand goes up and his advance total goes down |
| 2 mason kam karo | Takes 2 off today's mason count. Refused if fewer are marked |
| last entry delete karo / nahi 600 tha | Deletes the last entry, or changes its amount. Asks first, and does nothing on "nahi" |
| ledger kholo / settings / summary bhejo | Opens a screen, or the summary ready to share on WhatsApp |
| hello, kya haal hai | Not an entry: the app says *"Samjha nahi"* and shows what to say |

At the read-back, say **haan / ok / theek hai / save** to save, **nahi** to say the entry again, or **cancel** to drop it. You can also just tap the boxes and edit.

## What's in the app

- **Product page** (`/`): the problem, how it works, a screen recording of the app, security, and a "try a sentence" box that uses the rules only, sample names, and saves nothing.
- **Owner and munshi logins:** see Security below.
- **Today** (`/app`): site name and date; tiles for Spent today, Cash in hand and Workers present; a big mic; where today's money went; example sentences to tap; today's entries (tap one to edit). A bottom bar moves between Today, Ledger, People and More.
- **Confirm card:** what was heard, the fields, read-back aloud, voice yes/no, questions for anything missing, and Fix by voice.
- **Entry types:** advance, wages, material, expense, paid to shop, cash received, attendance. Money to a saved shop (or a name like "Gupta Hardware") is a shop payment and lowers udhaar; it is not counted again as spending. Money to a worker with no "advance" or "mazdoori" in the sentence gets the question *"Advance ya mazdoori?"*, answered by voice or with one tap.
- **Ledger:** every entry, newest first, grouped by day. Filter by date and type, and search by name or item (for example *रमेश* finds Ramesh). Tap an entry to edit or delete it.
- **People:** workers with total advance, wages paid and days present; shops with total bought, paid back, and udhaar (credit) still owed. Tap one to see their entries.
- **Daily summary:** a short day summary in Hindi, English or Telugu, with **Share on WhatsApp** and Copy.
- **Settings:** site name, speech language (Hindi, Telugu, English), read-back on/off, and which AI keys are set.
- **Safety checks:** a warning before saving amounts over ₹50,000, or the same entry twice within a minute; an unusual price ("10 bag cement 40000" is ₹4,000 a bag when cement usually costs about ₹400); and a cash payment bigger than the cash in hand. "Save anyway" confirms, by tap or by voice, and every warning is spoken in Hindi, English or Telugu.
- **Who came, and what is owed:** mark one worker's day by voice, set a daily rate, and the People screen shows days × rate, minus advances and wages, as the amount still to pay. A rate can also be typed on the People screen.
- **Hands-free mode:** in Settings, "Keep listening after save". After each save the app says *"Agla?"* and listens again. Say *"bas"* or *"stop"* to end it; it also stops after one silent wait.
- **Voice commands and navigation:** change or delete the last entry, open a screen, share the summary. Nothing is changed until the supervisor says yes or taps Yes.
- **Audit trail:** the old version of every edited or deleted entry is kept. Edited entries show an "edited" tag, and the edit card lists the earlier versions.
- **Learns from corrections:** if the supervisor fixes a name or an item on the card (heard "Rameez", saved "Ramesh"), the app remembers the heard spelling and gets it right next time.
- **Export:** a button on the Ledger screen downloads what you see as a CSV that opens in Excel (Hindi and Telugu text intact, dates as DD/MM/YYYY).
- **Interface language:** Settings > Interface language switches the labels, buttons and tiles between English, Hindi (Roman script) and Telugu. The first-run tip and every spoken word follow too.
- **Install on the phone:** Chrome's "Add to Home screen" gives the app its own icon and full-screen window (web app manifest and icons; no service worker, on purpose).
- **No internet:** a banner says so. An entry already on the confirm card can still be saved: it waits on the phone, is shown as "waiting to be sent", and goes to the server when the connection returns. Understanding a new sentence still needs the server.
- **"Kal" entries:** "kal 3 mason aaye the" or "Ramesh ko kal 500 advance diya" are saved on yesterday's date, shown on the card with a "Use today" button.
- **Demo reset:** Settings has a "Reset to demo data" button for events, off unless `DEMO_RESET=on` is set (see below).
- **Sign-in:** with `APP_PIN` set, the owner signs in with it, and each munshi with their own PIN added in Settings. With no `APP_PIN` (a fresh clone) there is no sign-in screen and everyone is the owner.
- **AI cost control:** the rule parser answers first when it is sure (amount said, nothing missing, a saved name); only unclear sentences go to the AI. Each phone is also limited to 20 AI calls a minute and the site to 1,500 a day; past that the app quietly uses browser speech and the rules.

## Security

With `APP_PIN` set:

- **Two roles.** The owner can do everything. A munshi adds entries and fixes today's, but cannot change or delete earlier days, download the ledger, change settings or daily rates, or manage logins. The server enforces this.
- **PINs.** Munshi PINs are stored only as salted scrypt hashes; easy PINs like 1234 are refused. Wrong tries are limited (5 per phone per 10 minutes, 50 an hour for everyone).
- **Sessions** are signed, `HttpOnly`, `SameSite=Strict` cookies that expire after 30 days. The owner can remove a munshi or sign out all other phones at once; changing `APP_PIN` signs everyone out.
- **Who did what:** every entry records who made it, edits and deletes keep the old version, and the owner has an activity log (sign-ins, wrong PINs, changes, exports).

Always on: Content Security Policy, HSTS over HTTPS, no framing, a permissions policy that allows only the microphone, cross-site changes refused, request size limits, no public API docs, and `/.well-known/security.txt`. A backup of the database is made daily.

## No-key mode and key mode

Everything works with no keys. Keys make speech and understanding better.

| | No key (default) | With keys |
|---|---|---|
| Speech to text | Chrome's Web Speech API, language set in Settings | Audio recorded in the browser and sent to **Sarvam** (`saaras:v4`), which detects the language by itself |
| Understanding the sentence | Rule-based parser (Hindi in Roman and Devanagari, English, basic Telugu) | The rules when they are sure; otherwise **Sarvam** `sarvam-105b`, then **Gemini** if Sarvam fails, then the rules |
| Reading back | Browser speech synthesis | Same |

The status line at the bottom of the home screen shows the current mode, for example *"Speech: browser (Hindi) · Understanding: basic rules (AI key not set)"*.

If an AI call fails, times out (8 seconds) or returns bad JSON, the app moves to the next option and shows a short note, for example *"Sarvam AI is busy (rate limit). Used basic rules."* It never crashes. If Sarvam speech fails, the app switches to Chrome's voice for the rest of the visit. Whatever an AI returns goes through the same checks as the rules: valid types, amount limits, names matched to saved workers and shops, and amounts thrown away if no number was actually spoken.

### Environment variables and API keys

All are optional. With none set, the app runs in no-key mode. They are listed with placeholder values in [`.env.example`](.env.example).

| Variable | What it is for | Default if not set |
|---|---|---|
| `SARVAM_API_KEY` | Sarvam AI key: speech to text (`saaras:v4`) and understanding (`sarvam-105b`) | not set: Chrome speech + rules |
| `GEMINI_API_KEY` | Google AI Studio key: Gemini, used if Sarvam understanding fails | not set: rules |
| `SITE_NAME` | Site name shown on the home screen (can also be changed in Settings) | `Demo Site` |
| `DB_PATH` | SQLite file location (only change it when running outside Docker) | `/data/ledger.db` |
| `APP_PIN` | Owner PIN (digits). Turns sign-in on; changing it signs every phone out | not set: no sign-in |
| `DEMO_RESET` | Set to `on` to enable Settings > "Reset to demo data", which erases everything and restores the demo ledger. Leave it empty on any site with real records | off |
| `AI_LIMIT_PER_MINUTE` | Most AI calls (speech or understanding) one phone may make per minute | `20` |
| `AI_LIMIT_PER_DAY` | Most AI calls for the whole site per day | `1500` |
| `RULES_FIRST` | `on`: use the rules when they are sure and ask the AI only when not. `off`: always ask the AI | `on` |
| `SARVAM_STT_MODEL` | Sarvam speech model, in case it is renamed | `saaras:v4` |
| `SARVAM_CHAT_MODEL` | Sarvam chat model | `sarvam-105b` |
| `GEMINI_MODEL` | Gemini model | `gemini-3.5-flash-lite` |

A key left as its `.env.example` placeholder (`your-...-here`) counts as not set.

### Adding keys

1. Copy the example file: `cp .env.example .env`
2. Put your keys in `.env`:
   ```
   SARVAM_API_KEY=...      # from your Sarvam AI dashboard
   GEMINI_API_KEY=...      # from Google AI Studio
   ```
3. Restart: `docker compose up --build`

`.env` is in `.gitignore` and is never committed. Keys are only sent in request headers. The app never shows them: `/api/status` and the Settings screen only say *set* or *not set*. Every variable is listed in [`.env.example`](.env.example), including optional model-name overrides in case a provider renames a model.

## Tech

- **Backend:** Python 3.12, FastAPI, uvicorn, SQLite (built-in `sqlite3`), `httpx` for Sarvam and Gemini.
- **Frontend:** plain HTML, CSS and JavaScript, with no build step. Web Speech API, `speechSynthesis` and MediaRecorder.
- **Packaging:** one Docker container, port 3000, data on a named volume.
- **Design:** mobile first for one hand in bright sun, with high contrast and big touch targets; wider two-column layout on a laptop.

```
app/
  main.py      API routes
  parser.py    rule-based parser          lexicon.py  keyword and number lists (Roman, Devanagari, Telugu)
  names.py     name matching (रमेश = Ramesh, Balaji = Balaji Traders)
  ai.py        Sarvam speech, Sarvam then Gemini parsing, fallback chain
  auth.py      logins, roles, hashed PINs, signed sessions, wrong-try and AI usage limits
  entries.py   checking, saving, editing, warnings
  answers.py   spoken answers in Hindi, Telugu, English
  reports.py   totals shared by tiles, answers and People
  summary.py   WhatsApp summary
  db.py        schema, settings, seed data
static/        landing.html/css/js (product page), index.html, style.css, app.js, i18n.js
tests/         parser, API, ledger, AI (with a fake HTTP layer), answers, people, warnings, wages, PIN, security,
               and the off-script sentence bank (offscript_sentences.py, score_offscript.py)
```

Run the tests (382 of them) inside the container:

```bash
docker compose run --rm app python -m unittest discover -s tests
```

Score the rule parser (no AI) on the bank of unscripted sentences: `python tests/score_offscript.py` (add `-v` to list any failures).

## API

```
GET    /api/session           {pin_required, unlocked, user}    POST /api/pin {pin}    POST /api/pin/lock
POST   /api/try               {text} public try-it box: rules only, saves nothing
GET    /api/users             POST /api/users {name, pin}   DELETE /api/users/{id}   owner only
POST   /api/sessions/revoke   owner only: sign out all other phones
GET    /api/activity          owner only: who did what
GET    /api/status            modes, site name, which keys are set (true/false only)
POST   /api/transcribe        audio -> {text, language}; 400 "SARVAM_API_KEY not set" without a key
POST   /api/parse             {text, language} -> entries or a question
POST   /api/entries           save one confirmed entry (409 with warnings unless confirm=true)
GET    /api/entries           ?date=&from=&to=&type=&q=  newest first
PUT    /api/entries/{id}      edit          DELETE /api/entries/{id}
PUT    /api/attendance/{id}   edit          DELETE /api/attendance/{id}
GET    /api/today             ?date= tiles and today's entries
POST   /api/ask               {text, language} or a parsed question -> {answer_text, data}
GET    /api/entries/{id}/history      earlier versions of an entry (also /api/attendance/{id}/history)
GET    /api/export.csv        ?date=&from=&to=&type=&q=  the ledger as a CSV for Excel
POST   /api/worker-attendance {people: [{name, present: 1 | 0.5 | 0}]}  who came   GET ?date=
POST   /api/workers/rate      {name, rate}   PUT /api/workers/{id}/rate   daily rate
POST   /api/demo/reset        {confirm: true}  demo only, needs DEMO_RESET=on
GET    /api/workers           advances, wages, days present, daily rate, days worked, amount due
GET    /api/vendors           total bought and amount owed
GET    /api/summary           ?date=&lang= plain-text summary for WhatsApp
GET    /api/settings          PUT /api/settings  site name
```

## Known limits

- Without a key, voice needs Chrome. Other browsers can type.
- Attendance by name ("Ramesh aaj aaya") works for workers already saved. A new name is not made up from a sentence about attendance: add the worker with an advance or wages first. "5 mason aaye" still counts by trade.
- "This week" means the last 7 days.
- Saving offline works only for an entry already on the card (the sentence is understood by the server); the entry's time is the time it was sent.
- Hindi labels are in Roman script (the same as the spoken Hindi); Telugu labels are in Telugu script.
- Telugu without a key is best effort (basic words and numbers).
- One site per install. PINs are short, so the lockout matters; there is no second factor yet, and the database backups stay on the same server.

## Next steps

- A service worker so the app itself opens with no signal, and rule-based understanding on the phone.
- Several sites under one owner, and off-site backups.
- Photo of the bill attached to a material entry.
- An automatic daily WhatsApp summary to the owner, and alerts for unusual spending.
- Tuning with real Sarvam speech in noisy site conditions, and more Telugu.

## Built with

Built using **Wispr Flow** for voice dictation.
