# Voice Ledger

**A voice-first expense ledger for construction sites in India.** The site supervisor (munshi) taps the mic and says one sentence in Hindi, Telugu, English or a mix, for example *"Ramesh ko 500 advance diya"*. The app turns it into a ledger entry, shows it on a card, reads it back aloud, and saves it only after the supervisor says *"haan"* or taps Save. They can also ask *"aaj kitna kharcha hua?"* and hear the answer.

Built for the Scaler x Wispr Flow **"India Runs on Voice"** hackathon (theme: Livelihoods and small business).

**Live demo:** https://65-2-57-111.sslip.io (open in Chrome; it runs in no-key mode with sample data).

## The problem

On most small and mid-size building sites, the munshi keeps the day's money in a pocket diary: advances to workers, cement and sand bought on credit, tractor hire, chai, cash received from the owner. Entries are written late, from memory, in mixed languages, and the owner only sees a total at the end of the week, if at all. Typing into an accounting app on a phone, in the sun, with dusty hands, does not happen.

Voice Ledger lets the munshi speak each payment the moment it happens, the way they would say it to a person, and keeps a clean, searchable ledger with live totals: spent today, cash in hand, workers present, and how much is owed to each shop.

## Run it

You need Docker. No keys and no `.env` file are needed.

```bash
git clone https://github.com/Hemanth-katariya/Voice_Ledger.git
cd Voice_Ledger
docker compose up
```

Open **http://localhost:3000** in **Chrome** (voice in no-key mode uses Chrome's built-in speech recognition; any browser can use the typing box).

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

At the read-back, say **haan / ok / theek hai / save** to save, **nahi** to say the entry again, or **cancel** to drop it. You can also just tap the boxes and edit.

## What's in the app

- **Today:** site name and date; tiles for Spent today, Cash in hand and Workers present; a big mic; today's entries (tap one to edit).
- **Confirm card:** what was heard, the fields, read-back aloud, voice yes/no, questions for anything missing, and Fix by voice.
- **Entry types:** advance, wages, material, expense, paid to shop, cash received, attendance. Money to a saved shop (or a name like "Gupta Hardware") is a shop payment and lowers udhaar; it is not counted again as spending. Money to a worker with no "advance" or "mazdoori" in the sentence gets the question *"Advance ya mazdoori?"*, answered by voice or with one tap.
- **Ledger:** every entry, newest first, grouped by day. Filter by date and type, and search by name or item (for example *रमेश* finds Ramesh). Tap an entry to edit or delete it.
- **People:** workers with total advance, wages paid and days present; shops with total bought, paid back, and udhaar (credit) still owed. Tap one to see their entries.
- **Daily summary:** a short day summary in Hindi, English or Telugu, with **Share on WhatsApp** and Copy.
- **Settings:** site name, speech language (Hindi, Telugu, English), read-back on/off, and which AI keys are set.
- **Safety checks:** a warning before saving amounts over ₹50,000, or the same entry twice within a minute ("Save anyway" to confirm, by tap or by voice).

## No-key mode and key mode

Everything works with no keys. Keys make speech and understanding better.

| | No key (default) | With keys |
|---|---|---|
| Speech to text | Chrome's Web Speech API, language set in Settings | Audio recorded in the browser and sent to **Sarvam** (`saaras:v4`), which detects the language by itself |
| Understanding the sentence | Rule-based parser (Hindi in Roman and Devanagari, English, basic Telugu) | **Sarvam** `sarvam-105b`, then **Gemini** if Sarvam fails, then the rules |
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
- **Design:** mobile first for one hand in bright sun. Body text is at least 18px, contrast is high, touch targets are big, and width is capped at about 480px on a laptop.

```
app/
  main.py      API routes
  parser.py    rule-based parser          lexicon.py  keyword and number lists (Roman, Devanagari, Telugu)
  names.py     name matching (रमेश = Ramesh, Balaji = Balaji Traders)
  ai.py        Sarvam speech, Sarvam then Gemini parsing, fallback chain
  entries.py   checking, saving, editing, warnings
  answers.py   spoken answers in Hindi, Telugu, English
  reports.py   totals shared by tiles, answers and People
  summary.py   WhatsApp summary
  db.py        schema, settings, seed data
static/        index.html, style.css, app.js
tests/         parser, API, ledger, AI (with a fake HTTP layer), answers, people, warnings, wages
```

Run the tests (130 of them) inside the container:

```bash
docker compose run --rm app python -m unittest discover -s tests
```

## API

```
GET    /api/status            modes, site name, which keys are set (true/false only)
POST   /api/transcribe        audio -> {text, language}; 400 "SARVAM_API_KEY not set" without a key
POST   /api/parse             {text, language} -> entries or a question
POST   /api/entries           save one confirmed entry (409 with warnings unless confirm=true)
GET    /api/entries           ?date=&from=&to=&type=&q=  newest first
PUT    /api/entries/{id}      edit          DELETE /api/entries/{id}
PUT    /api/attendance/{id}   edit          DELETE /api/attendance/{id}
GET    /api/today             ?date= tiles and today's entries
POST   /api/ask               {text, language} or a parsed question -> {answer_text, data}
GET    /api/workers           total advances and days present
GET    /api/vendors           total bought and amount owed
GET    /api/summary           ?date=&lang= plain-text summary for WhatsApp
GET    /api/settings          PUT /api/settings  site name
```

## Known limits

- Without a key, voice needs Chrome. Other browsers can type.
- Attendance is counted per trade ("5 mason"), not per person, so a worker's "days present" means the days their trade was on site.
- Telugu without a key is best effort (basic words and numbers).
- One site per install.

## Next steps

- Per-worker attendance, daily wage rates, and what each worker is owed after advances and wages.
- Several sites under one owner, each with its own munshi.
- Offline-first: save on the phone with no signal, sync later.
- Photo of the bill attached to a material entry.
- An automatic daily WhatsApp summary to the owner, and alerts for unusual spending.
- Tuning with real Sarvam speech in noisy site conditions, and more Telugu.

## Built with

Built using **Wispr Flow** for voice dictation.
