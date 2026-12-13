"""AI services (only used when keys are set).

- transcribe(): Sarvam speech to text (saaras), automatic language detection.
- smart_parse(): sentence -> entries. Sarvam chat first, then Gemini, then the
  rule parser. Any error, timeout or bad JSON moves on to the next one.

Whatever an AI returns goes through to_result(), which applies the same checks
the rule parser and the save path use. Keys are sent in headers only, never in
URLs, logs or error messages.
"""

import json
import math
import logging
import re

import httpx

from . import config
from . import lexicon as L
from .entries import CATEGORIES, MAX_AMOUNT, PAYMENTS, PERSON_TYPES, TYPES, missing_fields
from .names import clean_name, exact_match, match_name
from .parser import (
    EXTRA_QUESTION_TOPICS, apply_item_aliases, detect_language, find_numbers, parse, party_kind, purpose_said, tokenize,
)

log = logging.getLogger("voice_ledger.ai")

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_CHAT_URL = "https://api.sarvam.ai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

QUESTION_TOPICS = ("spend_today", "cash_in_hand", "worker_advance", "vendor_due", "attendance_today", "help")
LANGS = ("hi", "te", "en")
MAX_ENTRIES = 5
LABELS = {"sarvam": "Sarvam AI", "gemini": "Gemini"}


class AIError(Exception):
    """A short, user-safe reason an AI call failed (never contains a key)."""


def make_client(timeout: float) -> httpx.Client:
    """One place to build HTTP clients, so tests can swap in a fake transport."""
    return httpx.Client(timeout=timeout)


# ---------------------------------------------------------------- shared prompt

SYSTEM_PROMPT = """You turn one sentence from a construction site supervisor in India into ledger entries.
The sentence may be Hindi, Telugu, English or a mix, in Roman, Devanagari or Telugu script.

Reply with ONE JSON object and nothing else, in exactly this shape:
{
  "kind": "entries" or "question",
  "language": "hi" or "te" or "en",
  "entries": [
    {
      "type": "advance" | "wage" | "material" | "expense" | "shop_payment" | "cash_in" | "attendance",
      "amount": whole rupees as a number, or null,
      "person": worker name or null,
      "vendor": shop name or null,
      "item": short English item name or null,
      "quantity": number or null,
      "unit": "bag" | "trolley" | "truck" | "tractor" | "kg" | "ton" | "piece" or null,
      "category": "transport" | "tools" | "food" | "other" or null,
      "payment": "cash" | "upi" | "credit",
      "attendance": [{"trade": "mason", "count": 5}] or null,
      "note": short note or null
    }
  ],
  "question": null or {"topic": "spend_today" | "cash_in_hand" | "worker_advance" | "vendor_due" | "attendance_today" | "help",
                       "name": name or null, "day": "today" or "yesterday"}
}

Rules:
- NEVER invent values. Anything not said is null. If no amount is said, amount is null.
- advance: money given to a worker ahead of wages. person = the worker (the name before "ko" / "को" / "కి").
- wage: wages paid to a worker: mazdoori, majuri, dihadi, hafta, salary, tankhwah, మజదూరీ, కూలి, జీతం. person = the worker.
  If money is given to a worker and the sentence says neither advance nor wages, use "advance" (the app asks).
- shop_payment: money paid to a shop to clear udhaar, e.g. "Balaji ko 5000 diye", "Balaji ka udhaar chukaya".
  vendor = the shop. payment is "cash" or "upi", never "credit". Money given to a known shop is shop_payment, not advance.
- material: building material bought: cement, sand (ret, balu, रेत), brick (eent), stone chips (gitti), steel rod (sariya).
  vendor = the shop it came from (the words before "se" / "से"). Unknown shop = null.
- expense: other spending. tractor/auto/truck hire or bhada = transport; chai, khana, food = food; tools = tools; anything else = other.
- cash_in: money received at the site, e.g. "sir se 20000 cash mila". Put who gave it in note, like "From sir".
- attendance: how many workers of each trade came, e.g. "aaj 5 mason aur 8 helper aaye". amount and payment are null.
- A number next to a unit (bag, bori, trolley, kg, ton) is the quantity, not the amount.
- Hindi numbers: "pandrah sau" = 1500, "dhai hazaar" = 2500, "dedh hazaar" = 1500, "saade teen hazaar" = 3500, "sava sau" = 125.
- "10 bag cement 350 per bag" is a price each: amount is the total, 3500.
- Money NOT given ("nahi diya", "ఇవ్వలేదు") or still to be given ("dena hai", "will pay") is not an entry. Leave it out.
- If two people share one amount and it is not said who got how much, make one entry each with amount null.
- payment: UPI, GPay, PhonePe, online, cheque, NEFT, bank transfer = "upi"; udhaar, baaki, credit = "credit"; otherwise "cash".
- Two separate payments in one sentence are two entries, e.g. "Ramesh ko 500 aur Suresh ko 300 advance".
- Write names as spoken, in Roman letters if you can. If a name is one of the known names below, use that exact spelling.
- A question asking for a total (kitna, kitne, how much, ఎంత) is kind "question" with entries []:
  today's spending = spend_today, cash left = cash_in_hand, a worker's total advance = worker_advance,
  money owed to a shop = vendor_due, workers present today = attendance_today.
  "kal" / "कल" / "yesterday" / "నిన్న" in a question means day "yesterday". Any other question = "help".
"""


