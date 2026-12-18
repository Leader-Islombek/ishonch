"""
Accurate Uzbek Latin -> Uzbek Cyrillic transliterator.

Used to keep Uzbek Cyrillic (`uz-cyrl`) complete and consistent across UI strings
and seeded educational content while preserving format placeholders (%(key)s, {var}),
HTML tags, URLs, and Latin brand identifiers like ISHONCH / Wi-Fi / SMS / PIN / CVV.
"""
import re

# Preserve placeholders, HTML tags, URLs, emails, and technical acronyms
_PROTECTED_RE = re.compile(
    r"(%\([a-zA-Z0-9_]+\)[sdif]|"
    r"\{[a-zA-Z0-9_.:!-]+\}|"
    r"<[^>]+>|"
    r"https?://\S+|"
    r"\b[\w.-]+@[\w.-]+\.\w+\b|"
    r"\b(?:ISHONCH|Wi-Fi|SMS|PIN|CVV|OTP|HTTPS|HTTP|URL|Google|Telegram|Android|iOS|App Store|Play Market|Google Play|MyGov|OneID|UZS|Demo Pay|Ishonch Demo Pay|Demo Bank|DII|PWA|HTMX)\b)"
)

_APOSTROPHES = "\u2018\u2019\u02bc\u02bb'`´"

# Special whole-word overrides for natural Uzbek Cyrillic orthography
_WORD_OVERRIDES = {
    "o'zbekcha": "ўзбекча",
    "o‘zbekcha": "ўзбекча",
    "O'zbekcha": "Ўзбекча",
    "O‘zbekcha": "Ўзбекча",
    "O'zbekiston": "Ўзбекистон",
    "O‘zbekiston": "Ўзбекистон",
    "o'zbekiston": "ўзбекистон",
    "o‘zbekiston": "ўзбекистон",
    "Toshkent": "Тошкент",
    "toshkent": "тошкент",
    "bilan": "билан",
    "uchun": "учун",
    "email": "электрон почта",
    "Email": "Электрон почта",
}

_SINGLE_MAP = {
    "A": "А", "a": "а",
    "B": "Б", "b": "б",
    "D": "Д", "d": "д",
    "F": "Ф", "f": "ф",
    "G": "Г", "g": "г",
    "H": "Ҳ", "h": "ҳ",
    "I": "И", "i": "и",
    "J": "Ж", "j": "ж",
    "K": "К", "k": "к",
    "L": "Л", "l": "л",
    "M": "М", "m": "м",
    "N": "Н", "n": "н",
    "O": "О", "o": "о",
    "P": "П", "p": "п",
    "Q": "Қ", "q": "қ",
    "R": "Р", "r": "р",
    "S": "С", "s": "с",
    "T": "Т", "t": "т",
    "U": "У", "u": "у",
    "V": "В", "v": "в",
    "X": "Х", "x": "х",
    "Y": "Й", "y": "й",
    "Z": "З", "z": "з",
}


def _apply_case(src: str, cyrl_lower: str) -> str:
    if src.isupper() and len(src) > 1:
        return cyrl_lower.upper()
    if src[0].isupper():
        return cyrl_lower[0].upper() + cyrl_lower[1:]
    return cyrl_lower


def _translit_word(word: str) -> str:
    if word in _WORD_OVERRIDES:
        return _WORD_OVERRIDES[word]

    out = []
    i = 0
    n = len(word)
    while i < n:
        ch = word[i]
        nxt = word[i + 1] if i + 1 < n else ""
        pair = ch + nxt
        pair_l = pair.lower()

        # O‘ / G‘ (letter + apostrophe)
        if ch.lower() == "o" and nxt in _APOSTROPHES:
            out.append("Ў" if ch.isupper() else "ў")
            i += 2
            continue
        if ch.lower() == "g" and nxt in _APOSTROPHES:
            out.append("Ғ" if ch.isupper() else "ғ")
            i += 2
            continue

        # Digraphs: sh, ch, yo, yu, ya, ye, ts
        if pair_l == "sh":
            out.append("Ш" if ch.isupper() else "ш")
            i += 2
            continue
        if pair_l == "ch":
            out.append("Ч" if ch.isupper() else "ч")
            i += 2
            continue
        if pair_l == "yo":
            out.append("Ё" if ch.isupper() else "ё")
            i += 2
            continue
        if pair_l == "yu":
            out.append("Ю" if ch.isupper() else "ю")
            i += 2
            continue
        if pair_l == "ya":
            out.append("Я" if ch.isupper() else "я")
            i += 2
            continue
        if pair_l == "ye":
            out.append("Е" if ch.isupper() else "е")
            i += 2
            continue
        if pair_l == "ts":
            # In Uzbek loanwords (e.g., aksiya vs tsirk)
            out.append("Ц" if ch.isupper() else "ц")
            i += 2
            continue

        # E at word start or after vowel/apostrophe -> Э, otherwise Е
        if ch.lower() == "e":
            prev = word[i - 1].lower() if i > 0 else ""
            if i == 0 or prev in ("a", "e", "i", "o", "u") or prev in _APOSTROPHES:
                out.append("Э" if ch.isupper() else "э")
            else:
                out.append("Е" if ch.isupper() else "е")
            i += 1
            continue

        # Tutuq belgisi inside a word -> ъ
        if ch in _APOSTROPHES:
            if 0 < i < n - 1 and word[i - 1].isalpha() and word[i + 1].isalpha():
                out.append("ъ")
            else:
                out.append(ch)
            i += 1
            continue

        out.append(_SINGLE_MAP.get(ch, ch))
        i += 1

    return "".join(out)


def _translit_plain(segment: str) -> str:
    # Split into word-like tokens (letters + apostrophes) vs punctuation/spaces
    token_re = re.compile(r"[A-Za-z" + re.escape(_APOSTROPHES) + r"]+")
    return token_re.sub(lambda m: _translit_word(m.group(0)), segment)


def latin_to_cyrillic(text: str) -> str:
    """Convert Uzbek Latin text to Uzbek Cyrillic while protecting tags & placeholders."""
    if not text:
        return text
    parts = _PROTECTED_RE.split(text)
    result = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            result.append(part)
        else:
            result.append(_translit_plain(part))
    return "".join(result)
