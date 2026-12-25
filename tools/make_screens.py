#!/usr/bin/env python3
"""Скриншоты стартовых экранов интерактивов — для анонсов в канале.

Обходит страницы живого сайта (BASE_URL + имена файлов из drop/) в headless
Edge/Chrome и сохраняет PNG в assets/screens/<имя>.png. Снимается стартовый
экран (сплэш с заголовком и кнопкой «НАЧАТЬ») — он и есть промо-картинка.

    python tools/make_screens.py                 # все интерактивы
    python tools/make_screens.py --only UGLI_chertim
    python tools/make_screens.py --size 480x900  # размер карточки (по умолч. 480x800)
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # без Pillow просто не кропаем
    Image = None

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DROP = ROOT / "drop"
OUT = ROOT / "assets" / "screens"
BASE_URL = "https://kurale.github.io/qwentelegram"

# Headless-окна Chromium не бывают уже ~500px: при меньшем --window-size
# страница рендерится на 500, а скриншот обрезается до запрошенной ширины
# и срезает правый край. Поэтому снимаем на 500 и кропаем до #app (480px
# по центру) — получается чистая «карточка» без фона вокруг.
MIN_WINDOW_W = 500
APP_W = 480

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser() -> str:
    for path in BROWSERS:
        if Path(path).exists():
            return path
    print("[!] Не нашёл Edge/Chrome — поправь список BROWSERS в начале файла")
    sys.exit(1)


def shoot(browser: str, url: str, dest: Path, size: tuple[int, int]) -> bool:
    w, h = size
    with tempfile.TemporaryDirectory(prefix="qwenscreens_") as profile:
        cmd = [
            browser,
            "--headless=new",
            f"--user-data-dir={profile}",  # отдельный профиль: живой Edge не помешает
            "--no-first-run",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={w},{h}",
            "--virtual-time-budget=9000",  # перемотка анимаций: сплэш успевает отрисоваться
            f"--screenshot={dest}",
            url,
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=90, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print(f"  [!] {dest.name}: {type(e).__name__}")
            return False
    return dest.exists() and dest.stat().st_size > 10_000  # крошечный файл = страница не отрисовалась


def crop_to_app(dest: Path, height: int) -> None:
    """Кропаем снимок до центральных APP_W px — там живёт #app (max-width:480)."""
    if Image is None:
        print("  [ ] Pillow не установлен — оставляю некропнутый кадр (pip install pillow)")
        return
    im = Image.open(dest)
    w, h = im.size
    left = max(0, (w - APP_W) // 2)
    im.crop((left, 0, min(left + APP_W, w), min(height, h))).save(dest)


def main() -> int:
    p = argparse.ArgumentParser(description="Скриншоты интерактивов для анонсов")
    p.add_argument("--only", help="снять только один файл из drop/ (имя без .html)")
    p.add_argument("--size", default="480x800", help="размер «карточки» WxH (по умолчанию 480x800)")
    p.add_argument("--base", default=BASE_URL, help=f"адрес сайта (по умолчанию {BASE_URL})")
    args = p.parse_args()

    w, h = (int(x) for x in args.size.lower().split("x"))
    browser = find_browser()
    OUT.mkdir(exist_ok=True)

    pages = sorted(DROP.glob("*.html")) + sorted(DROP.glob("*.htm"))
    if args.only:
        pages = [f for f in pages if f.stem == args.only]
        if not pages:
            print(f"[!] В drop/ нет файла «{args.only}.html»")
            return 1

    ok = fail = 0
    for src in pages:
        dest = OUT / f"{src.stem}.png"
        url = f"{args.base}/{src.name}"
        # 404 от GitHub Pages — тоже «успешный» скриншот: проверим размер как эвристику,
        # а свежедеплойнутые страницы стоит перепроверить глазами.
        if shoot(browser, url, dest, (max(w, MIN_WINDOW_W), h)):
            crop_to_app(dest, h)
            ok += 1
            print(f"  + {dest.name}")
        else:
            fail += 1
            print(f"  [!] {dest.name} не снялся ({url})")
        time.sleep(0.4)  # пауза, чтобы не долбить Pages подряд

    print(f"[ok] Скриншоты: {ok} ок, {fail} с ошибкой -> {OUT}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