def _prompt(workers: list[dict], vendors: list[dict]) -> str:
    w = ", ".join(r["name"] for r in workers[:50]) or "none yet"
    v = ", ".join(r["name"] for r in vendors[:50]) or "none yet"
    return f"{SYSTEM_PROMPT}\nKnown workers: {w}\nKnown shops: {v}\n"


# ---------------------------------------------------------------- HTTP helpers

def _fail(service: str, response: httpx.Response) -> AIError:
    code = response.status_code
    if code in (401, 403):
        return AIError(f"{service} rejected the API key")
    if code == 402:
        return AIError(f"{service} has no credits left")
    if code == 429:
        return AIError(f"{service} is busy (rate limit)")
    if code == 404:
        return AIError(f"{service} model not found")
    if code >= 500:
        return AIError(f"{service} is having problems ({code})")
    detail = ""
    try:
        body = response.json()
        err = body.get("error") if isinstance(body, dict) else None
        detail = (err.get("message") if isinstance(err, dict) else None) or body.get("detail") or ""
    except Exception:
        pass
    detail = str(detail)[:160]
    return AIError(f"{service} could not use that ({code})" + (f": {detail}" if detail else ""))


def _post(service: str, url: str, timeout: float, **kwargs) -> httpx.Response:
    try:
        with make_client(timeout) as client:
            response = client.post(url, **kwargs)
    except httpx.TimeoutException:
        raise AIError(f"{service} took too long") from None
    except httpx.HTTPError:
        raise AIError(f"Could not reach {service}") from None
    if response.status_code != 200:
        raise _fail(service, response)
    return response


