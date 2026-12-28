#!/usr/bin/env python3
"""Сборка сайта: drop/ -> site/.

Копирует все HTML-интерактивы из drop/ в site/ и генерирует index.html —
каталог-хаб: группировка по классам, карточки по темам, тап -> квиз.
Страница работает и внутри Telegram (Mini App), и в обычном браузере.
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
ASSETS = ROOT / "assets"
BASE_URL = "https://kurale.github.io/qwentelegram"
OG_IMAGE = f"{BASE_URL}/og-cover.png"  # 1200x630, рендерится из assets/og_cover.html (headless Edge)

# Счётчик посещений: положи ID счётчика (только цифры) в config/metrica_id.txt —
# и сборка добавит Метрику на все страницы. Файла нет — инъекции не будет.
METRICA_FILE = ROOT / "config" / "metrica_id.txt"

METRICA_SNIPPET = """<script type="text/javascript">
  (function(m,e,t,r,i,k,a){m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
  m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)})
  (window, document, "script", "https://mc.yandex.ru/metrika/tag.js", "ym");
  ym({mid}, "init", { clickmap:true, trackLinks:true, accurateTrackBounce:true, webvisor:false });
</script>"""

FAVICON = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E"
    "%3Ctext y='.9em' font-size='90'%3E%F0%9F%A7%A9%3C/text%3E%3C/svg%3E"
)

CATALOG_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
<meta name="theme-color" content="#DDD6FE">
<link rel="icon" href="{favicon}">
<title>Интерактивы · Математика</title>
<meta property="og:type" content="website">
<meta property="og:title" content="Интерактивы · Математика · Ручка решает">
<meta property="og:description" content="Каталог тренажёров и уроков по математике: дроби, деление, смешанные числа, единицы площади. Играй прямо в Telegram.">
<meta property="og:url" content="{base_url}/">
<meta property="og:image" content="{og_image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="tickets.js"></script>
<style>
  :root{{--cream:#FFFDF7;--ink:#000000;--white:#FFFFFF;
    --yellow:#FEF08A;--mint:#A7F3D0;--lav:#DDD6FE;
    --red:#FF6B6B;--cyan:#4ECDC4;--orange:#FB923C;}}
  *{{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}}
  html,body{{height:100%}}
  body{{
    font-family:ui-rounded,"SF Pro Rounded","Segoe UI",system-ui,sans-serif;
    color:var(--ink);background:#DDD6FE;
    background-image:linear-gradient(rgba(0,0,0,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(0,0,0,.07) 1px,transparent 1px);
    background-size:28px 28px;
    display:flex;justify-content:center;
    -webkit-user-select:none;user-select:none;
  }}
  #app{{
    position:relative;width:100%;max-width:480px;min-height:100vh;min-height:100dvh;
    background:var(--cream);
    background-image:radial-gradient(rgba(0,0,0,.09) 1.5px,transparent 1.6px);
    background-size:22px 22px;
    padding:calc(14px + env(safe-area-inset-top)) 14px calc(16px + env(safe-area-inset-bottom));
  }}
  @media (min-width:520px){{ #app{{border-left:3px solid #000;border-right:3px solid #000}} }}
  h1{{font-size:clamp(28px,8vw,36px);font-weight:900;letter-spacing:-.5px;line-height:1.05;margin-bottom:6px}}
  h1 .mark{{display:inline-block;background:var(--yellow);border:3px solid #000;border-radius:12px;
    padding:0 10px;box-shadow:4px 4px 0 #000;transform:rotate(-2deg)}}
  .sub{{font-size:13px;font-weight:800;opacity:.6;margin-bottom:18px}}
  .grade-head{{
    display:inline-flex;align-items:center;gap:6px;
    border:3px solid #000;border-radius:12px;background:var(--lav);
    padding:4px 12px;font-weight:900;font-size:14px;box-shadow:3px 3px 0 #000;
    margin-bottom:12px;
  }}
  .grade-sec{{margin-bottom:24px;animation:fadeUp .4s both}}
  .grade-sum{{
    list-style:none;display:flex;align-items:center;gap:8px;
    cursor:pointer;margin-bottom:12px;-webkit-tap-highlight-color:transparent;
  }}
  .grade-sum::-webkit-details-marker{{display:none}}
  .grade-sum .grade-head{{margin-bottom:0}}
  .chev{{font-size:15px;font-weight:900;opacity:.35;transition:transform .18s ease}}
  details[open]>.grade-sum .chev{{transform:rotate(180deg)}}
  .card{{
    display:flex;align-items:center;gap:12px;text-decoration:none;color:#000;
    background:var(--white);border:3px solid #000;border-radius:16px;
    box-shadow:5px 5px 0 #000;padding:13px 14px;margin-bottom:12px;
    transition:all .08s ease;
  }}
  .card:active{{transform:translate(4px,4px);box-shadow:1px 1px 0 #000}}
  .card .ico{{
    flex:0 0 44px;height:44px;display:flex;align-items:center;justify-content:center;
    font-size:24px;background:var(--yellow);border:3px solid #000;border-radius:12px;
  }}
  .card:nth-child(3n) .ico{{background:var(--mint)}}
  .card:nth-child(3n+1) .ico{{background:var(--lav)}}
  .card .name{{font-size:15px;font-weight:900;line-height:1.25}}
  .card .topic{{
    display:inline-block;margin-top:4px;font-size:11px;font-weight:800;
    border:2px solid #000;border-radius:8px;background:var(--cream);
    padding:1px 7px;opacity:.85;
  }}
  .card .arr{{margin-left:auto;font-size:20px;font-weight:900;opacity:.35}}
  .empty{{
    background:var(--white);border:3px dashed #000;border-radius:16px;
    padding:16px;font-weight:800;opacity:.65;text-align:center;
  }}
  .hint{{margin-top:8px;font-size:11.5px;font-weight:700;opacity:.5;line-height:1.5;text-align:center}}
  .qrt-cat{{
    width:max-content;max-width:100%;margin:0 0 16px;display:block;
    background:var(--yellow);border:3px solid #000;border-radius:12px;box-shadow:3px 3px 0 #000;
    padding:7px 12px;font-size:12.5px;font-weight:900;cursor:pointer;
    -webkit-tap-highlight-color:transparent;transition:all .07s ease;
  }}
  .qrt-cat:active{{transform:translate(2px,2px);box-shadow:1px 1px 0 #000}}
  .qrt-cat[hidden]{{display:none}}
  .grade-note{{
    width:max-content;max-width:100%;margin:6px auto 0;text-align:center;
    font-size:11px;font-weight:800;color:#166534;
    background:var(--mint);border:2px solid #000;border-radius:10px;
    padding:4px 12px;box-shadow:2px 2px 0 #000;
  }}
  @keyframes fadeUp{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
</style>
</head>
<body>
<div id="app">
  <h1><span class="mark">Интерактивы</span></h1>
  <div class="sub">Математика · выбирай тему и играй 🧩</div>
  <div class="qrt-cat" id="qrtCatBadge" hidden></div>
  {sections}
  <p class="hint">Всего интерактивов: {count}. Новые появляются здесь автоматически.</p>
</div>
<script>
  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {{
    tg.ready(); tg.expand();
    tg.setHeaderColor && tg.setHeaderColor('#DDD6FE');
    tg.setBackgroundColor && tg.setBackgroundColor('#DDD6FE');
    tg.disableVerticalSwipes && tg.disableVerticalSwipes();
    /* Deep-link из анонсов: t.me/bot?startapp=<имя> открывает каталог
       с параметром — сразу прыгаем на нужный интерактив. Telegram пропускает
       в startapp только буквы/цифры/_/- (точку нельзя), так что «.html»
       дописываем сами; параметры со старым форматом «<имя>.html» тоже понимаем. */
    const sp = tg.initDataUnsafe && tg.initDataUnsafe.start_param;
    if (sp && /^[A-Za-z0-9_-]+(\\.html)?$/.test(sp)) {{
      location.replace(sp.endsWith('.html') ? sp : sp + '.html');
    }}
    tg.BackButton && tg.BackButton.hide(); /* каталог — корень: кнопки «Назад» быть не должно */
  }}
  // Активная карточка — при возврате назад подсветим, откуда ушли
  document.querySelectorAll('.card').forEach(a => {{
    a.addEventListener('click', () => {{
      try{{ tg && tg.HapticFeedback && tg.HapticFeedback.impactOccurred('light'); }}catch(e){{}}
    }});
  }});
  // Кошелёк билетов: показываем баланс, тап — модалка обмена у папы
  try {{
    if (window.QRT && QRT.balance() > 0) {{
      const b = document.getElementById('qrtCatBadge');
      if (b) {{
        b.hidden = false;
        b.textContent = '🎟 ' + QRT.balance() + ' в кошельке — обменяй у папы!';
        b.addEventListener('click', () => {{ try {{ QRT.open(); }} catch(e) {{}} }});
      }}
    }}
  }} catch(e) {{}}
</script>
</body>
</html>
"""

