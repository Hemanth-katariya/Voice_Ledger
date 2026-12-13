"""Rule-based parser: one spoken sentence -> ledger entries or a question.

Works with no API key. Handles Roman Hindi, Devanagari Hindi, English and
basic Telugu. When something is unclear it lists the field in "missing"
instead of guessing. All keyword lists live in lexicon.py.
"""

import re
from dataclasses import dataclass

from . import lexicon as L
from .names import clean_name, exact_match, match_name

MAX_AMOUNT = 10_000_000   # 1 crore, the same limit entries.py enforces

ENTRY_TYPES = ("advance", "wage", "material", "expense", "shop_payment", "cash_in", "attendance")
QUESTION_TOPICS = ("spend_today", "cash_in_hand", "worker_advance", "vendor_due", "attendance_today")
# Asked by voice with rules only; the AI prompt does not know them
EXTRA_QUESTION_TOPICS = ("spend_item", "top_spend", "worker_account")

_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate("౦౧౨౩౪౫౬౭౮౯")})
_NUMBER_RE = re.compile(r"^\d+(\.\d+)?$")


@dataclass
class Token:
    raw: str   # as heard, for names
    key: str   # normalised, for keyword lookups


@dataclass
class Span:
    start: int
    end: int    # exclusive
    value: float


# ---------------------------------------------------------------- tokens

def _is_indic(s: str) -> bool:
    return any(0x0900 <= ord(c) <= 0x097F or 0x0C00 <= ord(c) <= 0x0C7F for c in s)


def _is_telugu(s: str) -> bool:
    return any(0x0C00 <= ord(c) <= 0x0C7F for c in s)


def tokenize(text: str) -> list[Token]:
    t = text.translate(_DIGIT_MAP)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)              # 1,200 / 1,00,000 -> plain digits
    t = t.replace("₹", " ₹ ")
    t = re.sub(r"(?<=\d)/-", " ", t)                  # 500/-
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)         # dots, except decimal points
    t = re.sub(r"(?<=\d)(?=[^\d\s.])", " ", t)        # 500rs -> 500 rs
    t = re.sub(r"(?<=[^\d\s.₹])(?=\d)", " ", t)       # rs500 -> rs 500
    t = re.sub(r"[,;:!?\"'“”‘’()\[\]{}।॥|/\\\-–—]+", " ", t)

    tokens = []
    for raw in t.split():
        key = L.norm(raw)
        # Telugu often joins the case ending to the name: రమేష్‌కు -> రమేష్ + కు
        if _is_telugu(key) and key not in L.ALL_KEYWORDS:
            for suffix in L.TE_SUFFIXES:
                if key.endswith(suffix) and len(key) > len(suffix) + 1:
                    stem = key[: -len(suffix)]
                    tokens.append(Token(raw=stem, key=stem))
                    raw, key = suffix, suffix
                    break
        tokens.append(Token(raw=raw, key=key))
    return _people_counts(_english_ear(tokens))


def _people_counts(tokens: list[Token]) -> list[Token]:
    """"ఇద్దరు వచ్చారు" -> "2 మంది వచ్చారు"; "ఇద్దరు హెల్పర్లు" -> "2 హెల్పర్లు"."""
    out: list[Token] = []
    for i, t in enumerate(tokens):
        if t.key not in L.PEOPLE_NUM:
            out.append(t)
            continue
        number = str(L.PEOPLE_NUM[t.key])
        out.append(Token(raw=number, key=number))
        nxt = tokens[i + 1].key if i + 1 < len(tokens) else None
        if not nxt or _find(nxt, L.TRADE_OF) is None:
            word = L.norm("మంది")
            out.append(Token(raw="మంది", key=word))
    return out


def _english_ear(tokens: list[Token]) -> list[Token]:
    """Undo what Chrome set to English does to spoken Hindi: "Rameshco Pancho Dia" ->
    "Ramesh ko paanch sau diya". Only Roman words change; names keep their spelling."""
    out: list[Token] = []
    for t in tokens:
        key = t.key
        if not key.isascii():
            out.append(t)
            continue
        if key in L.EAR_FIX:
            words = L.EAR_FIX[key].split()
            out.extend(Token(raw=w, key=w) for w in words)
            continue
        if (key in L.HUNDRED_AFTER_NUM and out
                and ((_NUMBER_RE.match(out[-1].key) and float(out[-1].key) < 100)
                     or out[-1].key in L.NUM_SMALL)):
            out.append(Token(raw="sau", key="sau"))     # "do so" = 200
            continue
        # "Rameshco", "Sureshko": a name with "ko" glued on
        if (len(key) >= 5 and key[-2:] in ("ko", "co") and key.isalpha()
                and key not in L.ALL_KEYWORDS and key not in L.KO_PRONOUN):
            stem = t.raw[:-2]
            out.append(Token(raw=stem, key=L.norm(stem)))
            out.append(Token(raw="ko", key="ko"))
            continue
        out.append(t)
    return out


def _find(key: str, table):
    """Look a word up in a lexicon table; Indic words may carry a suffix (बोरियां)."""
    if key in table:
        return table[key] if isinstance(table, dict) else True
    if _is_indic(key) and len(key) >= 3:
        for word in table:
            if len(word) >= 3 and _is_indic(word) and key.startswith(word):
                return table[word] if isinstance(table, dict) else True
    return None


def _any(tokens: list[Token], table) -> bool:
    return any(_find(t.key, table) is not None for t in tokens)


def _first(tokens: list[Token], table):
    for t in tokens:
        value = _find(t.key, table)
        if value is not None:
            return value
    return None


# ---------------------------------------------------------------- language

def detect_language(text: str, tokens: list[Token], hint: str | None) -> str:
    hint = (hint or "").split("-")[0].strip().lower()
    if any(0x0C00 <= ord(c) <= 0x0C7F for c in text):
        return "te"
    if any(0x0900 <= ord(c) <= 0x097F for c in text):
        return "hi"
    if any(t.key in L.HINDI_HINTS for t in tokens):
        return "hi"
    if any(t.key in L.ENGLISH_HINTS for t in tokens):
        return "en"
    if hint in ("hi", "te", "en"):
        return hint
    return "en"


# ---------------------------------------------------------------- numbers

