#!/usr/bin/env python3
"""Дашборд статистики: results/*.jsonl -> results/stats.html.

Собирает самодостаточную HTML-страницу (таблицы + бары, без внешних
зависимостей) и печатает краткую сводку в консоль. Персональные данные
остаются локально — results/ в .gitignore.

    python tools/make_stats.py            # собрать results/stats.html
    python tools/make_stats.py --open     # и сразу открыть в браузере

Данные пишутся командой `python tools/bot_admin.py collect` (когда кто-то
жмёт «ОТПРАВИТЬ РЕЗУЛЬТАТ БОТУ» в интерактиве). Очередь Telegram хранит
апдейты ~сутки — collect стоит запускать хотя бы раз в день.
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
RESULTS_FILE = RESULTS_DIR / "results.jsonl"
VOTES_FILE = RESULTS_DIR / "votes.jsonl"
OUT_FILE = RESULTS_DIR / "stats.html"

TZ = timezone(timedelta(hours=3))  # МСК — для подписей и «дней»
DAYS = 30  # окно графика по дням

# Палитра (светлый/тёмный режим валидированы: dataviz reference palette)
C = {
    "surface": "#fcfcfb", "plane": "#f9f9f7",
    "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#898781",
    "grid": "#e1e0d9", "axis": "#c3c2b7", "border": "rgba(11,11,11,0.10)",
    "bar": "#2a78d6", "bar_dark": "#3987e5",
    "surface_dark": "#1a1a19", "plane_dark": "#0d0d0d",
    "ink_dark": "#ffffff", "ink2_dark": "#c3c2b7",
    "grid_dark": "#2c2c2a", "axis_dark": "#383835",
    "border_dark": "rgba(255,255,255,0.10)",
}


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def ts_dt(row: dict):
    ts = row.get("ts")
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.fromtimestamp(ts, TZ)
    if isinstance(ts, str):
        try:
            return datetime.fromisoformat(ts).astimezone(TZ)
        except ValueError:
            return None
    return None


def who(row: dict) -> str:
    """Имя игрока: имя из квиза > telegram-профиль > @username > id."""
    student = (row.get("student") or "").strip()
    if student:
        extra = row.get("name")
        if extra and extra != student:
            return f"{student} ({extra})"
        return student
    if row.get("name"):
        return str(row["name"])
    if row.get("username"):
        return "@" + str(row["username"])
    return str(row.get("user_id", "?"))


def accuracy(row: dict):
    """Точность прохождения 0..1 — что только есть в payload."""
    score, max_score = row.get("score"), row.get("maxScore")
    if isinstance(score, (int, float)) and isinstance(max_score, (int, float)) and max_score > 0:
        return max(0.0, min(1.0, score / max_score))
    acc = row.get("accuracy")
    if isinstance(acc, (int, float)):
        return max(0.0, min(1.0, acc / 100 if acc > 1 else acc))
    stars, max_stars = row.get("stars"), row.get("maxStars")
    if isinstance(stars, (int, float)) and isinstance(max_stars, (int, float)) and max_stars > 0:
        return max(0.0, min(1.0, stars / max_stars))
    return None


def pct(v) -> str:
    return "—" if v is None else f"{round(v * 100)}%"


# Дружественные имена для payload-ов без topic (игры шлют поле game)
GAME_NAMES = {
    "berry-fractions": "Ягодные дроби",
    "cf2": "Сравни дроби · игра",
    "angle_lab_result": "Угломер",
}


def fmt_day(d: datetime) -> str:
    return d.strftime("%d.%m")


def fmt_dt(d) -> str:
    if not d:
        return "—"
    return d.strftime("%d.%m %H:%M")


# ===================== Агрегации =====================

def aggregate(rows: list[dict], votes: list[dict]) -> dict:
    by_topic: dict[str, dict] = defaultdict(lambda: {"runs": 0, "accs": [], "players": set(), "last": None, "grade": ""})
    by_player: dict[str, dict] = defaultdict(lambda: {"runs": 0, "accs": [], "topics": set(), "last": None})
    daily: dict[str, int] = defaultdict(int)
    now = datetime.now(TZ)
    today = now.date()

    for r in rows:
        d = ts_dt(r)
        acc = accuracy(r)
        topic = str(r.get("topic") or GAME_NAMES.get(str(r.get("game", "")), r.get("game")) or "?")
        t = by_topic[topic]
        t["runs"] += 1
        if acc is not None:
            t["accs"].append(acc)
        t["players"].add(r.get("user_id") or who(r))
        t["grade"] = t["grade"] or str(r.get("grade") or "")
        if d and (not t["last"] or d > t["last"]):
            t["last"] = d

        p = who(r)
        pl = by_player[p]
        pl["runs"] += 1
        if acc is not None:
            pl["accs"].append(acc)
        pl["topics"].add(topic)
        if d and (not pl["last"] or d > pl["last"]):
            pl["last"] = d

        if d:
            key = d.date().isoformat()
            daily[key] += 1

    vote_counts: dict[tuple, int] = defaultdict(int)
    voters = set()
    for v in votes:
        key = (str(v.get("grade", "?")), str(v.get("topic", "?")))
        vote_counts[key] += 1
        if v.get("user_id") is not None:
            voters.add(v["user_id"])

    # Дни для графика: последние DAYS дней, включая пустые
    days = []
    for i in range(DAYS - 1, -1, -1):
        d = today - timedelta(days=i)
        days.append({"key": d.isoformat(), "label": fmt_day(d), "n": daily.get(d.isoformat(), 0)})

    topics = sorted(
        ({"topic": k, **{kk: vv for kk, vv in v.items() if kk != "accs"},
          "avg_acc": sum(v["accs"]) / len(v["accs"]) if v["accs"] else None}
         for k, v in by_topic.items()),
        key=lambda x: -x["runs"],
    )
    players = sorted(
        ({"name": k, "runs": v["runs"], "last": v["last"],
          "topics_n": len(v["topics"]),
          "avg_acc": sum(v["accs"]) / len(v["accs"]) if v["accs"] else None}
         for k, v in by_player.items()),
        key=lambda x: (-x["runs"], x["name"].lower()),
    )
    return {
        "rows": rows, "votes": votes,
        "topics": topics, "players": players, "days": days,
        "voters": voters, "vote_counts": vote_counts,
        "week": sum(d["n"] for d in days[-7:]),
    }


# ===================== HTML =====================

CSS = f"""
  :root {{
    color-scheme: light;
    --surface: {C["surface"]}; --plane: {C["plane"]};
    --ink: {C["ink"]}; --ink2: {C["ink2"]}; --muted: {C["muted"]};
    --grid: {C["grid"]}; --axis: {C["axis"]}; --border: {C["border"]};
    --bar: {C["bar"]};
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      color-scheme: dark;
      --surface: {C["surface_dark"]}; --plane: {C["plane_dark"]};
      --ink: {C["ink_dark"]}; --ink2: {C["ink2_dark"]}; --muted: {C["muted"]};
      --grid: {C["grid_dark"]}; --axis: {C["axis_dark"]}; --border: {C["border_dark"]};
      --bar: {C["bar_dark"]};
    }}
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    background: var(--plane); color: var(--ink);
    padding: 28px 18px 48px; display: flex; justify-content: center;
  }}
  .wrap {{ width: 100%; max-width: 860px; }}
  h1 {{ font-size: 22px; letter-spacing: -0.3px; }}
  .sub {{ font-size: 13px; color: var(--ink2); margin: 4px 0 20px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; margin-bottom: 22px; }}
  .tile {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }}
  .tile b {{ display: block; font-size: 24px; font-weight: 700; letter-spacing: -0.5px; }}
  .tile span {{ display: block; font-size: 11.5px; color: var(--ink2); margin-top: 2px; }}
  section {{ margin-bottom: 26px; }}
  h2 {{ font-size: 15px; font-weight: 700; margin-bottom: 10px; }}
  .panel {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th {{ font-size: 11px; font-weight: 600; color: var(--muted); text-align: left;
       padding: 6px 8px; border-bottom: 1px solid var(--axis); white-space: nowrap; }}
  td {{ font-size: 13px; padding: 7px 8px; border-bottom: 1px solid var(--grid); vertical-align: middle; }}
  tr:last-child td {{ border-bottom: none; }}
  th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td .topic-cell {{ font-weight: 600; }}
  td .grade-cell {{ color: var(--muted); font-size: 11.5px; margin-left: 6px; }}
  .meter {{ display: inline-block; vertical-align: middle; width: 84px; height: 6px;
            background: var(--grid); border-radius: 3px; margin-left: 8px; overflow: hidden; }}
  .meter i {{ display: block; height: 100%; background: var(--bar); border-radius: 0 3px 3px 0; }}
  .dim {{ color: var(--ink2); }}
  .empty {{ font-size: 13.5px; color: var(--ink2); line-height: 1.55; }}
  .empty code {{ font-family: Consolas, monospace; font-size: 12px; background: var(--grid);
                 border-radius: 6px; padding: 1px 6px; }}
  .foot {{ font-size: 11.5px; color: var(--muted); margin-top: 6px; }}
  /* график по дням */
  #chart {{ width: 100%; height: auto; display: block; }}
  #chart .bar-rect {{ transition: opacity .12s; }}
  #chart .bar-rect:hover {{ opacity: .78; }}
  #tip {{
    position: fixed; pointer-events: none; display: none; z-index: 10;
    background: var(--ink); color: var(--surface);
    font-size: 12px; font-weight: 600; border-radius: 8px; padding: 5px 9px;
    transform: translate(-50%, calc(-100% - 8px)); white-space: nowrap;
  }}