def _json_object(text: str, service: str) -> dict:
    """Parse a JSON object from model output, allowing ```json fences or stray text around it."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise AIError(f"{service} did not return JSON")
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        raise AIError(f"{service} returned broken JSON") from None
    if not isinstance(data, dict):
        raise AIError(f"{service} returned the wrong JSON shape")
    return data


# ---------------------------------------------------------------- speech to text

def transcribe(audio: bytes, filename: str | None, content_type: str | None) -> dict:
    """Sarvam speech to text with automatic language detection."""
    if not config.SARVAM_API_KEY:
        raise AIError("SARVAM_API_KEY not set")
    # The browser sends e.g. "audio/webm;codecs=opus"; Sarvam wants the plain type.
    mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    response = _post(
        "Sarvam speech", SARVAM_STT_URL, config.STT_TIMEOUT,
        headers={"api-subscription-key": config.SARVAM_API_KEY},
        files={"file": (filename or "speech.webm", audio, mime)},
        data={"model": config.SARVAM_STT_MODEL, "mode": "transcribe", "language_code": "unknown"},
    )
    try:
        body = response.json()
    except ValueError:
        raise AIError("Sarvam speech returned a bad reply") from None
    text = " ".join(str(body.get("transcript") or "").split())
    return {"text": text, "language": body.get("language_code") or None, "source": "sarvam"}


# ---------------------------------------------------------------- chat models

def _sarvam_chat(prompt: str, text: str) -> dict:
    response = _post(
        "Sarvam AI", SARVAM_CHAT_URL, config.AI_TIMEOUT,
        headers={"api-subscription-key": config.SARVAM_API_KEY},
        json={
            "model": config.SARVAM_CHAT_MODEL,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": text}],
            "temperature": 0.2,
            "max_tokens": 1024,
            "reasoning_effort": None,          # thinking off: faster, and the answer is JSON only
            "response_format": {"type": "json_object"},
        },
    )
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("Sarvam AI returned an empty reply") from None
    return _json_object(content, "Sarvam AI")


def _gemini(prompt: str, text: str) -> dict:
    response = _post(
        "Gemini", GEMINI_URL.format(model=config.GEMINI_MODEL), config.AI_TIMEOUT,
        headers={"x-goog-api-key": config.GEMINI_API_KEY},
        json={
            "systemInstruction": {"parts": [{"text": prompt}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2,
                "maxOutputTokens": 1024,
            },
        },
    )
    try:
        body = response.json()
        candidate = body["candidates"][0]
        parts = candidate["content"]["parts"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("Gemini returned an empty reply") from None
    if candidate.get("finishReason") not in (None, "STOP"):
        raise AIError(f"Gemini stopped early ({candidate.get('finishReason')})")
    content = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
    return _json_object(content, "Gemini")


# ---------------------------------------------------------------- checking AI output

def _num(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        n = float(str(value).replace(",", "").replace("₹", "").strip())
    except ValueError:
        return None
    return n if math.isfinite(n) and n > 0 else None


def _str(value, limit: int = 80) -> str | None:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return None
    s = " ".join(str(value).split())
    return s[:limit] or None


def _known(name: str | None, records: list[dict]) -> str | None:
    name = clean_name(name) if name else None
    if not name:
        return None
    match = match_name(name, records)
    return match["name"] if match else name


def _clean_ai_entry(raw: dict, said_numbers: bool, workers, vendors, said_purpose: bool = True) -> dict:
    entry_type = raw.get("type") if raw.get("type") in TYPES else "expense"
    if entry_type in PERSON_TYPES and party_kind(_str(raw.get("person")), workers, vendors) == "vendor":
        # The model called a shop a worker ("Balaji ko 5000 diye"): it is a shop payment.
        raw = {**raw, "type": "shop_payment", "vendor": raw.get("vendor") or raw.get("person")}
        entry_type = "shop_payment"
    e = {
        "type": entry_type, "amount": None, "person": None, "vendor": None, "item": None,
        "quantity": None, "unit": None, "category": None, "payment": None,
        "attendance": None, "note": None, "missing": [],
    }
    if entry_type == "attendance":
        rows = []
        for row in raw.get("attendance") or []:
            if not isinstance(row, dict):
                continue
            trade, count = _str(row.get("trade"), 40), _num(row.get("count"))
            if trade and count and said_numbers and count <= 10_000:
                rows.append({"trade": trade.lower(), "count": int(round(count))})
        e["attendance"] = rows
        e["missing"] = missing_fields(e)
        return e

    # Never trust a number the speaker did not say.
    amount = _num(raw.get("amount")) if said_numbers else None
    e["amount"] = int(round(amount)) if amount and amount <= MAX_AMOUNT else None
    e["payment"] = raw.get("payment") if raw.get("payment") in PAYMENTS else "cash"
    if entry_type in ("wage", "shop_payment") and e["payment"] == "credit":
        e["payment"] = "cash"                 # "udhaar chukaya" pays udhaar off
    e["note"] = _str(raw.get("note"), 200)
    if entry_type in PERSON_TYPES:
        e["person"] = _known(_str(raw.get("person")), workers)
    if entry_type in ("material", "shop_payment"):
        e["vendor"] = _known(_str(raw.get("vendor")), vendors)
    if entry_type in ("material", "expense"):
        e["item"] = (_str(raw.get("item")) or "").lower() or None
    if entry_type == "material":
        qty = _num(raw.get("quantity")) if said_numbers else None
        e["quantity"] = int(qty) if qty and qty == int(qty) else qty
        e["unit"] = (_str(raw.get("unit"), 20) or "").lower() or None
    if entry_type == "expense":
        e["category"] = raw.get("category") if raw.get("category") in CATEGORIES else "other"
    e["missing"] = missing_fields(e)
    if entry_type in PERSON_TYPES and not said_purpose:
        e["missing"].append("type")           # advance or wages was not said: ask, do not guess
    return e


def to_result(data: dict, text: str, language: str | None, workers, vendors, source: str) -> dict:
    """Turn AI JSON into the /api/parse shape, with the same checks as the rule parser."""
    label = LABELS.get(source, source)
    tokens = tokenize(text)
    lang = data.get("language") if data.get("language") in LANGS else detect_language(text, tokens, language)
    said_numbers = bool(find_numbers(tokens, lang))
    base = {"kind": "entries", "language": lang, "entries": [], "question": None, "command": None,
            "source": source}

    if data.get("kind") == "question":
        q = data.get("question") if isinstance(data.get("question"), dict) else {}
        topic = q.get("topic")
        if topic not in QUESTION_TOPICS:
            raise AIError(f"{label} gave an unknown question type")
        name = _str(q.get("name"))
        if topic == "worker_advance":
            name = _known(name, workers)
        elif topic == "vendor_due":
            name = _known(name, vendors)
        else:
            name = None
        question = {"topic": topic, "name": name}
        if q.get("day") == "yesterday" or any(t.key in L.YESTERDAY for t in tokens):
            question["day"] = "yesterday"
        return {**base, "kind": "question", "question": question}

    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        raise AIError(f"{label} returned no entries")
    said_purpose = purpose_said(tokens)
    entries = [
        _clean_ai_entry(r, said_numbers, workers, vendors, said_purpose)
        for r in raw_entries[:MAX_ENTRIES] if isinstance(r, dict)
    ]
    entries = [e for e in entries if e["type"] != "attendance" or e["attendance"]] or entries[:1]
    if not entries:
        raise AIError(f"{label} returned no entries")
    return {**base, "entries": entries}


# ---------------------------------------------------------------- the fallback chain

PROVIDERS = (
    ("sarvam", "SARVAM_API_KEY", _sarvam_chat),
    ("gemini", "GEMINI_API_KEY", _gemini),
)


def _unless_unclear(result: dict, text: str, language, workers, vendors) -> dict:
    """An AI model tends to make an empty card out of "hello". If it found no amount and
    the rules also see nothing to record, say "did not understand" instead."""
    if result["kind"] == "entries" and not any(e.get("amount") or e.get("attendance")
                                                for e in result["entries"]):
        rules = parse(text, language, workers=workers, vendors=vendors)
        if rules["kind"] == "unclear":
            return {**rules, "source": result["source"]}
    return result


def _gave_up(result: dict) -> bool:
    """Did this parse find nothing to record or answer?"""
    if result["kind"] == "unclear":
        return True
    return result["kind"] == "question" and (result.get("question") or {}).get("topic") == "help"


def rules_sure(result: dict, workers: list[dict], vendors: list[dict]) -> bool:
    """Is the rule parser's answer complete enough to use without asking an AI?
    Every entry has its amount and nothing missing, any name is someone already saved,
    and the type came from a word that was said (not the "other expense" fallback)."""
    if result["kind"] == "question":
        return (result.get("question") or {}).get("topic") not in (None, "help")
    if result["kind"] != "entries" or not result["entries"] or result.get("unsure"):
        return False
    for e in result["entries"]:
        if e.get("missing"):
            return False
        if e["type"] == "attendance":
            if not e.get("attendance"):
                return False
            continue
        if not e.get("amount"):
            return False
        if e["type"] == "expense" and e.get("category") in (None, "other") and not e.get("item"):
            return False
        if e.get("person") and not exact_match(e["person"], workers):
            return False
        if e.get("vendor") and not exact_match(e["vendor"], vendors):
            return False
    return True


def _cross_check(result: dict, rules: dict) -> dict:
    """The AI and the rules read the same sentence on their own. For one money entry, if they
    heard different amounts, trust neither: leave it empty and let the app ask."""
    if not (result["kind"] == rules["kind"] == "entries" and len(result["entries"]) == len(rules["entries"]) == 1):
        return result
    ai, ours = result["entries"][0], rules["entries"][0]
    if "attendance" in (ai["type"], ours["type"]):
        return result
    if ours.get("calc"):                          # "10 bag, 350 each": the sum is ours, not a guess
        ai.update({k: ours[k] for k in ("amount", "quantity", "unit", "calc")})
        ai["missing"] = [m for m in ai["missing"] if m != "amount"]
    elif ai["amount"] and ours["amount"] and ai["amount"] != ours["amount"]:
        ai["amount"] = None
        ai["missing"] = ["amount"] + [m for m in ai["missing"] if m != "amount"]
    if ours["payment"] == "upi" and ai["payment"] == "cash":
        ai["payment"] = "upi"                     # "cheque", "bank transfer": not from the cash box
    return result


def smart_parse(text: str, language: str | None, workers: list[dict], vendors: list[dict],
                item_aliases: dict | None = None, allow_ai=None) -> dict:
    """What /api/parse returns. See _smart_parse; this drops the notes the parts leave each other."""
    result = _smart_parse(text, language, workers, vendors, item_aliases, allow_ai)
    return {k: v for k, v in result.items() if k not in ("unsure", "final")}


def _smart_parse(text: str, language: str | None, workers: list[dict], vendors: list[dict],
                item_aliases: dict | None = None, allow_ai=None) -> dict:
    """Rules when they are sure, else Sarvam -> Gemini -> rules.
    allow_ai: asked once, just before the first AI call; False (usage limit) means rules only.
    Adds 'ai_note' when an AI was tried and failed."""
    problems: list[str] = []
    prompt = None
    text = apply_item_aliases(text, item_aliases)
    rules = parse(text, language, workers=workers, vendors=vendors)
    if rules["kind"] == "command":
        return rules          # "last entry delete karo": the rules know these, no need to ask an AI
    if rules.get("reason") in ("not_done", "left", "short") or rules.get("final"):
        return rules          # "500 nahi diya": nothing to save. "500 ya 600": only the speaker knows
    q = rules.get("question") or {}
    if rules["kind"] == "question" and (q.get("topic") in EXTRA_QUESTION_TOPICS
                                        or q.get("day") in ("week", "date", "today")):
        return rules          # "is hafte kitna", "Ramesh ka hisaab": the AI prompt does not know these
    if config.RULES_FIRST and rules_sure(rules, workers, vendors):
        return rules          # quicker, and no AI call: "Ramesh ko 500 advance diya"
    asked = False
    for source, key_name, call in PROVIDERS:
        if not getattr(config, key_name):
            continue
        if not asked:
            asked = True
            if allow_ai is not None and not allow_ai():
                rules["ai_note"] = "AI limit reached for now. Used basic rules."
                return rules
        prompt = prompt or _prompt(workers, vendors)
        try:
            result = to_result(call(prompt, text), text, language, workers, vendors, source)
            result = _unless_unclear(result, text, language, workers, vendors)
            if _gave_up(result) and not _gave_up(rules):
                # "Rameshco Pancho Dia" (Hindi heard by Chrome set to English): the AI gives up,
                # the rules know these spellings
                return {**rules, "source": "rules"}
            result = _cross_check(result, rules)
            if problems:
                result["ai_note"] = "; ".join(problems) + f". Used {LABELS[source]} instead."
            return result
        except AIError as err:
            log.warning("%s parse failed: %s", source, err)
            problems.append(str(err))
        except Exception:   # never let an AI problem break the app
            log.exception("%s parse crashed", source)
            problems.append(f"{LABELS[source]} failed")

    result = rules
    if problems:
        result["ai_note"] = "; ".join(problems) + ". Used basic rules."
    return result