GRADE_TEMPLATE = """<details class="grade-sec" style="animation-delay:{delay}ms" open>
  <summary class="grade-sum"><span class="grade-head">🎓 {grade} КЛАСС</span><span class="chev">▾</span></summary>
  {cards}
  {note}
</details>"""

GAME_TEMPLATE = """<details class="grade-sec" style="animation-delay:{delay}ms" open>
  <summary class="grade-sum"><span class="grade-head">🎮 ИГРЫ</span><span class="chev">▾</span></summary>
  {cards}
  {note}
</details>"""

POLL_TEMPLATE = """<details class="grade-sec" style="animation-delay:{delay}ms" open>
  <summary class="grade-sum"><span class="grade-head">🗳 ГОЛОСОВАНИЕ</span><span class="chev">▾</span></summary>
  {cards}
  {note}
</details>"""

CARD_TEMPLATE = (
    '<a class="card" href="{href}">'
    '<span class="ico">{icon}</span>'
    '<span class="name">{title}<br><span class="topic">{topic}</span></span>'
    '<span class="arr">➔</span>'
    '</a>'
)

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
TOPIC_RE = re.compile(r"const\s+TOPIC\s*=\s*'([^']+)'")
GRADE_RE = re.compile(r"GRADE\s*=\s*(\d+)")
CATEGORY_RE = re.compile(r"const\s+CATEGORY\s*=\s*'([^']+)'")

