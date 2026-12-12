"""Short spoken answers to questions, in Hindi (Roman script), Telugu and English.

answer() looks up the numbers and fills a template in the question's language.
Answers are written to be read aloud: one or two short sentences, plain numbers.
"""

import datetime
import json
import sqlite3

from . import lexicon as L
from . import reports
from .names import match_name
from .parser import tokenize

LANGS = ("hi", "te", "en")


def inr(n) -> str:
    """Indian digit grouping: 150000 -> '1,50,000'."""
    n = int(round(n or 0))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return ("-" if n < 0 else "") + s


DAY = {
    "hi": {"today": "Aaj", "yesterday": "Kal"},
    "en": {"today": "today", "yesterday": "yesterday"},
    "te": {"today": "ఈరోజు", "yesterday": "నిన్న"},
}

T = {
    "spend": {
        "hi": "{Day} kul {total} rupaye kharch hue.",
        "en": "Spending {day}: {total} rupees in total.",
        "te": "{Day} మొత్తం {total} రూపాయలు ఖర్చు అయింది.",
    },
    "spend_parts": {
        "hi": {"material": "material {n}", "wage": "mazdoori {n}", "advance": "advance {n}",
               "expense": "baaki kharcha {n}"},
        "en": {"material": "material {n}", "wage": "wages {n}", "advance": "advances {n}",
               "expense": "other expenses {n}"},
        "te": {"material": "మెటీరియల్ {n}", "wage": "కూలి {n}", "advance": "అడ్వాన్స్ {n}",
               "expense": "ఇతర ఖర్చులు {n}"},
    },
    "spend_none": {
        "hi": "{Day} koi kharcha nahi likha gaya.",
        "en": "No spending recorded {day}.",
        "te": "{Day} ఖర్చు ఏమీ నమోదు కాలేదు.",
    },
    "cash": {
        "hi": "Abhi haath mein {n} rupaye cash hai.",
        "en": "You have {n} rupees cash in hand.",
        "te": "ఇప్పుడు చేతిలో {n} రూపాయలు క్యాష్ ఉంది.",
    },
    "cash_short": {
        "hi": "Cash {n} rupaye kam hai. Jitna cash mila, usse zyada kharch hua.",
        "en": "Cash is short by {n} rupees. More was paid in cash than received.",
        "te": "క్యాష్ {n} రూపాయలు తక్కువగా ఉంది. వచ్చిన దానికంటే ఎక్కువ ఖర్చు అయింది.",
    },
    "adv": {
        "hi": "{name} ko ab tak kul {n} rupaye advance diya, {k} baar.",
        "en": "{name} has been given {n} rupees advance in total, {times}.",
        "te": "{name}కి ఇప్పటివరకు మొత్తం {n} రూపాయలు అడ్వాన్స్ ఇచ్చారు, {k} సార్లు.",
    },
    "adv_today": {
        "hi": " Aaj {n} rupaye.",
        "en": " Today {n}.",
        "te": " ఈరోజు {n}.",
    },
    "adv_wages": {
        "hi": " Mazdoori {n} rupaye di.",
        "en": " Wages paid: {n} rupees.",
        "te": " కూలి {n} రూపాయలు ఇచ్చారు.",
    },
    "adv_none": {
        "hi": "{name} ko abhi tak koi advance nahi diya.",
        "en": "{name} has not been given any advance yet.",
        "te": "{name}కి ఇంకా అడ్వాన్స్ ఇవ్వలేదు.",
    },
    "adv_all": {
        "hi": "Ab tak kul advance {n} rupaye: {list}.",
        "en": "Advances so far: {n} rupees in total. {list}.",
        "te": "ఇప్పటివరకు మొత్తం అడ్వాన్స్ {n} రూపాయలు: {list}.",
    },
    "adv_all_none": {
        "hi": "Abhi tak kisi ko advance nahi diya.",
        "en": "No advances have been given yet.",
        "te": "ఇంకా ఎవరికీ అడ్వాన్స్ ఇవ్వలేదు.",
    },
    "no_worker": {
        "hi": "{name} naam ka koi worker nahi mila.",
        "en": "No worker called {name} was found.",
        "te": "{name} అనే వర్కర్ దొరకలేదు.",
    },
    "due": {
        "hi": "{name} ka {n} rupaye udhaar baaki hai.",
        "en": "You owe {name} {n} rupees.",
        "te": "{name}కి {n} రూపాయలు బాకీ ఉంది.",
    },
    "due_none": {
        "hi": "{name} ka koi udhaar baaki nahi hai.",
        "en": "Nothing is owed to {name}.",
        "te": "{name}కి బాకీ ఏమీ లేదు.",
    },
    "due_all": {
        "hi": "Sab dukaanon ka kul {n} rupaye udhaar baaki hai: {list}.",
        "en": "You owe {n} rupees in total: {list}.",
        "te": "అన్ని షాపులకు మొత్తం {n} రూపాయలు బాకీ ఉంది: {list}.",
    },
    "due_all_none": {
        "hi": "Kisi dukaan ka udhaar baaki nahi hai.",
        "en": "Nothing is owed to any shop.",
        "te": "ఏ షాపుకూ బాకీ లేదు.",
    },
    "no_vendor": {
        "hi": "{name} naam ki koi dukaan nahi mili.",
        "en": "No shop called {name} was found.",
        "te": "{name} అనే షాప్ దొరకలేదు.",
    },
    "att": {
        "hi": "{Day} {n} log aaye: {list}.",
        "en": "{n} workers came {day}: {list}.",
        "te": "{Day} {n} మంది వచ్చారు: {list}.",
    },
    "att_none": {
        "hi": "{Day} ki haazri abhi nahi likhi gayi.",
        "en": "No attendance recorded {day}.",
        "te": "{Day} హాజరు ఇంకా నమోదు కాలేదు.",
    },
    "help": {
        "hi": "Aap pooch sakte hain: aaj kitna kharcha hua, cash kitna bacha hai, "
              "Ramesh ko kitna advance diya, Balaji ka kitna baaki hai, aaj kitne log aaye.",
        "en": "You can ask: how much did we spend today, how much cash is left, "
              "how much advance for Ramesh, how much do we owe Balaji, how many workers came today.",
        "te": "మీరు అడగవచ్చు: ఈరోజు ఎంత ఖర్చు అయింది, క్యాష్ ఎంత ఉంది, "
              "రమేష్ కి ఎంత అడ్వాన్స్ ఇచ్చాము, ఈరోజు ఎంత మంది వచ్చారు.",
    },
}


