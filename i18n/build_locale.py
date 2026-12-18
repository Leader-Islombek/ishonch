"""
Build and compile Django .po and .mo locale catalogs for all three ISHONCH languages:
  - locale/uz/LC_MESSAGES/django.(po|mo)
  - locale/uz_Cyrl/LC_MESSAGES/django.(po|mo)
  - locale/ru/LC_MESSAGES/django.(po|mo)

Uses polib so no external GNU gettext binary is required on Windows or Vercel.
"""
import pathlib
import re
import sys

import polib

BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from apps.core.translit import latin_to_cyrillic  # noqa: E402
from i18n.ru_translations import RU_TRANSLATIONS  # noqa: E402


def _extract_msgids() -> list[str]:
    strings: set[str] = set()
    files = (
        list(BASE_DIR.glob("templates/**/*.html"))
        + list(BASE_DIR.glob("templates/**/*.txt"))
        + list(BASE_DIR.glob("apps/**/*.py"))
    )
    for path in files:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"""\{%\s*trans\s+(["'])(.+?)\1\s*%\}""", text):
            strings.add(m.group(2))
        for m in re.finditer(
            r"""\{%\s*blocktrans([^%]*)%\}(.*?)\{%\s*endblocktrans\s*%\}""", text, re.S
        ):
            opts = m.group(1)
            body = m.group(2)
            if "trimmed" in opts:
                body = " ".join(line.strip() for line in body.strip().splitlines())
            body = re.sub(r"\{\{\s*(\w+)\s*\}\}", r"%(\1)s", body)
            # Django escapes literal % in blocktrans as %%
            body_escaped = re.sub(r"%(?!\(\w+\)s)", "%%", body)
            strings.add(body_escaped)
        for m in re.finditer(r"""(?<![\w])_\(\s*(["'])(.+?)\1\s*\)""", text):
            strings.add(m.group(2))
    return sorted(strings)


def _write_catalog(locale_dir: str, lang_code: str, entries: list[tuple[str, str]]):
    out_dir = BASE_DIR / "locale" / locale_dir / "LC_MESSAGES"
    out_dir.mkdir(parents=True, exist_ok=True)
    po = polib.POFile()
    po.metadata = {
        "Project-Id-Version": "ISHONCH 1.0",
        "Language": lang_code,
        "MIME-Version": "1.0",
        "Content-Type": "text/plain; charset=UTF-8",
        "Content-Transfer-Encoding": "8bit",
    }
    for msgid, msgstr in entries:
        po.append(polib.POEntry(msgid=msgid, msgstr=msgstr))
    po.save(str(out_dir / "django.po"))
    po.save_as_mofile(str(out_dir / "django.mo"))


def build_all():
    msgids = _extract_msgids()
    missing_ru = [s for s in msgids if s not in RU_TRANSLATIONS]
    if missing_ru:
        print(f"ERROR: {len(missing_ru)} strings missing Russian translations:")
        for s in missing_ru:
            print("  -", repr(s))
        sys.exit(1)

    uz_entries = [(s, s) for s in msgids]
    cyrl_entries = [(s, latin_to_cyrillic(s)) for s in msgids]
    ru_entries = [(s, RU_TRANSLATIONS[s]) for s in msgids]

    _write_catalog("uz", "uz", uz_entries)
    _write_catalog("uz_Cyrl", "uz-cyrl", cyrl_entries)
    _write_catalog("ru", "ru", ru_entries)
    print(f"Compiled {len(msgids)} strings across uz, uz_Cyrl, and ru successfully!")


if __name__ == "__main__":
    build_all()