# Иконка подбирается по ключевым словам в теме/имени файла
ICONS = [
    ("голосов", "🗳"), ("ягодн", "🫐"), ("масс", "⚖️"), ("врем", "⏰"), ("уравн", "🟰"), ("угл", "📐"),
    ("дроб", "🍕"), ("делен", "➗"), ("умнож", "✖️"),
    ("слож", "➕"), ("вычит", "➖"), ("квадр", "📐"),
    ("процен", "💯"), ("геометр", "📏"), ("задач", "🧠"),
    ("тест", "🎯"), ("квиз", "🎯"), ("игр", "🎲"),
]
DEFAULT_ICON = "🧩"

# Сноска под секцией класса в каталоге (класс без записи — без сноски)
GRADE_NOTES = {4: "🌱 Новинка: первые задачи для 4 класса!"}


def extract_title(text: str, filename: str) -> str:
    m = TITLE_RE.search(text)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        if title:
            return title
    return filename


def extract_topic(text: str, title: str, stem: str) -> str:
    m = TOPIC_RE.search(text)
    if m and m.group(1).strip():
        return m.group(1).strip()
    # «Сравнение дробей · 5 класс» -> «Сравнение дробей»
    return title.split("·")[0].strip() or stem


def extract_grade(text: str) -> int | None:
    m = GRADE_RE.search(text)
    return int(m.group(1)) if m else None


def extract_category(text: str) -> str:
    m = CATEGORY_RE.search(text)
    return m.group(1).strip().lower() if m and m.group(1).strip() else "quiz"


def pick_icon(topic: str, stem: str, title: str = "") -> str:
    low = (topic + " " + title + " " + stem).lower()
    for key, icon in ICONS:
        if key in low:
            return icon
    return DEFAULT_ICON


def og_metas(title: str, description: str, filename: str) -> str:
    """Open Graph-теги: из них Telegram собирает карточку link preview."""
    url = f"{BASE_URL}/{filename}" if filename else BASE_URL + "/"
    return (
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:title" content="{html.escape(title)}">\n'
        f'<meta property="og:description" content="{html.escape(description)}">\n'
        f'<meta property="og:url" content="{url}">\n'
        f'<meta property="og:image" content="{OG_IMAGE}">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
    )


def inject_og(page: str, metas: str) -> str:
    """Вставляем OG-теги перед </head>; если головы нет — не трогаем страницу."""
    if "</head>" not in page.lower():
        return page
    idx = page.lower().index("</head>")
    return page[:idx] + metas + page[idx:]


# Системная кнопка «Назад» в шапке Telegram: всегда видима, ведёт в каталог.
# Страницы со своей логикой BackButton (содержат "BackButton") не трогаем —
# так будущие самостоятельные страницы получают кнопку автоматически.
BACK_SNIPPET = """<script>
(function(){
  var tg = window.Telegram && window.Telegram.WebApp;
  if(!tg || !tg.BackButton) return;
  try{ tg.BackButton.onClick(function(){ location.href = 'index.html'; }); }catch(e){}
  try{ tg.BackButton.show(); }catch(e){}
})();
</script>
"""


def inject_back(page: str) -> str:
    if "BackButton" in page or "</body>" not in page.lower():
        return page
    idx = page.lower().index("</body>")
    return page[:idx] + BACK_SNIPPET + page[idx:]


def metrica_id() -> str:
    if METRICA_FILE.exists():
        mid = "".join(ch for ch in METRICA_FILE.read_text(encoding="utf-8") if ch.isdigit())
        return mid
    return ""


def inject_metrica(page: str, mid: str) -> str:
    """Счётчик посещений во все страницы (до </body>), если задан ID."""
    if not mid or "mc.yandex.ru" in page or "</body>" not in page.lower():
        return page
    idx = page.lower().index("</body>")
    return page[:idx] + METRICA_SNIPPET.replace("{mid}", mid) + page[idx:]


