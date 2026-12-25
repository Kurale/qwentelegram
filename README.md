# QWENforTELEGRAM — пайплайн интерактивов для Telegram WebApp

Конвейер: **drop/ → site/ → GitHub Pages → кнопка в Telegram-боте**.

## Структура

```
drop/                     ← СЮДА кладутся новые HTML-интерактивы
site/                     ← сборка (генерируется, в git не хранится)
tools/build_site.py       ← drop/ → site/ + автооглавление index.html
tools/bot_admin.py        ← администрирование бота через Bot API
config/bot_token.txt      ← токен бота (в git НЕ попадает)
.github/workflows/deploy.yml ← автодеплой в GitHub Pages при каждом push
deploy.bat                ← пайплайн публикации: сборка + commit + push
preview.bat               ← локальный предпросмотр http://localhost:8787
```

## Как опубликовать новый интерактив

1. Кинуть HTML-файл в `drop/` (нужен `<!DOCTYPE html>` и `<title>` —
   заголовок попадёт в оглавление, иконка подбирается по имени файла).
2. Запустить `deploy.bat "что добавил"`.
3. Через 1–2 минуту файл доступен по адресу
   `https://<username>.github.io/<repo>/<имя файла>.html`.

## Как проверить локально

`preview.bat` → откроется `http://localhost:8787`.
В обычном браузере приложение работает без Telegram (все вызовы
Telegram API в интерактивах защищены проверками).

## Администрирование бота

Токен один раз положить в `config/bot_token.txt` (файл в .gitignore).

```bat
python tools\bot_admin.py check                    :: проверить токен
python tools\bot_admin.py updates                  :: узнать chat_id (напиши боту сначала)
python tools\bot_admin.py setmenu https://...html  :: кнопка меню = WebApp
python tools\bot_admin.py getmenu                  :: что сейчас на кнопке меню
python tools\bot_admin.py send CHAT_ID https://...html "Текст"
python tools\bot_admin.py post @RuchkaReshaet --file config\posts\файл.txt --photo assets\screens\скрин.png --button "▶️ Открыть|https://t.me/RuchkaReshaet_bot?startapp=ИмяФайла"
python tools\bot_admin.py collect                  :: забрать результаты квизов
python tools\bot_admin.py results                  :: показать таблицу результатов
```

Тексты анонсов лежат в `config/posts/` (HTML-формат, ссылка `<a href="...">текст</a>`).

## Схема анонсов

Анонс самодостаточен: **скрин + 2 строки описания + своя кнопка «▶️ Открыть»** —
никаких «ищи в закрепе». Кнопка ведёт на deep-link
`https://t.me/RuchkaReshaet_bot?startapp=<ИмяФайла>` — Mini App открывается
сразу на нужном интерактиве (каталог читает `start_param`, дописывает `.html`
и делает редирект). Внимание: Telegram пропускает в startapp только буквы,
цифры, `_` и `-` — точку и расширение не пишем.

1. Опубликовать интерактив в `drop/` и дождаться деплоя (1–2 мин).
2. `python tools\make_screens.py --only ИмяФайла` — скрин стартового экрана
   в `assets/screens/ИмяФайла.png` (все страницы сразу — без `--only`).
3. Написать текст в `config/posts/имя_темы.txt` (коротко: что внутри, для кого).
4. `python tools\bot_admin.py post @RuchkaReshaet --file config\posts\имя_темы.txt --photo assets\screens\ИмяФайла.png --button "▶️ Открыть|https://t.me/RuchkaReshaet_bot?startapp=ИмяФайла"`
5. Добавить строку кнопки в `config/posts/catalog_buttons.txt` (в нужную секцию
   по порядку) и обновить закреп-каталог одной командой:
   `python tools\bot_admin.py editmarkup @RuchkaReshaet 28 --buttons-file config\posts\catalog_buttons.txt`
   (`28` — message_id поста-каталога; «message is not modified» в ответе значит,
   что кнопки уже совпадают — это не ошибка.)

Пост-каталог со всеми интерактивами (`config/posts/pinned_catalog.txt`) —
одна кнопка на интерактив, по 2 в ряд, секции идут по порядку: 4 класс →
5 класс → игры → голосовалка. Его же закрепляем в канале (`pin`). Канонический
список кнопок — `config/posts/catalog_buttons.txt`: после выхода нового
интерактива дописываем туда строку и перезаливаем кнопки закрепа через
`editmarkup --buttons-file`.

## Результаты квизов

Кнопка «ОТПРАВИТЬ РЕЗУЛЬТАТ БОТУ» шлёт `{score, maxScore, topic, grade}` через
`tg.sendData` → боту приходит `message.web_app_data`. Команда `collect` осушает
очередь апдейтов и дописывает результаты в `results/results.jsonl`
(персональные данные — в .gitignore, в публичный репозиторий не попадают).
`results` печатает таблицу: игрок, счёт, тема + лучший результат.

Кнопка «ПОДЕЛИТЬСЯ РЕЗУЛЬТАТОМ» открывает встроенное меню Telegram-шеринга
со ссылкой на бота и текстом с очками; вне Telegram — `navigator.share` / буфер обмена.

- `setmenu` вешает WebApp-кнопку на кнопку меню чата с ботом (у всех пользователей).
- `send` отправляет сообщение с inline-кнопкой «🚀 Открыть» в конкретный чат.

## Первый запуск (выполнен один раз)

- [ ] Создан репозиторий на GitHub, пуш на `main`.
- [ ] GitHub Pages включился автоматически через Actions (вкладка Actions → зелёный deploy).
- [ ] Бот создан в @BotFather, токен сохранён в `config/bot_token.txt`.
- [ ] `bot_admin.py setmenu <URL>` — кнопка меню подключена к Pages.

## Замечания

- Репозиторий публичный — это условие бесплатного GitHub Pages.
  Не кладите в `drop/` файлы с личными данными.
- Telegram принимает только HTTPS — Pages отдаёт его автоматически.
- `sendData` из интерактива приходит боту как обычное `message`-апдейт:
  его можно ловить в `bot_admin.py updates` или webhook'ом позже.
