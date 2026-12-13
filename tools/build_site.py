#!/usr/bin/env python3
"""Сборка сайта: drop/ -> site/.

Копирует все HTML-интерактивы из drop/ в site/ и генерирует
index.html — автооглавление со ссылками на каждый интерактив.
Запускается локально (deploy.bat) и в GitHub Actions перед деплоем.
"""
import html
import re
import shutil
import sys
from pathlib import Path

# Консоль Windows может быть не в UTF-8 — форсируем, чтобы не ловить кракозябры
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DROP = ROOT / "drop"
SITE = ROOT / "site"

FAVICON = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E"
    "%3Ctext y='.9em' font-size='90'%3E%F0%9F%A7%A9%3C/text%3E%3C/svg%3E"
)

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#DDD6FE">
<link rel="icon" href="{favicon}">
<title>Интерактивы · оглавление</title>
<style>
  :root{{--cream:#FFFDF7;--lav:#DDD6FE;--yellow:#FEF08A;}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{
    font-family:ui-rounded,"SF Pro Rounded","Segoe UI",system-ui,sans-serif;
    background:var(--lav);color:#000;min-height:100vh;
    display:flex;justify-content:center;padding:24px 14px;
  }}
  .wrap{{width:100%;max-width:480px}}
  h1{{font-size:clamp(26px,8vw,34px);font-weight:900;letter-spacing:-.5px;margin-bottom:16px}}
  h1 .mark{{background:var(--yellow);border:3px solid #000;border-radius:12px;padding:0 10px;
    box-shadow:4px 4px 0 #000;display:inline-block;transform:rotate(-2deg)}}
  .card{{
    display:flex;align-items:center;gap:12px;text-decoration:none;color:#000;
    background:var(--cream);border:3px solid #000;border-radius:16px;
    box-shadow:5px 5px 0 #000;padding:14px 16px;margin-bottom:14px;font-weight:900;
    transition:all .08s ease;
  }}
  .card:active{{transform:translate(4px,4px);box-shadow:1px 1px 0 #000}}
  .card .ico{{font-size:24px}}
  .card .name{{font-size:16px;line-height:1.25}}
  .card .file{{display:block;font-size:11px;font-weight:700;opacity:.55;margin-top:2px}}
  .empty{{font-weight:800;opacity:.6}}
  .hint{{margin-top:18px;font-size:12px;font-weight:700;opacity:.5;line-height:1.5}}
</style>
</head>
<body>
<div class="wrap">
  <h1><span class="mark">Интерактивы</span></h1>
  {cards}
  <p class="hint">Всего интерактивов: {count}. Новые файлы кладутся в папку drop/ и попадают сюда после деплоя.</p>
</div>
</body>
</html>
"""

CARD_TEMPLATE = (
    '<a class="card" href="{href}">'
    '<span class="ico">{icon}</span>'
    '<span class="name">{title}<span class="file">{filename}</span></span>'
    '</a>'
)

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)

# Иконка подбирается по ключевым словам в названии файла
ICONS = [
    ("дроб", "🍕"), ("делен", "➗"), ("умнож", "✖️"),
    ("слож", "➕"), ("вычит", "➖"), ("квадр", "📐"),
    ("процен", "💯"), ("геометр", "📏"), ("задач", "🧠"),
    ("тест", "🎯"), ("квиз", "🎯"), ("игр", "🎲"),
]
DEFAULT_ICON = "🧩"


def extract_title(text: str, filename: str) -> str:
    m = TITLE_RE.search(text)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        if title:
            return title
    return filename


def pick_icon(filename: str) -> str:
    low = filename.lower()
    for key, icon in ICONS:
        if key in low:
            return icon
    return DEFAULT_ICON


def main() -> int:
    if not DROP.exists():
        print(f"[!] Папка {DROP} не найдена")
        return 1

    SITE.mkdir(exist_ok=True)

    # Чистим старую сборку (кроме служебных файлов)
    for item in SITE.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    pages = []
    for src in sorted(DROP.glob("*.html")):
        dest = SITE / src.name
        shutil.copy2(src, dest)
        text = src.read_text(encoding="utf-8", errors="replace")
        pages.append({
            "filename": src.name,
            "title": extract_title(text, src.stem),
            "icon": pick_icon(src.stem),
        })
        print(f"  + {src.name}")

    for src in sorted(DROP.glob("*.htm")):
        dest = SITE / src.name
        shutil.copy2(src, dest)
        pages.append({"filename": src.name, "title": src.stem, "icon": DEFAULT_ICON})
        print(f"  + {src.name}")

    if pages:
        cards = "\n  ".join(
            CARD_TEMPLATE.format(
                href=html.escape(p["filename"]),
                icon=p["icon"],
                title=html.escape(p["title"]),
                filename=html.escape(p["filename"]),
            )
            for p in pages
        )
    else:
        cards = '<p class="empty">Пока пусто — положи HTML-файл в папку drop/</p>'

    index = INDEX_TEMPLATE.format(
        favicon=FAVICON, cards=cards, count=len(pages)
    )
    (SITE / "index.html").write_text(index, encoding="utf-8")
    print(f"  + index.html (оглавление, {len(pages)} шт.)")
    print(f"[ok] Сайт собран: {SITE} ({len(pages)} интерактивов)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