def main() -> int:
    if not DROP.exists():
        print(f"[!] Папка {DROP} не найдена")
        return 1

    SITE.mkdir(exist_ok=True)
    mid = metrica_id()

    # Чистим старую сборку
    for item in SITE.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()

    pages = []
    for src in sorted(DROP.glob("*.htm")) + sorted(DROP.glob("*.html")):
        dest = SITE / src.name
        text = src.read_text(encoding="utf-8", errors="replace")
        title = extract_title(text, src.stem)
        topic = extract_topic(text, title, src.stem)
        grade = extract_grade(text)
        category = extract_category(text)
        grade_s = f"{grade} класс" if grade else "школьникам"
        if category == "game":
            descr = f"Математическая игра: {topic} — играй прямо в Telegram."
        elif category == "poll":
            descr = (
                "Голосовалка для школьников: какая тема математики даётся сложнее всего? "
                "Выбери класс и тему — поможешь сделать нужный тренажёр следующим."
            )
        else:
            descr = (
                f"Интерактивный тренажёр по математике: {topic} · {grade_s}. "
                "Уроки и практика с разбором ошибок — открывай прямо в Telegram."
            )
        dest.write_text(
            inject_metrica(inject_back(inject_og(text, og_metas(title, descr, src.name))), mid),
            encoding="utf-8",
        )
        pages.append({
            "filename": src.name,
            "title": title,
            "topic": topic,
            "grade": grade,
            "category": category,
            "icon": pick_icon(topic, src.stem, title),
        })
        print(f"  + {src.name} (тема: {topic}, класс: {grade}, категория: {category})")

    # Общие скрипты (tickets.js — кошелёк билетов) лежат рядом с интерактивами
    for js in sorted(DROP.glob("*.js")):
        shutil.copy2(js, SITE / js.name)
        print(f"  + {js.name} (общий скрипт)")

    if pages:
        by_grade: dict[int | str, list[dict]] = {}
        games: list[dict] = []
        polls: list[dict] = []
        for p in pages:
            if p["category"] == "poll":
                polls.append(p)
            elif p["category"] == "game":
                games.append(p)
            else:
                by_grade.setdefault(p["grade"] if p["grade"] else "?", []).append(p)
        sections = []
        if polls:
            cards = "\n    ".join(
                CARD_TEMPLATE.format(
                    href=html.escape(p["filename"]),
                    icon=p["icon"],
                    title=html.escape(p["title"]),
                    topic=html.escape(p["topic"]),
                )
                for p in sorted(polls, key=lambda p: p["topic"].lower())
            )
            sections.append(POLL_TEMPLATE.format(cards=cards, delay=0, note=""))
        for i, (grade, items) in enumerate(
            sorted(by_grade.items(), key=lambda kv: (isinstance(kv[0], str), kv[0]))
        ):
            cards = "\n    ".join(
                CARD_TEMPLATE.format(
                    href=html.escape(p["filename"]),
                    icon=p["icon"],
                    title=html.escape(p["title"]),
                    topic=html.escape(p["topic"]),
                )
                for p in sorted(items, key=lambda p: p["topic"].lower())
            )
            sections.append(
                GRADE_TEMPLATE.format(
                    grade=grade, cards=cards, delay=(i + 1) * 60,
                    note=(
                        f'<div class="grade-note">{GRADE_NOTES[grade]}</div>'
                        if isinstance(grade, int) and grade in GRADE_NOTES else ""
                    ),
                )
            )
        if games:
            cards = "\n    ".join(
                CARD_TEMPLATE.format(
                    href=html.escape(p["filename"]),
                    icon=p["icon"],
                    title=html.escape(p["title"]),
                    topic=html.escape(p["topic"]),
                )
                for p in sorted(games, key=lambda p: p["topic"].lower())
            )
            sections.append(
                GAME_TEMPLATE.format(cards=cards, delay=len(sections) * 60, note="")
            )
        sections_html = "\n  ".join(sections)
    else:
        sections_html = (
            '<div class="empty">Пока пусто — положи HTML-файл в папку drop/</div>'
        )

    catalog = CATALOG_TEMPLATE.format(
        favicon=FAVICON, sections=sections_html, count=len(pages),
        base_url=BASE_URL, og_image=OG_IMAGE,
    )
    (SITE / "index.html").write_text(inject_metrica(catalog, mid), encoding="utf-8")
    print(f"  + index.html (каталог, {len(pages)} шт.)")

    # Обложка для link preview
    cover = ASSETS / "og_cover.png"
    if cover.exists():
        shutil.copy2(cover, SITE / "og-cover.png")
        print("  + og-cover.png (обложка превью)")

    print(f"[ok] Сайт собран: {SITE} ({len(pages)} интерактивов)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
