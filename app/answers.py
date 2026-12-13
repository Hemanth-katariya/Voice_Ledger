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
    "hi": {"today": "Aaj", "yesterday": "Kal", "week": "Is hafte"},
    "en": {"today": "today", "yesterday": "yesterday", "week": "this week"},
    "te": {"today": "ఈరోజు", "yesterday": "నిన్న", "week": "ఈ వారం"},
}
DATE_FORMAT = {"hi": "{d} {m} ko", "en": "on {d} {m}", "te": "{d} {m} న"}
DAY_COUNT_FORMAT = {"hi": "{d} {m} ko {n}", "en": "{n} on {d} {m}", "te": "{d} {m} న {n}"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ALL_TIME = {"hi": "ab tak", "en": "so far", "te": "ఇప్పటివరకు"}

# What a spending question was about, in words to read aloud
WHAT = {
    "hi": {"advance": "advance", "wage": "mazdoori", "material": "material", "transport": "transport",
           "food": "khana-chai", "tools": "tools", "other": "baaki kharcha"},
    "en": {"advance": "advances", "wage": "wages", "material": "material", "transport": "transport",
           "food": "food and tea", "tools": "tools", "other": "other expenses"},
    "te": {"advance": "అడ్వాన్స్", "wage": "కూలి", "material": "మెటీరియల్", "transport": "రవాణా",
           "food": "భోజనం, టీ", "tools": "పనిముట్లు", "other": "ఇతర ఖర్చులు"},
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
    # A week: worker-days, so 15 on Monday and 5 on Tuesday is 20 (the same person counts each day)
    "att_week": {
        "hi": "{Day} kul {n} haaziri lagi: {days}.",
        "en": "{n} worker-days {day}: {days}.",
        "te": "{Day} మొత్తం {n} హాజర్లు: {days}.",
    },
    "att_trades": {
        "hi": " Kaam ke hisaab se: {list}.",
        "en": " By trade: {list}.",
        "te": " పని ప్రకారం: {list}.",
    },
    "att_none": {
        "hi": "{Day} ki haazri abhi nahi likhi gayi.",
        "en": "No attendance recorded {day}.",
        "te": "{Day} హాజరు ఇంకా నమోదు కాలేదు.",
    },
    "item": {
        "hi": "{what} pe {when} kul {n} rupaye kharch hue, {k} baar.",
        "en": "{what}: {n} rupees spent {when}, {k} times.",
        "te": "{what} పై {when} మొత్తం {n} రూపాయలు ఖర్చు అయింది, {k} సార్లు.",
    },
    "item_none": {
        "hi": "{what} pe {when} koi kharcha nahi likha gaya.",
        "en": "Nothing spent on {what} {when}.",
        "te": "{what} పై {when} ఖర్చు ఏమీ నమోదు కాలేదు.",
    },
    "top": {
        "hi": "{Day} sabse zyada kharcha {what} pe hua: {n} rupaye.",
        "en": "The biggest spending {day} was {what}: {n} rupees.",
        "te": "{Day} అత్యధికంగా {what} పై {n} రూపాయలు ఖర్చు అయింది.",
    },
    "account": {
        "hi": "{name}: advance {adv} rupaye, mazdoori {wages} rupaye, {days} din hazir.",
        "en": "{name}: advance {adv} rupees, wages {wages} rupees, present {days} days.",
        "te": "{name}: అడ్వాన్స్ {adv} రూపాయలు, కూలి {wages} రూపాయలు, {days} రోజులు హాజరు.",
    },
    "settle": {
        "hi": "{name}: {days} din x {rate} = {earned} rupaye. Advance {adv}, mazdoori {wages}. ",
        "en": "{name}: {days} days x {rate} = {earned} rupees. Advance {adv}, wages {wages}. ",
        "te": "{name}: {days} రోజులు x {rate} = {earned} రూపాయలు. అడ్వాన్స్ {adv}, కూలి {wages}. ",
    },
    "settle_due": {
        "hi": "Abhi dena baaki: {n} rupaye.",
        "en": "Still to pay: {n} rupees.",
        "te": "ఇంకా ఇవ్వాల్సింది: {n} రూపాయలు.",
    },
    "settle_over": {
        "hi": "{n} rupaye zyada de diye gaye hain.",
        "en": "{n} rupees more has been paid than earned.",
        "te": "{n} రూపాయలు ఎక్కువ ఇచ్చారు.",
    },
    "settle_even": {
        "hi": "Hisaab barabar hai.",
        "en": "The account is settled.",
        "te": "లెక్క సరిపోయింది.",
    },
    "account_norate": {
        "hi": "{name}: {days} din kaam kiya, advance {adv} rupaye, mazdoori {wages} rupaye. Dihadi abhi set nahi hai.",
        "en": "{name}: worked {days} days, advance {adv} rupees, wages {wages} rupees. The daily rate is not set yet.",
        "te": "{name}: {days} రోజులు పని చేశారు, అడ్వాన్స్ {adv} రూపాయలు, కూలి {wages} రూపాయలు. రోజు కూలి ఇంకా సెట్ చేయలేదు.",
    },
    "att_names": {
        "hi": " Naam: {names}.",
        "en": " Marked present: {names}.",
        "te": " పేర్లు: {names}.",
    },
    "bad_date": {
        "hi": "Woh tarikh samajh nahi aayi.",
        "en": "I could not work out that date.",
        "te": "ఆ తేదీ అర్థం కాలేదు.",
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


def _period(question: dict, lang: str, today: str, text: str):
    """Which days a question is about: (name, first day, last day, words), as ISO dates.
    name is today, yesterday, week, date, all (nothing said) or bad_date."""
    t = datetime.date.fromisoformat(today)
    key = question.get("day")
    if not key and mentions_yesterday(text):
        key = "yesterday"
    if key == "yesterday":
        d = t - datetime.timedelta(days=1)
        return "yesterday", d.isoformat(), d.isoformat(), _day_words(lang, "yesterday")
    if key == "week":
        return "week", (t - datetime.timedelta(days=6)).isoformat(), today, _day_words(lang, "week")
    if key == "date":
        d = _day_of_month(t, question.get("date_day"))
        if not d:
            return "bad_date", None, None, {}
        label = DATE_FORMAT[lang].format(d=d.day, m=MONTHS[d.month - 1])
        return "date", d.isoformat(), d.isoformat(), {"Day": label[:1].upper() + label[1:], "day": label}
    which = "today" if key == "today" else "all"
    return which, today, today, _day_words(lang, "today")


def _day_of_month(today: datetime.date, day) -> datetime.date | None:
    """"12 tarikh": the 12th of this month, or of last month if that is still ahead."""
    try:
        day = int(day)
        if day <= today.day:
            return datetime.date(today.year, today.month, day)
        first = today.replace(day=1) - datetime.timedelta(days=1)
        return datetime.date(first.year, first.month, day)
    except (TypeError, ValueError):
        return None


def _days(n) -> str:
    """Days worked, read aloud: 2 or 1.5."""
    n = float(n or 0)
    return str(int(n)) if n == int(n) else str(round(n, 1))


def _find(name, records):
    return match_name(name, records) if name else None


def answer(conn: sqlite3.Connection, question: dict, lang: str, today: str, text: str = "") -> dict:
    """Return {"topic", "answer_text", "data"} for a parsed question."""
    lang = lang if lang in LANGS else "hi"
    topic = question.get("topic") or "help"
    name = question.get("name")
    which, start, end, dw = _period(question, lang, today, text)
    if which == "bad_date":
        return _out(topic, _say("bad_date", lang))
    # Single-day answers use `day`. Attendance has its own week answer below; cash in hand
    # is a running balance, so a week means today for it.
    day = end if which != "week" else today

    if topic == "spend_item":
        what_key = question.get("item") or question.get("type") or question.get("category") or "other"
        what = WHAT[lang].get(what_key, what_key)
        span = (None, None) if which == "all" else (start, end)
        res = reports.spend_on(conn, *span, item=question.get("item"), kind=question.get("type"),
                               category=question.get("category"))
        when = ALL_TIME[lang] if which == "all" else dw["day"]
        if not res["total"]:
            return _out(topic, _say("item_none", lang, what=what, when=when), what=what_key, total=0)
        return _out(topic, _say("item", lang, what=what, when=when, n=inr(res["total"]), k=res["times"]),
                    what=what_key, total=res["total"], times=res["times"])

    if topic == "top_spend":
        if which == "all":                      # no period said: this week
            which, start, end, dw = _period({"day": "week"}, lang, today, "")
        ranking = reports.spend_ranking(conn, start, end)
        if not ranking:
            return _out(topic, _say("spend_none", lang, **dw), ranking=[])
        top = ranking[0]
        what = WHAT[lang].get(top["what"], top["what"])
        return _out(topic, _say("top", lang, what=what, n=inr(top["total"]), **dw),
                    what=top["what"], total=top["total"], ranking=ranking[:5])

    if topic == "worker_account":
        match = _find(name, _people(conn, "workers"))
        if not match:
            return _out(topic, _say("no_worker", lang, name=name or ""), name=name, found=False)
        row = next(r for r in reports.worker_advances(conn, today) if r["id"] == match["id"])
        data = dict(name=row["name"], found=True, advance=row["total"], wages=row["wages"],
                    days_present=row["days_present"], days_worked=row["days_worked"],
                    daily_rate=row["daily_rate"], earned=row["earned"], due=row["due"])
        days = _days(row["days_worked"])
        if row["daily_rate"]:
            text_out = _say("settle", lang, name=row["name"], days=days, rate=inr(row["daily_rate"]),
                            earned=inr(row["earned"]), adv=inr(row["total"]), wages=inr(row["wages"]))
            due = row["due"]
            text_out += (_say("settle_due", lang, n=inr(due)) if due > 0
                         else _say("settle_over", lang, n=inr(-due)) if due < 0
                         else _say("settle_even", lang))
            return _out(topic, text_out, **data)
        if row["days_marked"]:
            return _out(topic, _say("account_norate", lang, name=row["name"], days=days,
                                    adv=inr(row["total"]), wages=inr(row["wages"])), **data)
        return _out(topic, _say("account", lang, name=row["name"], adv=inr(row["total"]),
                                wages=inr(row["wages"]), days=row["days_present"]), **data)

    if topic == "spend_today":
        parts = reports.spend_by_type(conn, start, end)
        total = sum(parts.values())
        if not total:
            return _out(topic, _say("spend_none", lang, **dw), date=end, start=start, total=0, by_type=parts)
        pieces = [T["spend_parts"][lang][k].format(n=inr(parts[k]))
                  for k in ("material", "wage", "advance", "expense") if parts[k]]
        text_out = _say("spend", lang, total=inr(total), **dw)
        if len(pieces) > 1:
            text_out += " " + _cap(", ".join(pieces)) + "."
        return _out(topic, text_out, date=end, start=start, total=total, by_type=parts)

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

    if topic == "attendance_today" and which == "week":
        trades = reports.attendance_by_trade(conn, start, end)
        per_day = reports.attendance_by_day(conn, start, end)
        total = sum(d["count"] for d in per_day)
        if not total:
            return _out(topic, _say("att_none", lang, **dw), start=start, end=end, total=0,
                        by_trade=[], by_day=[])
        days = ", ".join(DAY_COUNT_FORMAT[lang].format(
            d=int(d["date"][8:]), m=MONTHS[int(d["date"][5:7]) - 1], n=d["count"]) for d in per_day)
        text_out = _say("att_week", lang, n=total, days=days, **dw)
        if len(trades) > 1:
            text_out += _say("att_trades", lang, list=", ".join(f"{t['count']} {t['trade']}" for t in trades))
        return _out(topic, text_out, start=start, end=end, total=total, by_trade=trades, by_day=per_day)

    if topic == "attendance_today":
        trades = reports.attendance_by_trade(conn, day)
        total = sum(t["count"] for t in trades)
        if not total:
            return _out(topic, _say("att_none", lang, **dw), date=day, total=0, by_trade=[])
        listing = ", ".join(f"{t['count']} {t['trade']}" for t in trades)
        text_out = _say("att", lang, n=total, list=listing, **dw)
        names = [r["name"] for r in conn.execute(
            "SELECT w.name FROM worker_attendance a JOIN workers w ON w.id = a.worker_id "
            "WHERE a.date = ? ORDER BY w.name", (day,))]
        if names and question.get("names"):
            text_out += _say("att_names", lang, names=", ".join(names))
        return _out(topic, text_out, date=day, total=total, by_trade=trades, names=names)

    return _out("help", _say("help", lang))


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _out(topic: str, text: str, **data) -> dict:
    return {"topic": topic, "answer_text": text, "data": json.loads(json.dumps(data))}
