# Engineer QA Report — portfolio static site

**Дата:** 2026-11-11
**Корень проекта:** `E:\Hermes\Data\profiles\orchestrator\workspace\portfolio`
**Зона ответственности:** `scripts/serve.sh`, `scripts/qa_check.py`, `.qa/engineer-report.md`
**Чужой код не изменялся** (`index.html`, `cases/*`, `assets/*`, `scripts/check_i18n.py` — только чтение).

---

## 1. Что сделано

| Файл | Назначение |
|---|---|
| `scripts/serve.sh` | Локальный сервер: `cd` в корень проекта + `python -m http.server ${PORT:-8080}`. В шапке — как запустить и как остановить (Ctrl+C). Путь резолвится от `BASH_SOURCE`, поэтому работает из любого каталога. |
| `scripts/qa_check.py` | Самодостаточный QA-гейт (только stdlib, Python 3.8+). 5 проверок, отчёт PASS/FAIL, exit code 1 при любом FAIL. |
| `.qa/engineer-report.md` | Этот отчёт. |

Запуск гейта: `python scripts/qa_check.py` (из любого каталога; `--root` для явного пути).
Запуск сервера: `bash scripts/serve.sh` или `PORT=8099 bash scripts/serve.sh`.

### Проверки в `qa_check.py`

- **(a)** существование 9 обязательных файлов (`index.html`, 3 страницы кейсов, 3 CSS, 2 JS);
- **(b)** все относительные `href`/`src` во всех HTML резолвятся в существующие файлы (база — папка страницы;
  `mailto:`, `tel:`, `javascript:`, `data:`, `http(s):`, `//` и чистые `#фрагменты` пропускаются;
  корневые `/…` резолвятся от корня проекта; `%XX` — через `unquote`);
- **(c)** у каждого `<img>` есть непустой `alt`;
- **(d)** в JS нет `fetch(`, `import `, `export `. Сканер лексический: вырезает комментарии, строковые/
  template-литералы и regex-литералы, поэтому упоминания в комментариях и строках не дают ложного FAIL
  (такие случаи попадают в отдельный блок WARN). Дополнительно к обязательным трём токенам в WARN ловятся
  `import(` и `export{`;
- **(e)** на `index.html` ровно 3 элемента `.case-card`, и все ссылки внутри них резолвятся.

Поведение при отсутствии файлов: FAIL с понятным текстом («no HTML files found…», «missing N of M required files»),
без трейсбеков — каждый чек обёрнут в `try/except`, падение чека тоже даёт FAIL.

---

## 2. Полный вывод `qa_check.py`

```
========================================================================
 QA CHECK - portfolio static site
 root: E:\Hermes\Data\profiles\orchestrator\workspace\portfolio
 pages found: 4 | js files found: 2
========================================================================

[PASS] (a) required files exist
       all 9 required files present

[PASS] (b) relative links resolve
       63 link targets checked in 4 page(s), all resolve

[PASS] (c) <img> alt attributes
       11 <img> tag(s) checked, all have a non-empty alt

[PASS] (d) no forbidden JS constructs
       2 JS file(s) scanned, no forbidden constructs

[PASS] (e) home page case cards
       index.html: 3 .case-card elements, all their links resolve

------------------------------------------------------------------------
RESULT: PASS - 5 passed, 0 failed
------------------------------------------------------------------------
```

**EXIT=0.** WARN-блок пуст: ни `import(`, ни `export{` не найдено.

Дополнительно прогнан существующий `scripts/check_i18n.py` (не изменялся):

```
OK: all data-i18n keys resolved (145 keys, 4 pages)
EXIT=0
```

---

## 3. HTTP-коды (сервер `python -m http.server 8099`)

Сервер запущен из корня проекта в фоне, проверен `curl`, затем остановлен.

| Код | Путь |
|---|---|
| 200 | `/` |
| 200 | `/index.html` |
| 200 | `/cases/youtravel.html` |
| 200 | `/cases/finance-dashboard.html` |
| 200 | `/cases/case-3.html` |
| 200 | `/assets/css/tokens.css` |
| 200 | `/assets/css/base.css` |
| 200 | `/assets/css/components.css` |
| 200 | `/assets/js/i18n.js` |
| 200 | `/assets/js/main.js` |
| 200 | `/assets/img/youtravel/cover.svg` |
| 200 | `/assets/img/case-3/cover.svg` |
| 200 | `/assets/img/dashboard/dashboard-overview.png` |
| 404 | `/does-not-exist.html` (контрольная проверка) |

`Content-Type` для `/` — `text/html`. Реальный размер отданного тела: `/` = 6608 байт,
`/cases/youtravel.html` = 8890, `/assets/css/tokens.css` = 2345, `/assets/js/main.js` = 2534.

**Остановка сервера:** процесс завершён через `taskkill /F /PID 31508` (PID, который слушал порт).
Контроль после остановки: `netstat` — слушающих сокетов на 8099 нет (только TIME_WAIT),
`ps -W | grep http.server` — процессов нет, `curl` → `000` (connection refused). Фоновых процессов не осталось.

