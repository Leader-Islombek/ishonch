"""Extract all gettext strings across templates and apps for 3-language catalog checks."""
import json
import pathlib
import re

BASE = pathlib.Path(__file__).resolve().parent.parent


def extract_all() -> list[str]:
    strings: set[str] = set()
    for p in list(BASE.glob("templates/**/*.html")) + list(BASE.glob("templates/**/*.txt")) + list(BASE.glob("apps/**/*.py")):
        text = p.read_text(encoding="utf-8")
        # {% trans "..." %} or {% trans '...' %}
        for m in re.finditer(r"""\{%\s*trans\s+(["'])(.+?)\1\s*%\}""", text):
            strings.add(m.group(2))
        # {% blocktrans ... %}...{% endblocktrans %}
        for m in re.finditer(r"""\{%\s*blocktrans[^%]*%\}(.*?)\{%\s*endblocktrans\s*%\}""", text, re.S):
            s = re.sub(r"\{\{\s*(\w+)\s*\}\}", r"%(\1)s", m.group(1))
            strings.add(s)
        # _("...") or _('...')
        for m in re.finditer(r"""(?<![\w])_\(\s*(["'])(.+?)\1\s*\)""", text):
            strings.add(m.group(2))
    return sorted(strings)


if __name__ == "__main__":
    items = extract_all()
    out = BASE / "i18n" / "_extracted.json"
    out.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Extracted {len(items)} strings -> {out}")