"""

JS = """
  const tip = document.getElementById('tip');
  document.querySelectorAll('#chart .bar-rect').forEach(r => {
    r.addEventListener('mouseenter', () => {
      tip.textContent = r.dataset.tip;
      tip.style.display = 'block';
    });
    r.addEventListener('mousemove', (e) => {
      tip.style.left = e.clientX + 'px';
      tip.style.top = e.clientY + 'px';
    });
    r.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
  });
"""


def day_chart(days: list[dict]) -> str:
    """SVG-бары по дням: тонкие скруглённые сверху столбики, подпись максимума."""
    W, H = 800, 170
    pad_l, pad_r, pad_t, pad_b = 10, 10, 22, 26
    max_n = max([d["n"] for d in days] + [1])
    iw = (W - pad_l - pad_r) / len(days)
    bw = min(max(iw * 0.62, 3), 22)  # тонкие столбики с зазором
    base = H - pad_b
    parts = [f'<svg id="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Результаты по дням">']
    # волосок-сетка по максимуму и базовая линия
    gy = pad_t + (base - pad_t) * (1 - 1.0)
    parts.append(f'<line x1="{pad_l}" y1="{base:.1f}" x2="{W - pad_r}" y2="{base:.1f}" stroke="{C["axis"]}" stroke-width="1"/>')
    # столбики
    labeled = False
    xs = []
    for i, d in enumerate(days):
        if d["n"] <= 0:
            continue
        h = max((base - pad_t) * d["n"] / max_n, 3)
        x = pad_l + i * iw + (iw - bw) / 2
        y = base - h
        tip = f'{d["label"]}: {d["n"]} ' + ("проход" if d["n"] == 1 else "проходов")
        parts.append(
            f'<rect class="bar-rect" data-tip="{tip}" x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" '
            f'rx="3" fill="{C["bar"]}"/>'
        )
        xs.append((x + bw / 2, d, h))
    # прямая подпись только у максимума (остальные значения — в тултипе)
    if xs:
        mx = max(xs, key=lambda t: t[1]["n"])
        parts.append(
            f'<text x="{mx[0]:.1f}" y="{base - mx[2] - 8:.1f}" text-anchor="middle" '
            f'font-size="11" font-weight="700" fill="{C["ink2"]}">{mx[1]["n"]}</text>')
    # подписи оси X: каждые ~5 дней
    step = max(len(days) // 6, 1)
    for i, d in enumerate(days):
        if i % step == 0 or i == len(days) - 1:
            x = pad_l + i * iw + iw / 2
            parts.append(
                f'<text x="{x:.1f}" y="{H - 8}" text-anchor="middle" '
                f'font-size="10" fill="{C["muted"]}">{d["label"]}</text>')
    parts.append("</svg>")
    return "".join(parts)


def build_html(agg: dict, demo: bool = False) -> str:
    rows = agg["rows"]
    topics = agg["topics"]
    players = agg["players"]
    votes = agg["votes"]
    generated = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    demo_badge = " · <b style='color:#d03b3b'>ДЕМО-ДАННЫЕ</b>" if demo else ""

    tiles = (
        f'<div class="tile"><b>{len(rows)}</b><span>прохождений</span></div>'
        f'<div class="tile"><b>{len(players)}</b><span>игроков</span></div>'
        f'<div class="tile"><b>{len(topics)}</b><span>тем затронуто</span></div>'
        f'<div class="tile"><b>{agg["week"]}</b><span>за последние 7 дней</span></div>'
        f'<div class="tile"><b>{sum(agg["vote_counts"].values())}</b><span>голосов за темы</span></div>'
    )

    if rows:
        chart = day_chart(agg["days"])
        chart_note = '<div class="foot">Наведи на столбик — сколько и когда. Максимум подписан.</div>'
    else:
        chart = '<div class="empty">Прохождений пока нет — график появится, когда игроки начнут ' \
                'жать «ОТПРАВИТЬ РЕЗУЛЬТАТ БОТУ 📩» в интерактиве.</div>'
        chart_note = ""

    if topics:
        trows = "".join(
            "<tr>"
            f'<td><span class="topic-cell">{esc(t["topic"])}</span>'
            f'<span class="grade-cell">{esc(t["grade"] + " кл.") if t["grade"] else ""}</span></td>'
            f'<td class="num">{t["runs"]}</td>'
            f'<td class="num">{pct(t["avg_acc"])}'
            + (f'<span class="meter"><i style="width:{round((t["avg_acc"] or 0) * 100)}%"></i></span>' if t["avg_acc"] is not None else "")
            + "</td>"
            f'<td class="num">{len(t["players"])}</td>'
            f'<td class="num dim">{fmt_dt(t["last"])}</td>'
            "</tr>"
            for t in topics
        )
        topics_html = (
            "<table><thead><tr><th>Тема</th><th class='num'>Прогонов</th>"
            "<th class='num'>Ср. точность</th><th class='num'>Игроков</th>"
            "<th class='num'>Последний</th></tr></thead><tbody>" + trows + "</tbody></table>"
        )
    else:
        topics_html = '<div class="empty">Запусти <code>python tools\\bot_admin.py collect</code> — ' \
                      "результаты лягут в results/results.jsonl, и таблица наполнится.</div>"

    if players:
        prows = "".join(
            "<tr>"
            f'<td><span class="topic-cell">{esc(p["name"])}</span></td>'
            f'<td class="num">{p["runs"]}</td>'
            f'<td class="num">{pct(p["avg_acc"])}'
            + (f'<span class="meter"><i style="width:{round((p["avg_acc"] or 0) * 100)}%"></i></span>' if p["avg_acc"] is not None else "")
            + "</td>"
            f'<td class="num">{p["topics_n"]}</td>'
            f'<td class="num dim">{fmt_dt(p["last"])}</td>'
            "</tr>"
            for p in players
        )
        players_html = (
            "<table><thead><tr><th>Игрок</th><th class='num'>Прогонов</th>"
            "<th class='num'>Ср. точность</th><th class='num'>Тем</th>"
            "<th class='num'>Был тут</th></tr></thead><tbody>" + prows + "</tbody></table>"
        )
    else:
        players_html = '<div class="empty">Игроки появятся после первых прохождений.</div>'

    if votes:
        ordered = sorted(agg["vote_counts"].items(), key=lambda kv: -kv[1])
        vrows = "".join(
            f'<tr><td><span class="topic-cell">{esc(topic)}</span>'
            f'<span class="grade-cell">{esc(grade)} кл.</span></td>'
            f'<td class="num">{n}</td></tr>'
            for (grade, topic), n in ordered
        )
        votes_html = (
            f'<table><thead><tr><th>Тема</th><th class="num">Голосов</th></tr></thead>'
            f"<tbody>{vrows}</tbody></table>"
            f'<div class="foot">Всего проголосовало человек: {len(agg["voters"])}.</div>'
        )
    else:
        votes_html = '<div class="empty">Голосовалка пока молчит 🗳</div>'

    return (
        "<!DOCTYPE html>\n<html lang='ru'>\n<head>\n<meta charset='UTF-8'>\n"
        "<meta name='viewport' content='width=device-width, initial-scale=1.0'>\n"
        "<title>Статистика · Ручка решает</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
        "<div class='wrap'>\n"
        "<h1>Статистика интерактивов 📊</h1>\n"
        f"<div class='sub'>Ручка решает · данные из results/*.jsonl{demo_badge} · собрано {generated}</div>\n"
        f"<div class='cards'>{tiles}</div>\n"
        "<section><h2>Прохождения по дням (30 дней)</h2>"
        f"<div class='panel'>{chart}</div>{chart_note}</section>\n"
        "<section><h2>По темам — что играют</h2>"
        f"<div class='panel'>{topics_html}</div></section>\n"
        "<section><h2>По игрокам</h2>"
        f"<div class='panel'>{players_html}</div></section>\n"
        "<section><h2>Голоса: какие темы сложнее всего</h2>"
        f"<div class='panel'>{votes_html}</div></section>\n"
        "<div class='foot'>Обновление: python tools\\make_stats.py · данные: python tools\\bot_admin.py collect</div>\n"
        "</div>\n<script>" + JS + "</script>\n</body>\n</html>\n"
    )


def esc(s) -> str:
    import html
    return html.escape(str(s))


def demo_rows() -> tuple[list, list]:
    """Синтетика для --demo: посмотреть, как выглядит дашборд до первых реальных данных."""
    import random
    random.seed(7)
    now = datetime.now(TZ).timestamp()
    rows = []
    plan = [
        (29, "Ваня", None, 210, 210, "Сложение дробей", "5"),
        (24, "Ваня", None, 190, 210, "Сложение дробей", "5"),
        (20, "Ваня", None, 255, 255, "Письменное деление", "4"),
        (16, "Ваня", None, 180, 210, "Смешанные числа", "5"),
        (13, "Ваня", None, 230, 255, "Письменное деление", "4"),
        (9,  "Ваня", None, 150, 150, "Число по его части", "5"),
        (6,  "Ваня", None, 200, 210, "Смешанные числа", "5"),
        (3,  "Ваня", None, 240, 255, "Письменное деление", "4"),
        (1,  "Ваня", None, 210, 210, "Числовые выражения", "5"),
        (27, "Маша", "Маша", 120, 210, "Сложение дробей", "5"),
        (14, "Маша", "Маша", 140, 210, "Смешанные числа", "5"),
        (5,  "Маша", "Маша", 90, 150, "Число по его части", "5"),
        (2,  "Маша", "Маша", 130, 210, "Числовые выражения", "5"),
    ]
    for d, name, student, s, m, t, g in plan:
        rows.append({"ts": now - d * 86400 - random.randint(0, 80000), "user_id": abs(hash(name)) % 100000,
                     "name": name, "username": name.lower(), "student": student,
                     "score": s, "maxScore": m, "topic": t, "grade": g, "category": "lesson"})
    rows.append({"ts": now - 4 * 86400, "user_id": 777, "name": "Ваня", "game": "berry-fractions",
                 "difficulty": "hard", "score": 520, "stars": 13, "maxStars": 15, "levels": 5})
    rows.append({"ts": now - 2 * 86400, "user_id": 888, "name": "Соня", "game": "berry-fractions",
                 "difficulty": "easy", "score": 380, "stars": 15, "maxStars": 15, "levels": 5})
    votes = [{"ts": now - d * 86400 - 1000, "user_id": 900 + d, "name": f"голос{d}", "type": "vote",
              "grade": g, "section": "раздел", "topic": t}
             for d, (g, t) in enumerate([(4, "Дроби"), (4, "Дроби"), (4, "Деление"), (5, "Проценты"),
                                         (5, "Проценты"), (5, "Дроби"), (4, "Уравнения")])]
    return rows, votes


def main() -> int:
    ap = argparse.ArgumentParser(description="Дашборд статистики из results/*.jsonl")
    ap.add_argument("--open", action="store_true", help="открыть stats.html в браузере после сборки")
    ap.add_argument("--demo", action="store_true", help="собрать на синтетических данных (файлы не трогает)")
    args = ap.parse_args()

    if args.demo:
        rows, votes = demo_rows()
    else:
        rows = read_jsonl(RESULTS_FILE)
        votes = read_jsonl(VOTES_FILE)
    agg = aggregate(rows, votes)
    RESULTS_DIR.mkdir(exist_ok=True)
    OUT_FILE.write_text(build_html(agg, demo=args.demo), encoding="utf-8")
    print(f"[ok] Дашборд: {OUT_FILE}")

    # Краткая сводка в консоль
    print(f"     Прохождений: {len(rows)}, игроков: {len(players_count(agg))}, "
          f"тем: {len(agg['topics'])}, голосов: {sum(agg['vote_counts'].values())}")
    if agg["topics"]:
        top = agg["topics"][0]
        print(f"     Топ темы: {top['topic']} — {top['runs']} прогонов")
    if not rows:
        print("[ ] Данных пока нет. Игроки должны нажать «ОТПРАВИТЬ РЕЗУЛЬТАТ БОТУ»,")
        print("    потом раз в день: python tools/bot_admin.py collect")
    if args.open:
        import os
        os.startfile(str(OUT_FILE))
        print("[ok] Открыл в браузере.")
    return 0


def players_count(agg: dict) -> list:
    return agg["players"]


if __name__ == "__main__":
    sys.exit(main())