> Замечание по инструментам: `kill <PID>` для процесса, поднятого через фоновый terminal-сессию,
> не сработал (PID из ответа — обёртка, реальный слушатель имел другой PID), а `taskkill //F`
> падает с `Invalid argument/option` из-за отключённой конвертации MSYS-путей. Рабочий вариант —
> `taskkill /F /PID <pid>` с одинарными слэшами либо PID, найденный через `netstat -ano | grep :8099`.

---

## 4. Обнаруженные дефекты

Обязательные проверки проходят, но при ручном ревью найдены дефекты, которые гейт не ловит
(плейсхолдеры контентные, а не структурные).

### 4.1. Не заменены плейсхолдеры контактов (блокирующие для продакшена)

| Файл:строка | Значение |
|---|---|
| `index.html:36` | `href="https://t.me/USERNAME"` |
| `index.html:87` | `href="https://t.me/USERNAME"` |
| `index.html:89` | `href="mailto:EMAIL@EXAMPLE.COM"` |
| `cases/youtravel.html:120` | `href="https://t.me/USERNAME"` |
| `cases/youtravel.html:122` | `href="mailto:EMAIL@EXAMPLE.COM"` |
| `cases/finance-dashboard.html:133` | `href="https://t.me/USERNAME"` |
| `cases/finance-dashboard.html:135` | `href="mailto:EMAIL@EXAMPLE.COM"` |
| `cases/case-3.html:101` | `href="https://t.me/USERNAME"` |
| `cases/case-3.html:103` | `href="mailto:EMAIL@EXAMPLE.COM"` |

Каждый случай помечен в коде комментарием `TODO`, то есть это осознанная заглушка, но в продакшене
ссылки будут вести на несуществующий ник и адрес. **Рекомендация:** заменить до деплоя; при желании
вынести контакты в одну константу/словарь, чтобы не править 9 мест.

### 4.2. `cases/case-3.html` — страница-заглушка

Страница существует, ссылки резолвятся, но контент неполный (TODO в самом файле):

- строка 28 — «заменить заглушки на реальные данные кейса»;
- строка 55 — «вписать задачу, продукт и ограничения»;
- строка 63 — «перечислить реальные роли и зоны ответственности»;
- строка 75 — «заменить плейсхолдер на скриншоты экранов»;
- строка 91 — «добавить проверяемые результаты без выдуманных цифр».

**Рекомендация:** либо дополнить кейс до деплоя, либо скрыть карточку на `index.html` до готовности.

### 4.3. `cases/youtravel.html:77`

`cover.svg` используется как плейсхолдер вместо реальных скриншотов экранов (помечено TODO).
Сейчас у страницы нет растровых скриншотов — только SVG-заглушка на 5 КБ.

---

## 5. Что проверено дополнительно и оказалось в порядке

- Дубликатов `id` внутри страниц нет (сканирование всех `*.html`).
- В CSS нет ни одного `url(...)` — внешних шрифтов и картинок через CSS нет, битых ссылок оттуда быть не может.
- `srcset`, `poster`, `data-src` не используются — всех ссылок касается проверка (b).
- Все 63 ссылки и все 11 `img` проверены, битых нет.
- `assets/js/main.js` — только DOM API + `localStorage` в `try/catch`, `fetch`/`import`/`export` отсутствуют:
  сайт работает по `file://`. Это подтверждено и проверкой (d), и чтением кода.
- Сервер отдаёт все страницы и ассеты с кодом 200, несуществующий путь — 404.

---

## 6. Рекомендации по деплою

Сайт — чистая статика без сборки, поэтому подходит любой статический хостинг; сборочный шаг не нужен.
**Netlify** — лучший выбор: бесплатный тариф, деплой из git или drag-and-drop, свой домен с бесплатным
HTTPS (Let's Encrypt) из коробки, автоматические превью-деплои для PR.
**GitHub Pages** — проще всего, если репозиторий публичный (на бесплатном тарифе) и не нужны формы:
домен задаётся через `CNAME`-файл, HTTPS включается в настройках.
**Vercel** — тоже подойдёт, но заточен под Next.js; для голой статики это избыточный инструмент.
Для своего домена в любом случае: добавить запись `CNAME` (или `A`/`AAAA` на IP провайдера) у регистратора,
включить принудительный HTTPS и редирект `www` ↔ без `www`, а для `assets/` выставить долгий кэш.
Перед деплоем заменить плейсхолдеры из раздела 4.1 и перепроверить `python scripts/qa_check.py`.

---

## 7. Итог

- `qa_check.py`: **PASS, 5/5**, exit code 0.
- Все страницы и ассеты отдаются с HTTP 200, сервер остановлен, фоновых процессов нет.
- Блокирующих структурных дефектов нет; требуют внимания только контентные плейсхолдеры (раздел 4).

> Примечание: каталог `.qa/` указан в `.gitignore`, поэтому этот отчёт не попадёт в коммит — это ожидаемо
> для QA-артефактов, но стоит держать в виду, если отчёт нужен в репозитории.