def _say(key: str, lang: str, **values) -> str:
    return T[key][lang].format(**values)


def _day_words(lang: str, which: str) -> dict:
    word = DAY[lang][which]
    return {"Day": word[:1].upper() + word[1:], "day": word}


def mentions_yesterday(text: str) -> bool:
    return any(t.key in L.YESTERDAY for t in tokenize(text or ""))


def _people(conn: sqlite3.Connection, table: str) -> list[dict]:
    return [dict(r) for r in conn.execute(f"SELECT id, name, aliases FROM {table}")]


def _find(name, records):
    return match_name(name, records) if name else None


def answer(conn: sqlite3.Connection, question: dict, lang: str, today: str, text: str = "") -> dict:
    """Return {"topic", "answer_text", "data"} for a parsed question."""
    lang = lang if lang in LANGS else "hi"
    topic = question.get("topic") or "help"
    name = question.get("name")
    which = "yesterday" if question.get("day") == "yesterday" or mentions_yesterday(text) else "today"
    day = today if which == "today" else (
        datetime.date.fromisoformat(today) - datetime.timedelta(days=1)).isoformat()
    dw = _day_words(lang, which)

    if topic == "spend_today":
        parts = reports.spend_by_type(conn, day)
        total = sum(parts.values())
        if not total:
            return _out(topic, _say("spend_none", lang, **dw), date=day, total=0, by_type=parts)
        pieces = [T["spend_parts"][lang][k].format(n=inr(parts[k]))
                  for k in ("material", "wage", "advance", "expense") if parts[k]]
        text_out = _say("spend", lang, total=inr(total), **dw)
        if len(pieces) > 1:
            text_out += " " + _cap(", ".join(pieces)) + "."
        return _out(topic, text_out, date=day, total=total, by_type=parts)

    if topic == "cash_in_hand":
        n = reports.cash_in_hand(conn, today)
        key = "cash" if n >= 0 else "cash_short"
        return _out(topic, _say(key, lang, n=inr(abs(n))), cash_in_hand=n)

    if topic == "worker_advance":
        rows = reports.worker_advances(conn, today)
        if not name:
            given = [r for r in rows if r["total"]]
            if not given:
                return _out(topic, _say("adv_all_none", lang), workers=[])
            listing = ", ".join(f"{r['name']} {inr(r['total'])}" for r in given[:6])
            total = sum(r["total"] for r in given)
            return _out(topic, _say("adv_all", lang, n=inr(total), list=listing), total=total, workers=given)
        match = _find(name, _people(conn, "workers"))
        if not match:
            return _out(topic, _say("no_worker", lang, name=name), name=name, found=False)
        row = next(r for r in rows if r["id"] == match["id"])
        wages = _say("adv_wages", lang, n=inr(row["wages"])) if row["wages"] else ""
        if not row["total"]:
            return _out(topic, _say("adv_none", lang, name=row["name"]) + wages,
                        name=row["name"], found=True, total=0, wages=row["wages"])
        times = "once" if row["times"] == 1 else f"{row['times']} times"
        text_out = _say("adv", lang, name=row["name"], n=inr(row["total"]), k=row["times"], times=times)
        if row["today"]:
            text_out += _say("adv_today", lang, n=inr(row["today"]))
        return _out(topic, text_out + wages, name=row["name"], found=True, total=row["total"],
                    times=row["times"], today=row["today"], last_date=row["last_date"],
                    wages=row["wages"])

    if topic == "vendor_due":
        rows = reports.vendor_dues(conn)
        if not name:
            owing = [r for r in rows if r["owed"] > 0]
            if not owing:
                return _out(topic, _say("due_all_none", lang), vendors=[])
            total = sum(r["owed"] for r in owing)
            listing = ", ".join(f"{r['name']} {inr(r['owed'])}" for r in owing[:6])
            return _out(topic, _say("due_all", lang, n=inr(total), list=listing), total=total, vendors=owing)
        match = _find(name, _people(conn, "vendors"))
        if not match:
            return _out(topic, _say("no_vendor", lang, name=name), name=name, found=False)
        row = next(r for r in rows if r["id"] == match["id"])
        key = "due" if row["owed"] > 0 else "due_none"
        return _out(topic, _say(key, lang, name=row["name"], n=inr(row["owed"])),
                    name=row["name"], found=True, owed=row["owed"], bought=row["bought"],
                    paid=row["paid"])

    if topic == "attendance_today":
        trades = reports.attendance_by_trade(conn, day)
        total = sum(t["count"] for t in trades)
        if not total:
            return _out(topic, _say("att_none", lang, **dw), date=day, total=0, by_trade=[])
        listing = ", ".join(f"{t['count']} {t['trade']}" for t in trades)
        return _out(topic, _say("att", lang, n=total, list=listing, **dw), date=day, total=total, by_trade=trades)

    return _out("help", _say("help", lang))


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _out(topic: str, text: str, **data) -> dict:
    return {"topic": topic, "answer_text": text, "data": json.loads(json.dumps(data))}