_TENS = {20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0}
_ENGLISH_TENS = frozenset(L.norm(w) for w in ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"))
_ENGLISH_UNITS = frozenset(L.norm(w) for w in ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine"))


_ENGLISH_SMALL = frozenset(L.norm(w) for n, ws in L.ENGLISH_NUMBERS.items() if n < 20 for w in ws)


def _num_kind(key: str, lang: str):
    if _NUMBER_RE.match(key):
        return "digit", float(key)
    if key in L.NUM_SMALL:
        return "small", float(L.NUM_SMALL[key])
    if key in L.NUM_HUNDRED:
        return "hundred", 100.0
    if key in L.NUM_BIG:
        return "big", float(L.NUM_BIG[key])
    if key in L.NUM_MOD:
        return "mod", float(L.NUM_MOD[key])
    if key in L.NUM_K:
        return "k", 1000.0
    if lang == "te":
        if key in L.NUM_SMALL_TE_ROMAN:
            return "small", float(L.NUM_SMALL_TE_ROMAN[key])
        if key in L.NUM_HUNDRED_TE_ROMAN:
            return "hundred", 100.0
        if key in L.NUM_BIG_TE_ROMAN:
            return "big", float(L.NUM_BIG_TE_ROMAN[key])
    return None, None


def _ambiguous_is_number(tokens: list[Token], j: int, lang: str) -> bool:
    """"do"/"saath" count as numbers only before a multiplier, unit, trade or rupee word."""
    if j + 1 >= len(tokens):
        return False
    nxt = tokens[j + 1].key
    kind, _ = _num_kind(nxt, lang)
    return (kind in ("hundred", "big")
            or _find(nxt, L.UNIT_OF) is not None
            or _find(nxt, L.TRADE_OF) is not None
            or _find(nxt, L.ITEM_OF) is not None
            or nxt in L.MARK_AFTER)


def _read_number(tokens: list[Token], start: int, lang: str) -> Span | None:
    total = 0.0
    current = None        # the part below the last big multiplier
    pending_mod = None    # saade / sava / paune waiting for its number
    last = None
    last_val = None
    j = start
    while j < len(tokens):
        key = tokens[j].key
        kind, val = _num_kind(key, lang)
        if kind is None:
            break
        if kind == "small" and key in L.NUM_AMBIGUOUS and not _ambiguous_is_number(tokens, j, lang):
            break
        if kind in ("digit", "small"):
            if (kind == "small" and last == "small" and last_val in _TENS and val < 10
                    and key in _ENGLISH_UNITS and tokens[j - 1].key in _ENGLISH_TENS):
                current = (current or 0) + val      # "twenty five" is 25
                last_val = val
                j += 1
                continue
            if (last == "small" and last_val in _TENS and val < 10 and kind == "small"
                    and tokens[j - 1].key in L.TE_TENS and key in L.TE_UNITS):
                current = (current or 0) + val      # "ఇరవై ఐదు" is 25
                last_val = val
                j += 1
                continue
            if (kind == "small" and last == "small" and current is not None and 1 <= current < 20
                    and key in _ENGLISH_TENS and tokens[j - 1].key in _ENGLISH_SMALL):
                current = current * 100 + val       # "two fifty" is 250
                last_val = val
                j += 1
                continue
            if last in ("digit", "small"):
                break                     # "3 500" are two numbers
            v = val + (pending_mod or 0)
            pending_mod = None
            current = (current or 0) + v if last == "hundred" else v
        elif kind == "mod":
            if last in ("digit", "small", "hundred", "mod"):
                break
            pending_mod = val
        elif kind == "hundred":
            if last == "hundred":
                break
            base = current if current is not None else 1 + (pending_mod or 0)
            pending_mod = None
            current = base * 100
        elif kind == "k":
            if last != "digit":
                break
            total += (current or 0) * 1000
            current = None
        else:  # big
            base = current if current is not None else 1 + (pending_mod or 0)
            pending_mod = None
            total += base * val
            current = None
        last = kind
        last_val = val
        j += 1

    if last == "mod":       # a dangling "saade" is not a number
        j -= 1
        if j <= start:
            return None
    if j == start:
        return None
    return Span(start, j, total + (current or 0))


def find_numbers(tokens: list[Token], lang: str) -> list[Span]:
    spans, i = [], 0
    while i < len(tokens):
        span = _read_number(tokens, i, lang)
        if span:
            spans.append(span)
            i = span.end
        else:
            i += 1
    return spans


def _clean_number(v: float):
    return int(v) if float(v).is_integer() else round(v, 2)


# ---------------------------------------------------------------- names

def _is_name_token(key: str) -> bool:
    return (bool(re.search(r"\w", key))
            and not _NUMBER_RE.match(key)
            and key not in L.ALL_KEYWORDS
            and key not in L.KO_TE_ROMAN)


def _display(raw: str) -> str:
    return raw.title() if raw.isascii() and raw.islower() else raw


def _name_before(tokens: list[Token], idx: int, max_words: int = 4) -> str | None:
    """Words right before a particle: "Balaji Traders se" -> "Balaji Traders"."""
    words = []
    j = idx - 1
    while j >= 0 and len(words) < max_words:
        key = tokens[j].key
        if key in L.HONORIFIC:
            j -= 1
            continue
        if _is_name_token(key):
            words.append(tokens[j].raw)
        elif (words and key in L.NAME_SAFE_KEYWORDS and j > 0
              and _is_name_token(tokens[j - 1].key)):
            words.append(tokens[j].raw)    # "Sri Sai Sand Supply": "Sand" is part of the name
        else:
            break
        j -= 1
    name = clean_name(" ".join(_display(w) for w in reversed(words)))
    return name or None


def _name_after(tokens: list[Token], idx: int, max_words: int = 4) -> str | None:
    """English: "advance to Ramesh", "cement from Balaji Traders"."""
    words = []
    j = idx + 1
    while j < len(tokens) and len(words) < max_words:
        key = tokens[j].key
        if key in L.HONORIFIC:
            j += 1
            continue
        if not _is_name_token(key):
            break
        words.append(tokens[j].raw)
        j += 1
    name = clean_name(" ".join(_display(w) for w in words))
    return name or None


def _name_near(tokens: list[Token], before: frozenset, after: frozenset = frozenset()) -> str | None:
    for i, t in enumerate(tokens):
        if t.key in before:
            name = _name_before(tokens, i)
            if name:
                return name
    for i, t in enumerate(tokens):
        if t.key in after:
            name = _name_after(tokens, i)
            if name:
                return name
    return None


# ---------------------------------------------------------------- building blocks

def _classify_spans(tokens: list[Token], spans: list[Span]):
    """Split numbers into amount candidates, quantities and head counts."""
    amounts, quantities, counts = [], [], []
    hire = _any(tokens, L.HIRE)
    for s in spans:
        after = tokens[s.end].key if s.end < len(tokens) else None
        before = tokens[s.start - 1].key if s.start > 0 else None
        unit = _find(after, L.UNIT_OF) if after else None
        trade = (_find(after, L.TRADE_OF) or _find(after, L.MISHEARD_TRADE_OF)) if after else None
        if (not trade and before and after and _find(before, L.TRADE_OF) is not None
                and _find(after, L.ATTENDANCE) is not None):
            counts.append((_find(before, L.TRADE_OF), s.value))   # "mazdoor 20 aaye"
        elif after and _find(after, L.WAGE) is not None:
            amounts.append((s.value, True))    # "500 मजदूरी" is money, not 500 labourers
        elif unit in ("tractor", "truck") and hire:
            amounts.append((s.value, False))   # "800 tractor ka bhada": money, not 800 tractors
        elif unit:
            quantities.append((s.value, unit))
        elif trade:
            counts.append((trade, s.value))
        elif after and _find(after, L.ITEM_OF) == "brick":
            quantities.append((s.value, "piece"))  # "500 bricks": bricks are counted
        elif _unit_after_item(tokens, s):
            quantities.append((s.value, _unit_after_item(tokens, s)))   # "10 cement bags"
        elif after in L.NOT_AMOUNT:
            continue
        else:
            marked = (after in L.MARK_AFTER) or (before in L.MARK_BEFORE)
            amounts.append((s.value, marked))
    return amounts, quantities, counts


def _unit_after_item(tokens: list[Token], s: Span) -> str | None:
    """"10 సిమెంట్ బస్తాలు", "10 cement bag": the unit comes after the item. A big number
    there is money ("1200 cement bag"), so only small counts qualify."""
    if s.value >= 500 or s.end + 1 >= len(tokens) or _find(tokens[s.end].key, L.ITEM_OF) is None:
        return None
    return _find(tokens[s.end + 1].key, L.UNIT_OF)


def _pick_amount(amounts) -> int | None:
    if not amounts:
        return None
    marked = [v for v, m in amounts if m]
    value = max(marked) if marked else max(v for v, _ in amounts)
    value = int(round(value))
    # 0 or a phone-number-sized figure is not an amount: leave it empty and ask
    return value if 0 < value <= MAX_AMOUNT else None


def _without_denied(tokens: list[Token]) -> list[Token]:
    """"UPI nahi, cash diya": UPI was said, but not meant."""
    return [t for i, t in enumerate(tokens) if i + 1 == len(tokens) or tokens[i + 1].key not in L.NOT]


def _by_bank(tokens: list[Token]) -> bool:
    """UPI, cheque or bank transfer: the money did not leave the cash box."""
    return _any(tokens, L.UPI) or (_any(tokens, L.BANK) and not _any(tokens, L.CASH_SAID))


def _payment(tokens: list[Token]) -> str:
    tokens = _without_denied(tokens)
    if _by_bank(tokens):
        return "upi"
    if _any(tokens, L.CREDIT):
        return "credit"
    return "cash"


def _blank_entry(entry_type: str) -> dict:
    return {
        "type": entry_type, "amount": None, "person": None, "vendor": None,
        "item": None, "quantity": None, "unit": None, "category": None,
        "payment": "cash", "attendance": None, "note": None, "missing": [],
    }


def _result(kind: str, lang: str, entries=None, question=None, command=None) -> dict:
    return {"kind": kind, "language": lang, "entries": entries or [],
            "question": question, "command": command, "source": "rules"}


# ---------------------------------------------------------------- did it happen? how much exactly?

def _happened(tokens: list[Token], spans: list[Span]) -> str:
    """Did the thing in this sentence take place?
    "yes"; "no" ("500 nahi diya", "500 dena hai"): nothing to record; "unsure": a no-word we
    could not place ("UPI nahi cash diya"), or one part happened and another did not."""
    keys = [t.key for t in tokens]
    n = len(keys)
    starts = {s.start for s in spans}

    def done(i):
        return 0 <= i < n and keys[i] in L.DONE

    cancelled, loose_no, said_no = set(), False, False
    i = 0
    while i < n and keys[i] in L.NOT_FIRST and not done(i + 1):
        i += 1                                   # "nahi nahi, Ramesh ko 600 diya": just "no, ..."
    if i == n:
        i = 0
    for j in range(i, n):
        key = keys[j]
        if _is_telugu(key) and len(key) > 5 and key.endswith((L.norm("లేదు"), L.norm("లేద"))):
            said_no = True                       # "ఇవ్వలేదు": did not give, in one word
            continue
        if key not in L.NOT:
            continue
        if (j + 1) in starts and any(s.end <= j for s in spans):
            continue                             # "500 nahi 600": a correction, see _drop_corrected
        if key in L.NOT_THIS:
            loose_no = True
        elif done(j + 1):
            cancelled.add(j + 1)
        elif done(j - 1):
            cancelled.add(j - 1)
        elif done(j + 2) and keys[j + 1] not in L.KO:
            cancelled.add(j + 2)                 # "not yet paid"
        elif j > 0 and any(keys[j - 1] in w for w in (L.UPI, L.BANK, L.CREDIT, L.CASH_SAID)):
            continue                             # "UPI nahi cash", "baaki nahi": see _without_denied
        elif j == n - 1 or key in (L.norm("లేదు"), "ledu", "ivvaledu"):
            said_no = True                       # "Ramesh ko 500 advance nahi"
        else:
            loose_no = True
    later = any(k in L.LATER for k in keys)
    for j, key in enumerate(keys):
        if key in L.TO_GIVE and any(k in L.TO_DO for k in keys[j + 1:j + 3]):
            later = True                         # "dena hai", "dena baaki hai"
        if key in L.EN_LATER_WORD and any(k in L.EN_DO_WORD for k in keys[j + 1:j + 3]):
            later = True                         # "will give"
        if key in L.EN_LATER_TO_WORD and keys[j + 1:j + 2] == ["to"] and any(k in L.EN_DO_WORD for k in keys[j + 2:j + 3]):
            later = True                         # "have to pay"
    weak = {"give", "pay", "come", "buy", "get", "receive", "li", "ली"}    # not proof on their own
    happened = any(done(j) and j not in cancelled and keys[j] not in weak for j in range(n))
    if cancelled or said_no or later:
        return "unsure" if happened else "no"
    return "unsure" if loose_no else "yes"


def _drop_corrected(tokens: list[Token], spans: list[Span]) -> list[Span]:
    """"600 nahi 500 advance diya": the number before "nahi" was a slip, the one after it counts."""
    for s in spans:
        if s.start > 0 and tokens[s.start - 1].key in L.NOT:
            before = [p for p in spans if p.end <= s.start - 1]
            if before and before[-1].end >= s.start - 3:
                return [p for p in spans if p is not before[-1]]
    return spans


def _number_not_caught(tokens: list[Token], spans: list[Span], lang: str, known) -> bool:
    """"xyz sau": a bare hundred or thousand right after a word we do not know. That word was
    probably the number, so 100 would be a guess."""
    for s in spans:
        if s.start == 0 or _num_kind(tokens[s.start].key, lang)[0] not in ("hundred", "big"):
            continue
        before = tokens[s.start - 1]
        if _is_name_token(before.key) and before.key not in L.HONORIFIC and not match_name(before.raw, known):
            return True
    return False


def _two_choices(tokens: list[Token], spans: list[Span]) -> bool:
    """"500 ya 600": the speaker is not sure, so neither are we."""
    return any(a.end + 1 == b.start and tokens[a.end].key in L.OR for a, b in zip(spans, spans[1:]))


_RUPEE = frozenset(L.norm(w) for w in ("rupaye", "rupaiye", "rupay", "rupaya", "rupees", "rupee", "rs", "ka", "ke", "ki",
                                       "रुपये", "रुपए", "रूपये", "रूपए", "रुपया", "रु", "का", "के", "की",
                                       "రూపాయలు", "రూపాయి", "రూ"))


def _price_each(tokens: list[Token], spans: list[Span], quantities) -> tuple[bool, str | None]:
    """Is the money said a price for one ("350 per bag", "350 rupaye bag", "ek bag 350 ka")
    and not the total? Returns (yes/no, the unit it is for)."""
    keys = [t.key for t in tokens]
    n = len(keys)
    for i, key in enumerate(keys[:-1]):
        if key in L.PER_BEFORE and _find(keys[i + 1], L.UNIT_OF) is not None:
            return True, _find(keys[i + 1], L.UNIT_OF)          # "per bag 350", "350 per bag"
    if any(k in L.EACH for k in keys):
        return True, None
    if any(k in L.PRICE for k in keys):
        return True, None                                       # "350 ke rate se"
    if any(k in L.HISAAB and keys[i + 1:i + 2] and keys[i + 1] in L.SE for i, k in enumerate(keys)):
        return True, None                                       # "350 ke hisaab se"
    for s in spans:
        j = s.end
        while j < n and keys[j] in _RUPEE:
            j += 1
        if j < n and keys[j] in L.PER and j + 1 < n and _find(keys[j + 1], L.UNIT_OF) is not None:
            unit = _find(keys[j + 1], L.UNIT_OF)
            if any(q != 1 and u == unit for q, u in quantities):
                return True, unit                               # "350 ka ek bag"
        elif (j > s.end and j < n and keys[j] in ("ek", L.norm("एक")) and any(q != 1 for q, _ in quantities)
                and (j + 1 == n or (_find(keys[j + 1], L.ITEM_OF) is None and _find(keys[j + 1], L.TRADE_OF) is None))):
            return True, None                                   # "1000 eent 7 rupaye ki ek"
        elif j > s.end and j < n and _find(keys[j], L.UNIT_OF) is not None:
            unit = _find(keys[j], L.UNIT_OF)
            if any(u == unit for _, u in quantities):
                return True, unit                               # "350 rupaye bag"
    units = [u for _, u in quantities]
    for q, u in quantities:
        if q == 1 and units.count(u) > 1:
            return True, u                                      # "10 bag cement, ek bag 350 ka"
    return False, None


def _more_than_one_amount(amounts) -> bool:
    """"subah 500 shaam ko 300", "chai 120 samosa 80": which one is it? One marked with
    "rupaye" / "mein" settles it; otherwise picking the bigger one would be a guess."""
    marked = {v for v, m in amounts if m}
    return len((marked or {v for v, _ in amounts}) - {1}) > 1       # "ek kaam karo": "ek" is just "a"


def _too_cheap(entry: dict) -> bool:
    """"10 bag cement 350": 35 rupees a bag cannot be the total, so it must be the price of one."""
    qty, amount = entry["quantity"], entry["amount"]
    if entry["type"] != "material" or not qty or qty < 2 or not amount or entry.get("calc"):
        return False
    return amount / qty < (100 if entry["item"] == "cement" and entry["unit"] == "bag" else 1)


def _either_person(tokens: list[Token]) -> bool:
    """"Ramesh ya Suresh ko": not sure who."""
    return any(tokens[i].key in L.OR and _is_name_token(tokens[i - 1].key) and _is_name_token(tokens[i + 1].key)
               for i in range(1, len(tokens) - 1))


def _rupees(n) -> str:
    """350000 -> 3,50,000"""
    s = str(int(n))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return "₹" + (head + "," + tail if head else tail)


def _apply_price_each(entry: dict, amounts, quantities, unit: str | None) -> None:
    """Turn "10 bag, 350 each" into 3500, and keep the sum to show on the card. Cannot work it
    out (no quantity, or 2 trolleys at a price per kg): leave the amount empty and ask."""
    values = sorted({v for v, _ in amounts})
    counted = [(q, u) for q, u in quantities if q != 1 and (unit is None or u == unit)]
    if not counted and not (quantities and unit is not None and all(u != unit for _, u in quantities)):
        counted = [(q, u) for q, u in quantities if unit is None or u == unit]
    if not values:
        return
    if len(counted) != 1 or len(values) > 2:
        if len(values) == 1:
            entry["amount"] = None
        return
    qty, of = counted[0]
    entry["quantity"], entry["unit"] = _clean_number(qty), of
    total = int(round(qty * values[0]))
    if len(values) == 2 and abs(values[1] - total) > 1:
        entry["amount"] = None                   # "350 per bag, 3000 total" does not add up: ask
        return
    if not 0 < total <= MAX_AMOUNT:
        entry["amount"] = None
        return
    entry["amount"] = total
    entry["calc"] = f"{_clean_number(qty)} {of} × {_rupees(values[0])} = {_rupees(total)}"


# ---------------------------------------------------------------- commands

def _parse_navigation(tokens: list[Token]) -> dict | None:
    """"ledger kholo", "settings", "summary bhejo", "WhatsApp pe bhejo". Only when the
    sentence is about nothing else: "Ramesh ka hisaab" is a question, not "open the ledger"."""
    keys = [t.key for t in tokens]
    opens = any(_find(k, L.OPEN) is not None for k in keys)
    shares = any(_find(k, L.SHARE) is not None for k in keys)
    whatsapp = any(_find(k, L.WHATSAPP) is not None for k in keys)
    screen = None
    for k in keys:
        found = _find(k, L.SCREEN_OF) or (_find(k, L.SOFT_SCREEN_OF) if opens else None)
        if found:
            screen = found
            break

    # Every other word must be an opening word, a sharing word or a small filler: a name or
    # an item means the sentence is about something else.
    for k in keys:
        if (_find(k, L.OPEN) is not None or _find(k, L.SHARE) is not None or k in L.NAV_FILLER
                or _find(k, L.SCREEN_OF) is not None or _find(k, L.SOFT_SCREEN_OF) is not None
                or _find(k, L.WHATSAPP) is not None or k in L.STOP):
            continue
        return None

    if whatsapp or (shares and screen in (None, "summary")):
        if whatsapp or screen == "summary":
            return {"action": "share_summary", "amount": None}
        return None
    if screen:
        return {"action": "open", "screen": screen, "amount": None}
    return None


def _known_names_in(tokens: list[Token], records) -> list[str]:
    """Every saved name spoken in the sentence, in order: "Ramesh aur Suresh aaye"."""
    found: list[str] = []
    n = len(tokens)
    i = 0
    while i < n:
        if not _is_name_token(tokens[i].key):
            i += 1
            continue
        for size in (2, 1):
            window = tokens[i:i + size]
            if len(window) < size or not all(_is_name_token(t.key) for t in window):
                continue
            match = match_name(" ".join(t.raw for t in window), records)
            if match:
                if match["name"] not in found:
                    found.append(match["name"])
                i += size
                break
        else:
            i += 1
    return found


def _presence_of(tokens: list[Token]) -> float:
    """How much of the day one clause says the person came: 1, 0.5, or 0 (did not come)."""
    if _any(tokens, L.ABSENT) or _any(tokens, L.NO_CMD):
        return 0
    return 0.5 if _any(tokens, L.HALF_DAY) else 1


def _is_presence_clause(tokens: list[Token]) -> bool:
    return _any(tokens, L.ATTENDANCE) or _any(tokens, L.HALF_DAY) or _any(tokens, L.ABSENT)


def _parse_presence(text: str, tokens: list[Token], workers) -> dict | None:
    """"Ramesh aaj aaya", "Ramesh aur Suresh aaye", "Lakshmi aaj nahi aayi", "Ramesh aadha din"."""
    if not workers or not _is_presence_clause(tokens) or _says_something_ledger(tokens, None, False):
        return None
    clauses = [c for c in _SPLIT_RE.split(text) if c and c.strip()]
    clause_tokens = [tokenize(c) for c in clauses]
    people: list[dict] = []
    if len(clauses) > 1 and all(_is_presence_clause(t) for t in clause_tokens):
        for ct in clause_tokens:                    # "Ramesh aaya aur Suresh nahi aaya"
            for name in _known_names_in(ct, workers):
                people.append({"name": name, "present": _presence_of(ct)})
    else:
        for name in _known_names_in(tokens, workers):
            people.append({"name": name, "present": _presence_of(tokens)})
    seen, unique = set(), []
    for p in people:
        if p["name"] not in seen:
            seen.add(p["name"])
            unique.append(p)
    if not unique:
        return None
    return {"action": "mark_present", "people": unique, "amount": None}


def _parse_rate(tokens: list[Token], amounts, person: str | None, workers) -> dict | None:
    """"Ramesh ki dihadi 800 hai": set a worker's daily rate."""
    if not amounts or person or not workers:
        return None
    if _any(tokens, L.GAVE) or _any(tokens, L.TOOK) or _any(tokens, L.ADVANCE):
        return None
    if _any(tokens, L.UPI) or _any(tokens, L.CREDIT):
        return None                              # money moving, not a rate
    about_a_name = _name_near(tokens, L.KA) is not None
    # "dihadi / rate / daily" says it is a rate. "ki mazdoori 800 hai" does too; but
    # "Suresh ki salary 8000" with nothing more is a payment.
    if not (_any(tokens, L.RATE) or (_any(tokens, L.WAGE) and about_a_name and _any(tokens, L.COPULA))):
        return None
    names = _known_names_in(tokens, workers)
    amount = _pick_amount(amounts)
    if len(names) != 1 or not amount:
        return None
    return {"action": "set_rate", "name": names[0], "amount": amount}


def _parse_command(tokens: list[Token], amounts, counts, person: str | None,
                   workers=None, text: str = "") -> dict | None:
    """Spoken commands: about the entry just saved ("last entry delete karo", "nahi 600 tha"),
    about one worker (marking who came, setting a daily rate), and moving around the app.
    Returns {"action": ..., ...} or None."""
    if counts or any(t.key in L.QUESTION for t in tokens):
        return None
    rate = _parse_rate(tokens, amounts, person, workers)
    if rate:
        return rate
    if not amounts:
        presence = _parse_presence(text, tokens, workers)
        if presence:
            return presence
    if not amounts:
        nav = _parse_navigation(tokens)
        if nav:
            return nav
    amount = _pick_amount(amounts)
    ledger_words = _says_something_ledger(tokens, None, bool(amounts)) or person
    if amount and not ledger_words:
        cue = (_any(tokens, L.AMOUNT_WORD) or _any(tokens, L.LAST) or _any(tokens, L.ENTRY_WORD)
               or _any(tokens, L.NO_CMD) or _any(tokens, L.EDIT_CUE))
        if cue:
            return {"action": "edit_last_amount", "amount": amount}
        return None
    if amounts:
        return None
    if _any(tokens, L.UNDO):
        return {"action": "delete_last", "amount": None}
    entry_ref = _any(tokens, L.LAST) or _any(tokens, L.ENTRY_WORD)
    if entry_ref and (_any(tokens, L.DELETE) or _any(tokens, L.WRONG)):
        return {"action": "delete_last", "amount": None}
    return None


# ---------------------------------------------------------------- questions

def _is_question(text: str, tokens: list[Token], has_amount: bool) -> bool:
    if any(t.key in L.QUESTION for t in tokens):
        return True
    if _any(tokens, L.MOST) and _any(tokens, L.TOPIC_SPEND):
        return True                              # "sabse zyada kharcha kis pe hua"
    if (not has_amount and _any(tokens, L.TOPIC_SPEND)
            and (_any(tokens, L.YESTERDAY) or _any(tokens, L.WEEK))):
        return True                              # "kal ka kharcha", "pichle hafte ka kharcha"
    if (not has_amount and (_any(tokens, L.HAZRI) or _any(tokens, L.HISAAB))
            and (_any(tokens, L.YESTERDAY) or _any(tokens, L.WEEK) or _any(tokens, L.TODAY)
                 or _date_day(tokens))
            and not _has_count(tokens)):
        return True                              # "kal ki hazri", "is hafte ka hisaab"
    weak = "?" in text or any(t.key in L.QUESTION_WEAK for t in tokens)
    return weak and not has_amount


def _has_count(tokens: list[Token]) -> bool:
    """A number that is not a date: "aaj ki hazri 5 mason" records, "12 tarikh ki hazri" asks."""
    for i, t in enumerate(tokens):
        is_date = i + 1 < len(tokens) and tokens[i + 1].key in L.DATE_WORD
        if (_NUMBER_RE.match(t.key) or t.key in L.NUM_SMALL) and not is_date:
            return True
    return False


def _known_name_in(tokens: list[Token], records) -> str | None:
    """Any saved name mentioned anywhere: "how much advance for Ramesh", "owe Balaji"."""
    if not records:
        return None
    words = [t.raw for t in tokens if _is_name_token(t.key)]
    for size in (3, 2, 1):                       # longest first: "Sri Sai Sand" before "Sai"
        for i in range(len(words) - size + 1):
            match = match_name(" ".join(words[i:i + size]), records)
            if match:
                return match["name"]
    return None


def _date_day(tokens: list[Token]) -> int | None:
    """"12 tarikh ko kitna": the day of the month asked about."""
    for i, t in enumerate(tokens[:-1]):
        if _NUMBER_RE.match(t.key) and tokens[i + 1].key in L.DATE_WORD:
            day = int(float(t.key))
            return day if 1 <= day <= 31 else None
    return None


def _spend_target(tokens: list[Token]) -> dict:
    """What a spending question is about: an item (cement), a kind (material) or a category."""
    item = _first(tokens, L.ITEM_OF)
    if item:
        return {"item": item}
    kind = _first(tokens, L.QUESTION_TYPE_OF)
    if kind:
        return {"type": kind}
    if _any(tokens, L.HIRE) or _first(tokens, L.VEHICLE_OF):
        return {"category": "transport"}
    found = _first(tokens, L.EXPENSE_OF)
    if found and found != ("other", None):
        category, item = found
        return {"item": item} if item and category == "other" else {"category": category}
    return {}


def _parse_question(tokens: list[Token], workers, vendors) -> dict:
    name = None
    question = _parse_question_topic(tokens, workers, vendors)
    if question["topic"] == "attendance_today" and _any(tokens, L.WHO):
        question["names"] = True                 # "aaj kaun kaun aaya": say the names too
    if _any(tokens, L.YESTERDAY):
        question["day"] = "yesterday"
    elif _any(tokens, L.WEEK):
        question["day"] = "week"
    else:
        day = _date_day(tokens)
        if day:
            question["day"] = "date"
            question["date_day"] = day
    if (question["topic"] in ("spend_item", "top_spend") and not question.get("day")
            and _any(tokens, L.TODAY)):
        question["day"] = "today"                # "aaj cement pe kitna": today, not all time
    if question["topic"] == "help" and (question.get("day") or _any(tokens, L.HISAAB)):
        question["topic"] = "spend_today"        # "kal kitna", "12 tarikh ko kitna", "aaj ka hisaab"
    return question


def _parse_question_topic(tokens: list[Token], workers, vendors) -> dict:
    name = None
    if _any(tokens, L.MOST) and _any(tokens, L.TOPIC_SPEND):
        return {"topic": "top_spend", "name": None}
    known_worker = _known_name_in(tokens, workers)
    if _any(tokens, L.HISAAB) and known_worker:
        return {"topic": "worker_account", "name": known_worker}
    if _any(tokens, L.HISAAB) and not known_worker:
        shop = _known_name_in(tokens, vendors)
        if shop:
            return {"topic": "vendor_due", "name": shop}      # "Balaji ka kitna hisaab hai"
    if _any(tokens, L.ADVANCE) or (_any(tokens, L.WAGE) and not _any(tokens, L.TOPIC_SPEND)):
        topic = "worker_advance"               # the answer covers advances and wages
        name = _name_near(tokens, L.KO | L.KA, L.EN_PERSON)
        match = match_name(name, workers or [])
        name = match["name"] if match else (name or _known_name_in(tokens, workers))
    elif _any(tokens, L.TOPIC_DUE):
        topic = "vendor_due"
        name = _name_near(tokens, L.KO | L.KA | L.SE, L.EN_PERSON | L.EN_VENDOR)
        worker = None if exact_match(name, vendors) else match_name(name, workers or [])
        if worker:                                 # a saved worker wins over a similar shop name
            return {"topic": "worker_account", "name": worker["name"]}   # "Ramesh ko kitna dena hai"
        match = match_name(name, vendors or [])
        name = match["name"] if match else (name or _known_name_in(tokens, vendors))
        if known_worker and not name:
            return {"topic": "worker_account", "name": known_worker}
    elif _spend_target(tokens) and not _any(tokens, L.TOPIC_CASH):
        return {"topic": "spend_item", "name": None, **_spend_target(tokens)}
    elif _any(tokens, L.TOPIC_ATTENDANCE):
        topic = "attendance_today"
    elif _any(tokens, L.TOPIC_SPEND):
        topic = "spend_today"
    elif _any(tokens, L.TOPIC_CASH):
        topic = "cash_in_hand"
    else:
        topic = "help"                           # "kya haal hai": say what can be asked
    if topic == "help":
        worker = _exact_worker_in(tokens, workers)
        if worker:
            return {"topic": "worker_account", "name": worker}    # "Ramesh kitna le chuka hai"
    return {"topic": topic, "name": name}


# ---------------------------------------------------------------- entries

def _expense_details(tokens: list[Token]):
    """Return (category, item) for an expense, or None if no expense word."""
    vehicle = _first(tokens, L.VEHICLE_OF)
    hire = _any(tokens, L.HIRE)
    if vehicle and vehicle in ("diesel", "petrol"):
        return "transport", vehicle
    if vehicle and hire:
        return "transport", f"{vehicle} hire"
    if hire:
        return "transport", "hire"
    if vehicle:
        return "transport", vehicle
    found = _first(tokens, L.EXPENSE_OF)
    if found:
        return found
    return None


def is_shop_name(name: str | None) -> bool:
    """"Balaji Traders", "Gupta Hardware": a word in the name says it is a shop."""
    return bool(name) and any(L.norm(w) in L.SHOP_NAME for w in name.split())


def party_kind(name: str | None, workers, vendors) -> str | None:
    """Is a spoken name a 'worker' or a 'vendor'? None if it is new and could be either.
    A saved worker wins over a shop with a similar name."""
    if not name:
        return None
    if exact_match(name, vendors):
        return "vendor"                          # "Sri Sai" is a saved shop name, whatever it sounds like
    if match_name(name, workers or []):
        return "worker"
    if match_name(name, vendors or []) or is_shop_name(name):
        return "vendor"
    return None


def purpose_said(tokens: list[Token]) -> bool:
    """Did the speaker say whether money to a worker was an advance or wages?"""
    return _any(tokens, L.ADVANCE) or _any(tokens, L.WAGE)


def _entry_type(tokens: list[Token], person: str | None, kind: str | None,
                has_amount: bool = False) -> str:
    has_item = _any(tokens, L.ITEM_OF)
    has_advance = _any(tokens, L.ADVANCE)
    has_wage = _any(tokens, L.WAGE)
    got_money = _any(tokens, L.GOT) and (_any(tokens, L.MONEY) or (
        # "5000 mila sir se": an amount that "arrived", with nobody being paid
        has_amount and not person and _any(tokens, L.GOT_MONEY_ONLY)))
    # "owner se 50 hazaar aaye": an amount that came from someone, with no workers, units
    # or spending words, is money received ("aaye" alone could be workers arriving)
    got_from = (has_amount and not person and _any(tokens, L.GOT) and _any(tokens, L.SE)
                and not _any(tokens, L.TRADE_OF) and not _any(tokens, L.UNIT_OF)
                and not _any(tokens, L.HIRE) and not _expense_details(tokens))
    if (_any(tokens, L.RECEIVED) or got_money or got_from) and not has_item and not has_advance and not has_wage:
        return "cash_in"
    if _any(tokens, L.BANK) and _any(tokens, L.WITHDRAW) and not person and not has_item:
        return "cash_in"               # "bank se 20000 nikala": the cash box goes up
    if kind == "vendor" and not has_item:
        return "shop_payment"          # "Balaji ko 5000 diye": money to a shop pays off udhaar
    if has_wage:
        return "wage"                  # "Ramesh ko 500 mazdoori"
    if has_advance:
        return "advance"
    if _any(tokens, L.SETTLE):
        # "Balaji ka udhaar chukaya 5000"; "Ramesh ka hisaab clear" settles a worker's wages
        return "wage" if kind == "worker" else "shop_payment"
    if _any(tokens, L.HIRE):
        return "expense"               # "cement ka bhada" is transport, not material
    if has_item:
        return "material"
    if _expense_details(tokens):
        return "expense"
    if _any(tokens, L.UNIT_OF):
        return "material"
    if person:
        # "Ramesh ko 500 diya": advance or wages? Not said, so the app asks.
        # Advance is the starting choice ("dhai hazaar Ramesh ko UPI se").
        return "advance"
    return "expense"


def _says_something_ledger(tokens: list[Token], person: str | None, has_amount: bool) -> bool:
    """For a sentence with no amount: does it still name a type of entry (advance, cement,
    chai ...), or say that money was given to a named person? If not, we did not understand."""
    if (_any(tokens, L.ADVANCE) or _any(tokens, L.WAGE) or _any(tokens, L.SETTLE)
            or _any(tokens, L.RECEIVED) or _any(tokens, L.ITEM_OF) or _any(tokens, L.UNIT_OF)
            or _any(tokens, L.HIRE) or _any(tokens, L.VEHICLE_OF) or _any(tokens, L.EXPENSE_OF)):
        return True
    if _any(tokens, L.GOT) and (_any(tokens, L.MONEY) or (has_amount and _any(tokens, L.GOT_MONEY_ONLY))):
        return True
    if has_amount and _any(tokens, L.RETURNED) and (_any(tokens, L.NE) or _any(tokens, L.SE)):
        return True                              # "Ramesh ne 500 wapas kiya"
    if _any(tokens, L.BANK) and _any(tokens, L.WITHDRAW):
        return True                              # "bank se 20000 nikala"
    if _any(tokens, L.NE) and (_any(tokens, L.GAVE) or _any(tokens, L.TOOK)):
        return True                              # "Ramesh ne liye": the amount is asked next
    return bool(person) and (_any(tokens, L.GAVE) or _any(tokens, L.TOOK))


def _exact_worker_in(tokens: list[Token], workers) -> str | None:
    """A saved worker named exactly (no guessing at similar names): "Ramesh 500"."""
    for t in tokens:
        if _is_name_token(t.key):
            match = exact_match(t.raw, workers or [])
            if match:
                return match["name"]
    return None


def _unnamed_payee(tokens: list[Token]) -> bool:
    """"mistri ko 900 diye", "electrician ko 1500": someone is paid, but only a trade is said."""
    for i, t in enumerate(tokens):
        if t.key in L.KO and i > 0:
            before = tokens[i - 1].key
            if _find(before, L.TRADE_OF) is not None or before in L.PAYEE_TRADE:
                return True
    return False


def _cash_or_upi(tokens: list[Token]) -> str:
    """Wages and shop payments are never on udhaar: "udhaar chukaya" means paying it off."""
    return "upi" if _by_bank(_without_denied(tokens)) else "cash"


def apply_item_aliases(text: str, aliases: dict | None) -> str:
    """Swap words the munshi taught us for the item they mean: "cemnt" -> "cement"."""
    if not aliases:
        return text
    def swap(match):
        return aliases.get(match.group(0).lower(), match.group(0))
    return re.sub(r"[^\W\d_]+", swap, text)


MAX_PARTS = 4
_SPLIT_RE = re.compile(
    r"\s*(?:,(?!\d)|(?<!\d),)\s*|\s+(?:" + "|".join(re.escape(w) for w in sorted(L.SPLIT_WORDS, key=len, reverse=True))
    + r")\s+", re.IGNORECASE)


def _is_attendance(result: dict) -> bool:
    return result["entries"][0]["type"] == "attendance"


def _split_sentence(text: str, whole: dict, workers, vendors) -> dict | None:
    """Two or more entries in one sentence: "Raju ko 700 aur Suresh ko 300 advance".
    Splits on aur / and / a comma, but only when every part is an entry of its own
    with its own amount. An advance or wages word said once covers the parts that
    did not say one. Returns None when the sentence is just one entry."""
    parts = [p.strip() for p in _SPLIT_RE.split(text) if p and p.strip()]
    if not 2 <= len(parts) <= MAX_PARTS:
        return None
    lang = whole["language"]
    results = [_parse_one(p, lang, workers, vendors) for p in parts]
    happened = [(p, r) for p, r in zip(parts, results) if r.get("reason") != "not_done"]
    if happened and len(happened) < len(parts):
        # "Ramesh ko 500 diya aur Suresh ko 300 dena hai": only the first one is an entry
        parts, results = [p for p, _ in happened], [r for _, r in happened]
        if len(parts) == 1 and results[0]["kind"] == "entries":
            return results[0]
    for r in results:
        if r["kind"] != "entries" or len(r["entries"]) != 1:
            return None
        e = r["entries"][0]
        if not (e["amount"] or e["attendance"]):
            return None                      # a part with no amount of its own: not a split
    if all(_is_attendance(r) for r in results):
        return None                          # "5 mason aur 8 helper aaye" is one attendance entry

    # "Raju ko 700 aur Suresh ko 300 advance": the one type word said covers the others.
    said = {}
    for part, r in zip(parts, results):
        for t in tokenize(part):
            if t.key in L.ADVANCE:
                said["advance"] = t.raw
            elif t.key in L.WAGE:
                said["wage"] = t.raw
    if len(said) == 1:
        word = next(iter(said.values()))
        for i, r in enumerate(results):
            e = r["entries"][0]
            if e["type"] in ("advance", "wage") and "type" in e["missing"]:
                results[i] = _parse_one(f"{parts[i]} {word}", lang, workers, vendors)
                if results[i]["kind"] != "entries" or len(results[i]["entries"]) != 1:
                    return None
    out = {k: v for k, v in whole.items() if k not in ("unsure", "reason")}
    if any(r.get("unsure") for r in results):
        out["unsure"] = True
    return {**out, "entries": [r["entries"][0] for r in results]}


_COMPANY_WORDS = frozenset(("sons", "son", "co", "company", "brothers", "bros", "associates"))


def _shared_payment(text: str, whole: dict, workers, vendors) -> dict | None:
    """"Ramesh aur Suresh ko 500 advance diya": one entry for each person. 500 each, or 500
    between them? That was not said, so the amount is left empty and the app asks. Two amounts
    ("500 aur 300", "500-500") or "each" settle it."""
    entry = whole["entries"][0]
    if entry["type"] not in ("advance", "wage") or not entry["person"]:
        return None
    parts = [tokenize(p) for p in _SPLIT_RE.split(text) if p and p.strip()]
    names, main = [], 0
    for tokens in parts:
        words = [t for t in tokens if t.key not in L.STOP and t.key not in L.HONORIFIC and t.key not in L.KO]
        if not words:
            continue
        if all(_is_name_token(t.key) for t in words) and len(words) <= 3:
            names.append(" ".join(_display(t.raw) for t in words))
        elif find_numbers(tokens, whole["language"]) and not _name_near(tokens, L.KO, L.EN_PERSON):
            continue                             # "... aur 300 diya": just the second amount
        elif not main:
            main = 1
            names.append(entry["person"])
        else:
            return None
    matched = []
    for name in names:
        if name.split()[-1].lower() in _COMPANY_WORDS or party_kind(name, workers, vendors) == "vendor":
            return None
        match = match_name(name, workers or [])
        name = match["name"] if match else clean_name(name)
        if name and name not in matched:
            matched.append(name)
    if main != 1 or not 2 <= len(matched) <= MAX_PARTS:
        return None
    tokens = tokenize(text)
    amounts, _, _ = _classify_spans(tokens, find_numbers(tokens, whole["language"]))
    values = [int(round(v)) for v, _ in amounts if 0 < v <= MAX_AMOUNT]
    if len(values) == len(matched):
        each = values
    elif values and len(set(values)) == 1 and (len(values) > 1 or _any(tokens, L.EACH)):
        each = [values[0]] * len(matched)
    else:
        each = [None] * len(matched)
    entries = []
    for name, amount in zip(matched, each):
        missing = [m for m in entry["missing"] if m != "amount"]
        entries.append({**entry, "person": name, "amount": amount,
                        "missing": missing if amount else ["amount"] + missing})
    # Nobody can know the split from the words, so an AI is not asked to guess it either.
    return {**whole, "entries": entries, "final": True}


def parse(text: str, language: str | None = None,
          workers: list[dict] | None = None, vendors: list[dict] | None = None,
          item_aliases: dict | None = None) -> dict:
    """Parse a spoken sentence into one entry, several entries, or a question.
    workers/vendors (optional) are saved records used to match spoken names to
    existing people: {"name": ..., "aliases": [...]}. item_aliases are spellings
    the munshi taught us: {"cemnt": "cement"}."""
    text = apply_item_aliases((text or "").strip(), item_aliases)
    whole = _parse_one(text, language, workers, vendors)
    result = whole
    if whole["kind"] == "entries" and len(whole["entries"]) == 1 and _SPLIT_RE.search(text):
        result = (_split_sentence(text, whole, workers, vendors)
                  or _shared_payment(text, whole, workers, vendors) or whole)
    if result["kind"] == "entries" and any(t.key in L.YESTERDAY for t in tokenize(text)):
        for e in result["entries"]:
            e["when"] = "yesterday"          # "kal 3 mason aaye the": the app saves it on yesterday's date
    return result


def read_answer(text: str, language: str | None = None, workers: list[dict] | None = None,
                vendors: list[dict] | None = None, want_name: bool = False) -> dict:
    """A short spoken answer on the confirm card: "paanch sau", "nahi, 600 tha", "Suresh ko",
    "mazdoori", "UPI se". Reads only what was said, so the card changes just those boxes.
    Rules only: instant, and no AI call for a two-word answer.
    want_name: the app asked for a name, so a bare name ("Suresh") counts too."""
    tokens = tokenize((text or "").strip())
    lang = detect_language(text, tokens, language)
    spans = _drop_corrected(tokens, find_numbers(tokens, lang))     # "600 nahi 500" -> 500
    amounts, _, _ = _classify_spans(tokens, spans)                  # "5 bag" is not 5 rupees
    amount = _pick_amount(amounts)

    name = _name_near(tokens, L.KO | L.SE, L.EN_PERSON | L.EN_VENDOR)
    if not name:
        name = _known_name_in(tokens, (workers or []) + (vendors or []))
    if not name and want_name and not spans:
        words = [t for t in tokens if t.key not in L.HONORIFIC and t.key not in L.NOT]
        if 0 < len(words) <= 4 and all(_is_name_token(t.key) for t in words):
            name = clean_name(" ".join(_display(t.raw) for t in words)) or None
    if name:
        match = match_name(name, (workers or []) + (vendors or []))
        name = match["name"] if match else name

    said = _without_denied(tokens)
    payment = ("upi" if _by_bank(said) else "credit" if _any(said, L.CREDIT)
               else "cash" if _any(said, L.CASH_SAID) else None)
    wage, advance = _any(said, L.WAGE), _any(said, L.ADVANCE)
    kind = "wage" if wage and not advance else "advance" if advance and not wage else None
    return {"amount": amount, "name": name, "payment": payment, "type": kind, "language": lang}


def _merge_counts(counts) -> list[dict]:
    """[("mason", 2), ("mason", 1), ("helper", 4)] -> mason 3, helper 4."""
    merged: dict[str, int] = {}
    for trade, count in counts:
        merged[trade] = merged.get(trade, 0) + int(round(count))
    return [{"trade": t, "count": c} for t, c in merged.items()]


def _reduces(tokens: list[Token]) -> bool:
    """"2 mason kam karo", "hazri se 2 helper ghatao", "reduce 2 mason": lower today's count.
    Not "kam se kam 5 mason aaye", which means "at least 5"."""
    for i, t in enumerate(tokens):
        if t.key in L.REDUCE:
            return True
        if t.key in L.SHORT:
            at_least = ((i + 2 < len(tokens) and tokens[i + 1].key in L.SE and tokens[i + 2].key in L.SHORT)
                        or (i >= 2 and tokens[i - 1].key in L.SE and tokens[i - 2].key in L.SHORT))
            if not at_least:
                return True
    return False


def _parse_one(text: str, language: str | None = None,
               workers: list[dict] | None = None, vendors: list[dict] | None = None) -> dict:
    """Parse one sentence as a single entry or a question."""
    text = (text or "").strip()
    tokens = tokenize(text)
    lang = detect_language(text, tokens, language)
    if not tokens:
        return _result("unclear", lang)

    all_spans = find_numbers(tokens, lang)
    spans = _drop_corrected(tokens, all_spans)
    amounts, quantities, counts = _classify_spans(tokens, spans)

    if _is_question(text, tokens, bool(amounts)) or (
            not amounts and _any(tokens, L.HISAAB) and _known_name_in(tokens, workers)):
        return _result("question", lang, question=_parse_question(tokens, workers, vendors))

    # Attendance: "aaj 5 mason aur 8 helper aaye"
    has_attendance_word = _any(tokens, L.ATTENDANCE)
    counts = [(trade, count) for trade, count in counts if int(round(count)) > 0]   # "0 mason" is nobody
    happened = _happened(tokens, all_spans)
    if counts and (has_attendance_word or not amounts):
        if _reduces(tokens):
            if _any(tokens, L.NOT) or _any(tokens, L.DONT):
                return _result("unclear", lang)      # "2 mason kam mat karo": nothing to do
            entry = _blank_entry("attendance")       # "2 mason kam karo": take 2 off today's masons
            entry["attendance"] = _merge_counts(counts)
            entry["payment"] = None
            entry["reduce"] = True
            # Final: an AI would read this as "2 mason came" and add them instead.
            return {**_result("entries", lang, entries=[entry]), "final": True}
        if _any(tokens, L.LEFT):
            return {**_result("unclear", lang), "reason": "left"}       # "2 mason chale gaye"
        if happened == "no":
            return {**_result("unclear", lang), "reason": "not_done"}   # "5 mason nahi aaye", "aayenge"
        entry = _blank_entry("attendance")
        entry["attendance"] = _merge_counts(counts)
        entry["payment"] = None
        result = _result("entries", lang, entries=[entry])
        return {**result, "unsure": True} if happened == "unsure" else result

    ko = L.KO | (L.KO_TE_ROMAN if lang == "te" else frozenset())
    person = _name_near(tokens, ko, L.EN_PERSON)
    command = _parse_command(tokens, amounts, counts, person, workers, text)
    if command:
        return _result("command", lang, command=command)
    if happened == "no" and (amounts or _says_something_ledger(tokens, person, False)):
        return {**_result("unclear", lang), "reason": "not_done"}   # "500 nahi diya", "500 dena hai"
    if (not amounts and _any(tokens, L.SHORT)
            and (quantities or _any(tokens, L.ITEM_OF))):
        return {**_result("unclear", lang), "reason": "short"}      # "2 bag cement kam aaya"
    payee = not person and _unnamed_payee(tokens)          # a trade is paid, no name said
    if (not person and not payee and amounts
            and not _says_something_ledger(tokens, None, True)):
        person = _exact_worker_in(tokens, workers)         # "Ramesh 500": ask advance or wages
    if not _says_something_ledger(tokens, person or payee, bool(amounts)):
        # "hello", "Ramesh aaj nahi aaya": do not make a card. A bare number with no
        # word about what it was for ("one two", "500") is not enough either.
        gave = _any(tokens, L.GAVE) or _any(tokens, L.TOOK) or _any(tokens, L.GOT)
        if not amounts or not (person or payee or gave or any(marked for _, marked in amounts)):
            return _result("unclear", lang)
    giver = None
    if not person and _any(tokens, L.NE):
        before_ne = _name_near(tokens, L.NE)
        if before_ne and _any(tokens, L.TOOK):
            person = before_ne                 # "Ramesh ne 300 liye": Ramesh took the money
        elif before_ne and _any(tokens, L.GAVE):
            giver = before_ne                  # "sir ne 20000 bheje": money came to the site
    unsure = happened == "unsure"
    returned_by_worker = False
    if _any(tokens, L.RETURNED) and amounts:
        back_from = _name_near(tokens, L.NE) or _name_near(tokens, L.SE, L.EN_VENDOR)
        if back_from and not _name_near(tokens, ko) and not _any(tokens, L.ITEM_OF):
            giver, person = back_from, None    # "Ramesh ne 500 wapas kiya": cash came back
        else:
            unsure = True
    # The name the money is about: "Ramesh ko ..." or "Balaji ka udhaar ..."
    named = person or _name_near(tokens, L.KA)
    kind = party_kind(named, workers, vendors)

    if giver:
        entry_type = "cash_in"
    else:
        entry_type = _entry_type(tokens, person or ("?" if payee else None), kind, bool(amounts))
    entry = _blank_entry(entry_type)
    entry["amount"] = _pick_amount(amounts)
    entry["payment"] = _payment(tokens)
    if entry_type == "cash_in" and _any(tokens, L.BANK) and _any(tokens, L.WITHDRAW):
        entry["payment"] = "cash"              # "ATM se 10000 nikale": the notes are now in the cash box

    if quantities:
        qty, unit = quantities[0]
        entry["quantity"], entry["unit"] = _clean_number(qty), unit

    if entry_type in ("advance", "wage"):
        name = person or (None if payee else (named if kind == "worker" else None) or _known_name_in(tokens, workers))
        match = match_name(name, workers or [])
        entry["person"] = match["name"] if match else name
        if not entry["person"]:
            entry["missing"].append("person")
        if entry_type == "wage":
            entry["payment"] = _cash_or_upi(tokens)
        elif not purpose_said(tokens):
            entry["missing"].append("type")    # app asks "Advance ya mazdoori?"
    elif entry_type == "shop_payment":
        vendor = (named if kind == "vendor" else None) \
            or _name_near(tokens, L.KO | L.KA | L.SE, L.EN_PERSON | L.EN_VENDOR) \
            or _known_name_in(tokens, vendors)
        match = match_name(vendor, vendors or [])
        entry["vendor"] = match["name"] if match else vendor
        entry["payment"] = _cash_or_upi(tokens)
        if not entry["vendor"]:
            entry["missing"].append("vendor")
    elif entry_type == "material":
        entry["item"] = _first(tokens, L.ITEM_OF)
        if not entry["unit"]:
            entry["unit"] = _first(tokens, L.UNIT_OF)
        vendor = _name_near(tokens, L.SE, L.EN_VENDOR) or (named if kind == "vendor" else None)
        match = match_name(vendor, vendors or [])
        entry["vendor"] = match["name"] if match else vendor
        if not entry["vendor"]:
            entry["missing"].append("vendor")
    elif entry_type == "expense":
        entry["category"], entry["item"] = _expense_details(tokens) or ("other", None)
    elif entry_type == "cash_in":
        source = _name_near(tokens, L.SE, L.EN_VENDOR) or giver
        if source:
            match = match_name(source, workers or []) if _any(tokens, L.RETURNED) else None
            entry["note"] = f"Returned by {match['name'] if match else source}" \
                if _any(tokens, L.RETURNED) else f"From {source}"
            if match:
                # "Ramesh ne 500 wapas kiye": a saved worker gave advance back. Linking him
                # takes it off his advance total; cash in hand goes up as for any cash in.
                entry["person"] = match["name"]
                returned_by_worker = True

    each, each_unit = _price_each(tokens, spans, quantities)
    if each and (entry_type == "material" or (entry_type == "expense" and quantities)):
        _apply_price_each(entry, amounts, quantities, each_unit)
    elif each and (quantities or counts or entry_type in ("advance", "wage")):
        unsure = True
    final = returned_by_worker       # an AI would drop the worker and leave plain cash in
    if entry["amount"] is not None:
        if _two_choices(tokens, spans):
            entry["amount"], final = None, True          # "500 ya 600": ask, do not pick
        elif not entry.get("calc") and (_more_than_one_amount(amounts) or _too_cheap(entry)):
            entry["amount"] = None
        elif _number_not_caught(tokens, spans, lang, (workers or []) + (vendors or [])):
            entry["amount"] = None                       # the AI may know the word; else ask
            entry.pop("calc", None)
    if entry["person"] and _either_person(tokens):
        entry["person"], final = None, True
        entry["missing"].insert(0, "person")
    if entry["amount"] is None:
        entry["missing"].insert(0, "amount")
    result = _result("entries", lang, entries=[entry])
    if unsure:
        result["unsure"] = True
    if final:
        result["final"] = True
    return result
