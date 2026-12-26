"""Runtime translation (English source text -> Russian). Pure Python, no Pygame imports.

All game code and data are written in English. The active language is applied at the moment
text is drawn, so switching works instantly, even in the middle of a level.

data/lang/ru.json holds:
  "texts":  English -> Russian. A key may contain placeholders: {n...} matches a number,
            any other name matches any text, which is then translated too.
            The translation can ask for a grammatical form: {a:gen}, {b:to}.
  "forms":  Russian base form -> inflected form, per form name.
  "same":   strings that look the same in both languages (ESTA, K-ETA...).
"""

import json
import locale
import os
import re
from typing import Dict, List, Optional, Pattern, Tuple

from game.systems.web import IS_WEB, browser_language

LANGUAGES: Tuple[str, ...] = ("en", "ru")
_PLACEHOLDER = re.compile(r"\{(\w+)(?::(\w+))?\}")
_SEPARATORS: Tuple[str, ...] = ("   •   ", "  •  ", "   |   ", "  |  ", "  ←  ")
_CACHE_LIMIT = 4000

_language: str = "en"
_exact: Dict[str, Tuple[str, str]] = {}
_patterns: List[Tuple[Pattern[str], str, str]] = []
_forms: Dict[str, Dict[str, str]] = {}
_cache: Dict[str, str] = {}


def load_translations(data_dir: str) -> None:
    """Load data/lang/ru.json. If it is missing or broken, the game simply stays in English."""
    _exact.clear()
    _patterns.clear()
    _forms.clear()
    _cache.clear()
    try:
        with open(os.path.join(data_dir, "lang", "ru.json"), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return
    for text in raw.get("same", []):
        _exact[text.casefold()] = (text, text)
    for form, table in raw.get("forms", {}).items():
        _forms[form] = {k.casefold(): v for k, v in table.items()}
    keys = []
    for src, dst in raw.get("texts", {}).items():
        if _PLACEHOLDER.search(src):
            keys.append((src, dst))
        else:
            _exact[src.casefold()] = (src, dst)
    # The most specific pattern (most literal characters) wins
    keys.sort(key=lambda kv: -len(_PLACEHOLDER.sub("", kv[0])))
    for src, dst in keys:
        regex, pos = "", 0
        for m in _PLACEHOLDER.finditer(src):
            regex += re.escape(src[pos : m.start()])
            body = r"-?[\d,]+" if m.group(1).startswith("n") else r".+?"
            regex += f"(?P<{m.group(1)}>{body})"
            pos = m.end()
        regex += re.escape(src[pos:])
        _patterns.append((re.compile(regex, re.IGNORECASE), src, dst))


def set_language(lang: str) -> None:
    """Switch the active language ('en' or 'ru')."""
    global _language
    _language = lang if lang in LANGUAGES else "en"


def get_language() -> str:
    """Return the active language code."""
    return _language


def default_language() -> str:
    """Pick Russian on Russian and Kazakh systems, English everywhere else."""
    if IS_WEB:
        return "ru" if browser_language().lower().startswith(("ru", "kk")) else "en"
    try:
        name = (locale.getlocale()[0] or "").lower()
    except (ValueError, TypeError):
        name = ""
    return "ru" if name.startswith(("ru", "kk", "kaz")) else "en"


def tr(text: str) -> str:
    """Translate text into the active language; unknown text (e.g. people's names) is unchanged."""
    if _language == "en" or not text:
        return text
    if text not in _cache:
        if len(_cache) > _CACHE_LIMIT:
            _cache.clear()
        found = translate_ru(text)
        _cache[text] = text if found is None else found
    return _cache[text]


def translate_ru(text: str) -> Optional[str]:
    """Return the Russian text, or None when there is no translation for it."""
    hit = _exact.get(text.casefold())
    if hit is not None:
        return _match_case(text, hit[0], hit[1])

    if "\n" in text:
        return _join(text, "\n")
    separator = next((sep for sep in _SEPARATORS if sep in text), "")
    for regex, src, dst in _patterns:
        # A line of independent parts is translated part by part, unless a phrase covers it whole
        m = regex.fullmatch(text) if separator in src else None
        if m:
            values = m.groupdict()
            return _match_case(text, src, _PLACEHOLDER.sub(lambda p: _fill(p, values), dst))

    if separator:
        return _join(text, separator)
    if ", " in text:
        parts = [translate_ru(p) for p in text.split(", ")]
        if all(p is not None for p in parts):
            return ", ".join(p for p in parts if p is not None)
    return None


def _join(text: str, sep: str) -> str:
    return sep.join(translate_ru(p) or p for p in text.split(sep))


def _fill(placeholder: "re.Match[str]", values: Dict[str, str]) -> str:
    raw = values[placeholder.group(1)]
    value = translate_ru(raw) or raw
    form = placeholder.group(2)
    if form:
        value = _forms.get(form, {}).get(value.casefold(), value)
    return value


def _match_case(text: str, key: str, result: str) -> str:
    """'GERMANY' -> 'ГЕРМАНИЯ', although the dictionary only holds 'Germany'."""
    if text != text.upper() or not any(ch.isalpha() for ch in text):
        return result
    key = _PLACEHOLDER.sub("", key)
    if any(ch.islower() for ch in key) or sum(ch.isalpha() for ch in key) > 6:
        return result.upper()
    return result
