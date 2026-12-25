#!/usr/bin/env python3
"""Администрирование Telegram-бота через Bot API.

Команды:
  python tools/bot_admin.py check              — проверить токен (getMe)
  python tools/bot_admin.py setmenu URL [текст] — кнопка меню «Открыть» (WebApp)
  python tools/bot_admin.py send CHAT_ID URL [текст] — сообщение с WebApp-кнопкой
  python tools/bot_admin.py post CHAT [текст|--file F] [--photo IMG] [--button ТЕКСТ|URL ...] — пост в канал
  python tools/bot_admin.py edit CHAT MSG_ID [текст|--file F] — правка поста
  python tools/bot_admin.py pin CHAT MSG_ID    — закрепить сообщение
  python tools/bot_admin.py collect [--wait N] — забрать результаты квизов и голоса
  python tools/bot_admin.py results [--last N] — показать результаты
  python tools/bot_admin.py votes [--top N]    — показать голоса за сложные темы
  python tools/bot_admin.py updates            — последние апдейты (найти chat_id)

Посты/правки понимают --no-preview (без карточки ссылок) и --preview-url URL
(карточка с указанного адреса, даже если его нет в тексте — так к посту с
t.me-ссылкой прицепляется OG-обложка сайта).

Токен берётся из config/bot_token.txt, переменной BOT_TOKEN или --token.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

# Консоль Windows может быть не в UTF-8 — форсируем, чтобы не ловить кракозябры
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "config" / "bot_token.txt"
RESULTS_DIR = ROOT / "results"
RESULTS_FILE = RESULTS_DIR / "results.jsonl"
VOTES_FILE = RESULTS_DIR / "votes.jsonl"
OFFSET_FILE = RESULTS_DIR / "offset.txt"
API = "https://api.telegram.org"


def get_token(cli_token: str | None) -> str | None:
    if cli_token:
        return cli_token.strip()
    env = os.environ.get("BOT_TOKEN")
    if env:
        return env.strip()
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    return None


def _do(req: urllib.request.Request, method: str) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        print(f"[!] Ошибка API ({method}): HTTP {e.code}")
        try:
            desc = json.loads(body).get("description", body)
        except json.JSONDecodeError:
            desc = body
        print(f"    {desc}")
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"[!] Сеть недоступна: {e.reason}")
        sys.exit(1)


def call(token: str, method: str, payload: dict | None = None) -> dict:
    url = f"{API}/bot{token}/{method}"
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    return _do(req, method)


def call_multipart(token: str, method: str, fields: dict, file_field: str, file_path: Path) -> dict:
    """multipart/form-data — для загрузки локальных файлов (sendPhoto и т.п.).

    Значения полей — строки (сложные структуры передавай json.dumps-ом)."""
    url = f"{API}/bot{token}/{method}"
    boundary = "----QWenForm" + os.urandom(12).hex()
    body = bytearray()
    for key, value in fields.items():
        body += (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n"
        ).encode("utf-8")
    body += (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
        f"filename=\"{file_path.name}\"\r\nContent-Type: image/png\r\n\r\n"
    ).encode("utf-8")
    body += file_path.read_bytes()
    body += b"\r\n"
    body += f"--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        url, data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    return _do(req, method)


def require_token(cli_token: str | None) -> str:
    token = get_token(cli_token)
    if not token:
        print("[!] Токен не найден.")
        print(f"    Положи его в файл {TOKEN_FILE}")
        print("    или задай переменную BOT_TOKEN, или передай --token.")
        sys.exit(1)
    return token


def parse_buttons(args) -> dict | None:
    """inline_keyboard из --button "Текст|URL" и/или --buttons-file.

    В файле — одна кнопка на строку (пустые строки и # игнорируются):
    канонический список кнопок закрепа живёт в config/posts/catalog_buttons.txt.
    Кнопки раскладываются по 2 в ряд — пост-каталог превращается в компактную
    сетку: каждая кнопка открывает свой интерактив.
    """
    specs = list(getattr(args, "buttons", None) or [])
    buttons_file = getattr(args, "buttons_file", None)
    if buttons_file:
        for line in Path(buttons_file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                specs.append(line)
    if not specs:
        return None
    rows: list[list[dict]] = []
    row: list[dict] = []
    for spec in specs:
        if "|" not in spec:
            print(f"[!] В кнопке нет разделителя «|» — жду формат «Текст|URL»: {spec}")
            sys.exit(1)
        text, url = spec.split("|", 1)
        row.append({"text": text.strip(), "url": url.strip()})
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return {"inline_keyboard": rows}


def preview_options(args) -> dict | None:
    """link_preview_options из флагов --preview-url / --no-preview.

    --preview-url показывает карточку с указанного адреса (даже если его
    нет в тексте) — так можно прицепить красивую OG-обложку к посту,
    где в тексте только t.me-ссылка.
    """
    if args.no_preview and args.preview_url:
        print("[!] --no-preview и --preview-url взаимоисключающи")
        sys.exit(1)
    if args.no_preview:
        return {"is_disabled": True}
    if args.preview_url:
        return {"url": args.preview_url}
    return None


def cmd_check(args) -> None:
    token = require_token(args.token)
    result = call(token, "getMe").get("result", {})
    print(f"[ok] Бот: @{result.get('username')} ({result.get('first_name')})")
    print(f"     id: {result.get('id')}, can_join_groups: {result.get('can_join_groups')}")


def cmd_setmenu(args) -> None:
    token = require_token(args.token)
    payload = {
        "menu_button": {
            "type": "web_app",
            "text": args.text,
            "web_app": {"url": args.url},
        }
    }
    call(token, "setChatMenuButton", payload)
    print(f"[ok] Кнопка меню «{args.text}» -> {args.url}")
    print("     Теперь в чате с ботом у кнопки меню открывается WebApp.")


def cmd_getmenu(args) -> None:
    token = require_token(args.token)
    result = call(token, "getChatMenuButton").get("result", {})
    kind = result.get("type")
    if kind == "web_app":
        print(f"[ok] Меню-кнопка: «{result.get('text')}» -> {result['web_app']['url']}")
    else:
        print(f"[ok] Меню-кнопка: тип {kind}")


def cmd_send(args) -> None:
    token = require_token(args.token)
    payload = {
        "chat_id": args.chat_id,
        "text": args.text,
        "reply_markup": {
            "inline_keyboard": [
                [{"text": "🚀 Открыть", "web_app": {"url": args.url}}]
            ]
        },
    }
    result = call(token, "sendMessage", payload).get("result", {})
    print(f"[ok] Сообщение отправлено в чат {args.chat_id} (message_id {result.get('message_id')})")


def cmd_post(args) -> None:
    token = require_token(args.token)
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    else:
        text = args.text
    lpo = preview_options(args)
    markup = parse_buttons(args)
    if args.photo:
        photo = Path(args.photo)
        if not photo.exists():
            print(f"[!] Фото не найдено: {photo}")
            sys.exit(1)
        fields = {"chat_id": str(args.chat_id), "caption": text, "parse_mode": "HTML"}
        if lpo:
            fields["link_preview_options"] = json.dumps(lpo)
        if markup:
            fields["reply_markup"] = json.dumps(markup)
        result = call_multipart(token, "sendPhoto", fields, "photo", photo).get("result", {})
        print(f"[ok] Пост с фото опубликован в {args.chat_id} (message_id {result.get('message_id')})")
        return
    payload = {
        "chat_id": args.chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if lpo:
        payload["link_preview_options"] = lpo
    if markup:
        payload["reply_markup"] = markup
    result = call(token, "sendMessage", payload).get("result", {})
    print(f"[ok] Пост опубликован в {args.chat_id} (message_id {result.get('message_id')})")


def _load_offset() -> int:
    if OFFSET_FILE.exists():
        try:
            return int(OFFSET_FILE.read_text().strip() or 0)
        except ValueError:
            return 0
    return 0


def _save_offset(offset: int) -> None:
    OFFSET_FILE.write_text(str(offset))


def cmd_collect(args) -> None:
    """Забирает web_app_data из апдейтов бота: голоса -> votes.jsonl, остальное -> results.jsonl."""
    token = require_token(args.token)
    RESULTS_DIR.mkdir(exist_ok=True)
    offset = _load_offset()

    total = got = votes = skipped = 0
    while True:
        payload = {"offset": offset, "limit": 100, "timeout": args.wait}
        updates = call(token, "getUpdates", payload).get("result", [])
        if not updates:
            break
        for upd in updates:
            offset = max(offset, upd["update_id"] + 1)
            total += 1
            msg = upd.get("message") or {}
            wad = msg.get("web_app_data")
            if not wad:
                skipped += 1
                continue
            row = {
                "ts": msg.get("date"),
                "user_id": msg.get("from", {}).get("id"),
                "name": msg.get("from", {}).get("first_name"),
                "username": msg.get("from", {}).get("username"),
            }
            try:
                data = json.loads(wad.get("data", ""))
            except (ValueError, TypeError):
                data = None
            if isinstance(data, dict) and data.get("type") == "vote":
                row.update(data)
                target, votes = VOTES_FILE, votes + 1
            else:
                if isinstance(data, dict):
                    row.update(data)
                else:
                    row["raw"] = wad.get("data", "")
                target, got = RESULTS_FILE, got + 1
            with target.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if len(updates) < 100:
            break

    _save_offset(offset)
    parts = [f"[ok] Забрано апдейтов: {total}"]
    if got:
        parts.append(f"результатов квиза: {got} -> {RESULTS_FILE}")
    if votes:
        parts.append(f"голосов: {votes} -> {VOTES_FILE}")
    if skipped:
        parts.append(f"прочих сообщений пропущено: {skipped}")
    print(", ".join(parts) if len(parts) > 1 else parts[0])
    if not total:
        print("[ ] Новых сообщений нет.")


def cmd_results(args) -> None:
    if not RESULTS_FILE.exists():
        print("[ ] Результатов пока нет. Запусти: python tools/bot_admin.py collect")
        return
    rows = [json.loads(l) for l in RESULTS_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows.sort(key=lambda r: r.get("ts") or 0)
    if args.last:
        rows = rows[-args.last:]
    for r in rows:
        student = r.get("student")
        if student:
            # имя из квиза + Telegram-профиль отправителя в скобках (для сопоставления)
            extra = []
            if r.get("name") and r["name"] != student:
                extra.append(str(r["name"]))
            if r.get("username"):
                extra.append("@" + str(r["username"]))
            who = student + ((" (" + ", ".join(extra) + ")") if extra else "")
        else:
            who = r.get("username") or r.get("name") or r.get("user_id")
        print(f"  {who}: {r.get('score', '?')}/{r.get('maxScore', '?')}"
              f" — {r.get('topic', '?')} ({r.get('grade', '?')} кл.)")
    if not rows:
        print("[ ] Файл пуст.")
        return
    best = max((r.get("score", 0) for r in rows), default=0)
    print(f"[ok] Всего записей: {len(rows)}, лучший счёт: {best}")


def cmd_votes(args) -> None:
    """Показать голоса за сложные темы из results/votes.jsonl (топ по числу голосов)."""
    if not VOTES_FILE.exists():
        print("[ ] Голосов пока нет. Запусти: python tools/bot_admin.py collect")
        return
    rows = [json.loads(l) for l in VOTES_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print("[ ] Файл пуст.")
        return
    counts: dict[tuple[str, str, str], int] = {}
    custom_topics: set[str] = set()
    voters: set = set()
    for r in rows:
        key = (str(r.get("grade", "?")), str(r.get("section", "?")), str(r.get("topic", "?")))
        counts[key] = counts.get(key, 0) + 1
        if r.get("custom"):
            custom_topics.add(str(r.get("topic", "?")))
        if r.get("user_id") is not None:
            voters.add(r["user_id"])
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if args.top:
        ordered = ordered[: args.top]
    for (grade, section, topic), n in ordered:
        mark = " ✏️" if topic in custom_topics else ""
        print(f"  {grade} кл · {section} · {topic}{mark} — {n} гол.")
    print(f"[ok] Всего голосов: {len(rows)}, проголосовало человек: {len(voters)}, свои темы: {len(custom_topics)}")


def cmd_edit(args) -> None:
    token = require_token(args.token)
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    else:
        text = args.text
    payload = {
        "chat_id": args.chat_id,
        "message_id": args.message_id,
        "text": text,
        "parse_mode": "HTML",
    }
    lpo = preview_options(args)
    if lpo:
        payload["link_preview_options"] = lpo
    markup = parse_buttons(args)
    if markup:
        payload["reply_markup"] = markup
    call(token, "editMessageText", payload)
    print(f"[ok] Пост {args.message_id} в {args.chat_id} отредактирован")


def cmd_editmarkup(args) -> None:
    """Заменить inline-кнопки у поста, не трогая текст/фото (editMessageReplyMarkup).

    Удобно, когда нужно поправить ссылки в уже опубликованном анонсе:
    editMessageText на фотопостах не работает, а эта команда меняет только клавиатуру.
    """
    token = require_token(args.token)
    markup = parse_buttons(args)
    if not markup:
        print("[!] Не передано ни одной --button")
        sys.exit(1)
    call(token, "editMessageReplyMarkup", {
        "chat_id": args.chat_id,
        "message_id": args.message_id,
        "reply_markup": markup,
    })
    print(f"[ok] Кнопки у поста {args.message_id} в {args.chat_id} заменены")


def cmd_pin(args) -> None:
    token = require_token(args.token)
    payload = {
        "chat_id": args.chat_id,
        "message_id": args.message_id,
        "disable_notification": True,
    }
    call(token, "pinChatMessage", payload)
    print(f"[ok] Сообщение {args.message_id} закреплено в {args.chat_id}")


def cmd_updates(args) -> None:
    token = require_token(args.token)
    result = call(token, "getUpdates", {"limit": 20}).get("result", [])
    if not result:
        print("[ ] Апдейтов нет. Напиши боту что-нибудь в Telegram и повтори.")
        return
    chats = {}
    for upd in result:
        msg = upd.get("message") or upd.get("edited_message") or {}
        chat = msg.get("chat") or upd.get("channel_post", {}).get("chat")
        if chat:
            chats[chat["id"]] = chat.get("title") or chat.get("username") or chat.get("first_name")
    if not chats:
        print("[ ] В апдейтах нет сообщений из чатов.")
        return
    print("[ok] Найденные chat_id:")
    for cid, name in chats.items():
        print(f"     {cid} — {name}")


def main() -> int:
    p = argparse.ArgumentParser(description="Администрирование Telegram-бота")
    p.add_argument("--token", help="бот-токен (иначе config/bot_token.txt или BOT_TOKEN)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="проверить токен").set_defaults(func=cmd_check)

    pm = sub.add_parser("setmenu", help="установить кнопку меню WebApp")
    pm.add_argument("url", help="HTTPS-адрес WebApp")
    pm.add_argument("text", nargs="?", default="🧩 Открыть", help="подпись кнопки")
    pm.set_defaults(func=cmd_setmenu)

    pg = sub.add_parser("getmenu", help="показать текущую кнопку меню")
    pg.set_defaults(func=cmd_getmenu)

    ps = sub.add_parser("send", help="отправить сообщение с WebApp-кнопкой")
    ps.add_argument("chat_id", help="id чата (см. updates)")
    ps.add_argument("url", help="HTTPS-адрес WebApp")
    ps.add_argument("text", nargs="?", default="Открывай интерактив 👇", help="текст сообщения")
    ps.set_defaults(func=cmd_send)

    pp = sub.add_parser("post", help="опубликовать пост (канал/чат), HTML-текст")
    pp.add_argument("chat_id", help="@юзернейм канала или id")
    pp.add_argument("text", nargs="?", default="", help="HTML-текст поста")
    pp.add_argument("--file", help="взять текст из файла (UTF-8)")
    pp.add_argument("--photo", help="прикрепить фото (PNG/JPG из локального файла) — пост уйдёт через sendPhoto, текст станет подписью")
    pp.add_argument("--button", dest="buttons", action="append", metavar="ТЕКСТ|URL",
                    help="inline-кнопка, можно несколько: «▶️ Открыть|https://t.me/bot?startapp=...» (по 2 в ряд)")
    pp.add_argument("--buttons-file", help="кнопки из файла: одна на строку «Текст|URL» (# и пустые — мимо)")
    pp.add_argument("--preview-url", help="показать карточку превью с этого URL (можно без ссылок в тексте)")
    pp.add_argument("--no-preview", action="store_true", help="отключить превью ссылок")
    pp.set_defaults(func=cmd_post)

    pc = sub.add_parser("collect", help="забрать результаты квизов от бота в results/results.jsonl")
    pc.add_argument("--wait", type=int, default=2, help="время long-polling в сек (0 — только очередь)")
    pc.set_defaults(func=cmd_collect)

    pr = sub.add_parser("results", help="показать сохранённые результаты квизов")
    pr.add_argument("--last", type=int, help="показать только последние N")
    pr.set_defaults(func=cmd_results)

    pv = sub.add_parser("votes", help="показать голоса за сложные темы (results/votes.jsonl)")
    pv.add_argument("--top", type=int, help="только первые N строк рейтинга")
    pv.set_defaults(func=cmd_votes)

    pe = sub.add_parser("edit", help="отредактировать пост (канал/чат)")
    pe.add_argument("chat_id", help="@юзернейм канала или id")
    pe.add_argument("message_id", type=int, help="id сообщения")
    pe.add_argument("text", nargs="?", default="", help="новый HTML-текст")
    pe.add_argument("--file", help="взять текст из файла (UTF-8)")
    pe.add_argument("--button", dest="buttons", action="append", metavar="ТЕКСТ|URL",
                    help="inline-кнопка, можно несколько: «▶️ Открыть|https://t.me/bot?startapp=...» (по 2 в ряд)")
    pe.add_argument("--buttons-file", help="кнопки из файла: одна на строку «Текст|URL» (# и пустые — мимо)")
    pe.add_argument("--preview-url", help="показать карточку превью с этого URL (можно без ссылок в тексте)")
    pe.add_argument("--no-preview", action="store_true", help="отключить превью ссылок")
    pe.set_defaults(func=cmd_edit)

    ppn = sub.add_parser("pin", help="закрепить сообщение в чате/канале")
    ppn.add_argument("chat_id", help="@юзернейм канала или id")
    ppn.add_argument("message_id", type=int, help="id сообщения")
    ppn.set_defaults(func=cmd_pin)

    pmk = sub.add_parser("editmarkup", help="заменить inline-кнопки у поста (текст/фото не трогает)")
    pmk.add_argument("chat_id", help="@юзернейм канала или id")
    pmk.add_argument("message_id", type=int, help="id сообщения")
    pmk.add_argument("--button", dest="buttons", action="append", metavar="ТЕКСТ|URL",
                     help="inline-кнопка, можно несколько: «▶️ Открыть|https://t.me/bot?startapp=ИмяФайла» (по 2 в ряд)")
    pmk.add_argument("--buttons-file", help="кнопки из файла: одна на строку «Текст|URL» (# и пустые — мимо)")
    pmk.set_defaults(func=cmd_editmarkup)

    pu = sub.add_parser("updates", help="показать chat_id из последних апдейтов")
    pu.set_defaults(func=cmd_updates)

    args = p.parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
