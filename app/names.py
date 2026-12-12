"""Match a spoken name to a saved worker or vendor.

Chrome in hi-IN mode writes "रमेश" while the saved worker is "Ramesh", so names
are compared by a rough phonetic key built from a simple transliteration.
Devanagari and Telugu share the same Unicode layout, so one table covers both.
"""

import json
import re

from .lexicon import HONORIFIC, norm

_CONSONANTS = {
    0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "ng",
    0x1A: "ch", 0x1B: "chh", 0x1C: "j", 0x1D: "jh", 0x1E: "ny",
    0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n",
    0x24: "t", 0x25: "th", 0x26: "d", 0x27: "dh", 0x28: "n", 0x29: "n",
    0x2A: "p", 0x2B: "ph", 0x2C: "b", 0x2D: "bh", 0x2E: "m",
    0x2F: "y", 0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "l",
    0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h",
}
_VOWELS = {
    0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ii", 0x09: "u", 0x0A: "uu",
    0x0B: "ri", 0x0E: "e", 0x0F: "e", 0x10: "ai", 0x11: "o", 0x12: "o",
    0x13: "o", 0x14: "au",
}
_MATRAS = {
    0x3E: "aa", 0x3F: "i", 0x40: "ii", 0x41: "u", 0x42: "uu", 0x43: "ri",
    0x45: "e", 0x46: "e", 0x47: "e", 0x48: "ai", 0x49: "o", 0x4A: "o",
    0x4B: "o", 0x4C: "au",
}
_VIRAMA = 0x4D
_NASAL = (0x01, 0x02)
_VISARGA = 0x03


def transliterate(text: str) -> str:
    """Rough Devanagari/Telugu -> Roman, good enough for comparing names."""
    out = []
    pending_a = False   # consonant waiting for its inherent vowel
    telugu = False

    def flush(end_of_word: bool):
        nonlocal pending_a
        # Hindi drops the final inherent "a" (रमेश -> ramesh); Telugu keeps it.
        if pending_a and (telugu or not end_of_word):
            out.append("a")
        pending_a = False

    for ch in norm(text):
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            off, telugu = cp - 0x0900, False
        elif 0x0C00 <= cp <= 0x0C7F:
            off, telugu = cp - 0x0C00, True
        else:
            flush(end_of_word=True)
            out.append(ch)
            continue

        if off in _CONSONANTS:
            flush(end_of_word=False)
            out.append(_CONSONANTS[off])
            pending_a = True
        elif off in _MATRAS:
            out.append(_MATRAS[off])
            pending_a = False
        elif off == _VIRAMA:
            pending_a = False
        elif off in _VOWELS:
            flush(end_of_word=False)
            out.append(_VOWELS[off])
        elif off in _NASAL:
            flush(end_of_word=False)
            out.append("n")
        elif off == _VISARGA:
            flush(end_of_word=False)
            out.append("h")
    flush(end_of_word=True)
    return "".join(out)


def name_key(name: str) -> str:
    """Phonetic key: Ramesh, ramesh, रमेश and రమేష్ all give the same key."""
    s = transliterate(name).lower()
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"),
                 ("ph", "f"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks")):
        s = s.replace(a, b)
    # Spelling of "a" and "h" varies most between scripts, so drop them after the first letter.
    s = s[:1] + s[1:].replace("h", "").replace("a", "")
    return re.sub(r"(.)\1+", r"\1", s)


def clean_name(name: str | None) -> str:
    """Drop honorifics: "Ramesh bhai" -> "Ramesh"."""
    if not name:
        return ""
    return " ".join(w for w in name.split() if norm(w) not in HONORIFIC)


def _aliases(record: dict) -> list[str]:
    raw = record.get("aliases") or []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = []
    return [a for a in raw if isinstance(a, str) and a.strip()]


def exact_match(name: str | None, records: list[dict]) -> dict | None:
    """The record whose name or alias is exactly this name (ignoring case and honorifics)."""
    spoken = clean_name(name).casefold()
    if not spoken:
        return None
    for record in records or []:
        for candidate in [record.get("name", ""), *_aliases(record)]:
            if clean_name(candidate).casefold() == spoken:
                return record
    return None


def match_name(name: str | None, records: list[dict]) -> dict | None:
    """Return the worker/vendor record this spoken name refers to, or None.

    Tries, in order: same name or alias (ignoring case and honorifics), same
    phonetic key, then a unique record whose name starts with the spoken words
    ("Balaji" -> "Balaji Traders").
    """
    spoken = clean_name(name)
    if not spoken or not records:
        return None
    key = name_key(spoken)

    for record in records:
        for candidate in [record.get("name", ""), *_aliases(record)]:
            if clean_name(candidate).casefold() == spoken.casefold():
                return record
    if key:
        for record in records:
            for candidate in [record.get("name", ""), *_aliases(record)]:
                if name_key(clean_name(candidate)) == key:
                    return record

    # Looser: consonants only ("ट्रेडर्स" sounds like "treders", not "traders").
    # Only trusted when exactly one record fits, so Raju and Raja never get mixed up.
    skeleton = consonant_key(spoken)
    if len(skeleton) >= 2:
        hits = [r for r in records
                if any(consonant_key(clean_name(c)) == skeleton
                       for c in [r.get("name", ""), *_aliases(r)])]
        if len(hits) == 1:
            return hits[0]

    spoken_words = [name_key(w) for w in spoken.split()]
    prefix_hits = []
    for record in records:
        words = [name_key(w) for w in clean_name(record.get("name", "")).split()]
        if len(words) > len(spoken_words) and words[:len(spoken_words)] == spoken_words:
            prefix_hits.append(record)
    return prefix_hits[0] if len(prefix_hits) == 1 else None


def consonant_key(name: str) -> str:
    key = name_key(name)
    return key[:1] + re.sub(r"[aeiouy]", "", key[1:])
