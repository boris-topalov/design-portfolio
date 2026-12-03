# Redesign QA — сохранность светлой версии и автоматические гейты

**Дата:** 2026-11-14
**Корень проекта:** `E:\Hermes\Data\profiles\orchestrator\workspace\portfolio`
**Ветка:** `main` (HEAD = `a57e58e`)
**Зона ответственности:** `scripts/qa_check.py`, `scripts/contrast_check.py`, `.qa/qa-report-redesign.md`
**Ограничения соблюдены:** HTML/CSS/JS не правились, `git commit`/`push` не выполнялись, фоновых процессов не осталось.

> Редизайн шёл параллельно: на момент снятия вывода (14.11.2026, 13:07) в рабочем дереве уже лежали
> изменения дизайнера (`assets/css/*`) и разработчика (`index.html`, `cases/*`, `assets/js/*`, `README.md`),
> а также новые файлы `assets/fonts/`, `assets/img/glow.svg`, `assets/img/grain.svg`, `.design/design-notes-v2.md`.
> Мои изменения — только `scripts/qa_check.py` (M), `scripts/contrast_check.py` (новый) и артефакты в `.qa/`.

---

## 1. Сохранность светлой версии (до редизайна)

Тег и ветка созданы на коммите, в котором ещё нет ни одного изменения редизайна:

```
$ git tag light-classic-v1 HEAD
$ git branch light-classic HEAD

$ git log --oneline -3
a57e58e chore: merge GitHub initial README (keep project README)
e169afa Initial commit
5b54c2a feat: portfolio site - design system, 4 pages, RU/EN i18n, QA gates, case research

$ git tag
light-classic-v1

$ git branch -v
  light-classic a57e58e chore: merge GitHub initial README (keep project README)
* main          a57e58e chore: merge GitHub initial README (keep project README)
```

| Ссылка | Тип | Коммит |
|---|---|---|
| `light-classic-v1` | lightweight tag | `a57e58ea810fea3e4996030f13c54c47d6825aa1` |
| `light-classic` | branch | `a57e58e` |

Скрипт создания идемпотентен: при повторном запуске наличие проверяется через
`git rev-parse --verify -q refs/tags/light-classic-v1` / `refs/heads/light-classic`, и повторное создание не падает.

**Как вернуться к светлой версии** (осторожно: снесёт незакоммиченные правки редизайна):

```bash
git stash push -u -m "redesign-wip"     # спрятать текущую работу
git switch light-classic                # посмотреть/собрать светлую версию
git switch main && git stash pop        # вернуться к редизайну
```

**Публикация защиты на GitHub** — на усмотрение оркестратора (я не пушил):
`git push origin light-classic-v1 light-classic`.

---

## 2. Что расширено в `scripts/qa_check.py`

Проверки (a)–(e) не изменены ни в логике, ни в формулировках. Добавлены (f)–(j); каждая обёрнута
в общий `run_check()` (падение чека = FAIL, без трейсбека), отчёт PASS/FAIL, `exit 1` при любом FAIL.

| Чек | Что проверяет | Как читать FAIL |
|---|---|---|
| **(f)** theme markup | на **каждой** HTML-странице: `data-theme` на `<html>`; интерактивный элемент `id="themeToggle"`; интерактивный элемент с классом `header-cta`; элемент с классом `hero__title` **или** `case-hero` | В сообщении указана страница и, где возможно, строка. «data-theme is empty» — атрибут есть, но пустой |
| **(g)** dark block + contract | в CSS есть селектор `[data-theme="dark"]` (допускаются кавычки/пробелы/регистр) и объявлены все токены контракта: `--accent`, `--grad-1…--grad-4`, `--fs-display`, `--font-display` | Перечислены отсутствующие токены; «dark theme block missing» — нет ни одного селектора тёмной темы |
| **(h)** local @font-face | каждый `@font-face` ссылается через `url()` на **локальный** файл, лежащий под `assets/fonts/`, файл существует и **> 50 KB** (51 200 байт) | Сообщение различает: внешний URL / `data:` URI / файл вне `assets/fonts` / файл не найден / файл меньше порога (с размером в байтах) |
| **(i)** offline CSS | в CSS нет внешних адресов: `url(http…)`, `url(https…)`, `url(//…)`, а также `@import` с внешним адресом | Файл:строка + сам адрес. `data:`-URI не считаются внешними (офлайн-совместимы) |
| **(j)** i18n для новых компонентов | в `assets/js/i18n.js` есть ключи для трёх концептов: `theme`, `request-card`, `header-cta` | Печатается, какого концепта нет и по какому шаблону искали |

Устойчивость реализации:

- `@font-face`/`url()` ищутся **после вырезания CSS-комментариев** (закомментированный `@import url(http…)`
  не даст ложного FAIL), позиции при этом сохраняются — номера строк точные.
- Шаблоны (j) терпимы к стилю имён: `theme.toggle` / `themeToggle` / `header.theme`;
  `requestCard.*`, `request-card.*` и короткое пространство `request.*` — всё принимается
  (сейчас в проекте используются `theme.toDark/toLight`, `header.cta`, `requestCard.*`).
- (g) ищет токены регуляркой `имя\s*:` — поэтому `--accent` не «срабатывает» от `--accent-strong`.
- (f) считает «кнопкой» и `<button>`, и `<a>`: `header-cta` в проекте — ссылка, `themeToggle` — кнопка.

**Негативная проверка** (синтетический проект в скретче): страница без `data-theme`/тумблера,
CSS с внешним `@import` и `@font-face url(https://…)`, словарь без новых ключей →
(f), (g), (h), (i), (j) дали FAIL с корректными файлами и строками. Гейт не «зелёный по умолчанию».

---

## 3. Полный вывод `scripts/qa_check.py` (снят 14.11.2026 13:07)

```
========================================================================
 QA CHECK - portfolio static site
 root: E:\Hermes\Data\profiles\orchestrator\workspace\portfolio
 pages found: 4 | js files found: 2 | css files found: 3
========================================================================

[PASS] (a) required files exist
       all 9 required files present

[PASS] (b) relative links resolve
       70 link targets checked in 4 page(s), all resolve

[PASS] (c) <img> alt attributes
       10 <img> tag(s) checked, all have a non-empty alt

[PASS] (d) no forbidden JS constructs
       2 JS file(s) scanned, no forbidden constructs

[FAIL] (e) home page case cards
       index.html: expected exactly 3 .case-card elements, found 2

[PASS] (f) theme markup on every page
       4 page(s): data-theme=dark on <html>, #themeToggle, .header-cta and hero title present

[PASS] (g) dark theme block + token contract in CSS
       dark theme block defined in: assets/css/components.css, assets/css/tokens.css
       contract tokens defined: --accent (assets/css/tokens.css), --grad-1 (assets/css/tokens.css), --grad-2 (assets/css/tokens.css), --grad-3 (assets/css/tokens.css), --grad-4 (assets/css/tokens.css), --fs-display (assets/css/tokens.css), --font-display (assets/css/tokens.css)

[PASS] (h) local @font-face font files
       1 @font-face rule(s) checked; local fonts: assets/fonts/Manrope-Variable.woff2 (53788 bytes)

[PASS] (i) no external URLs in CSS (offline)
       3 CSS url() reference(s) checked, no external domains found

[PASS] (j) i18n keys for new components
       assets/js/i18n.js: theme: theme.toDark, theme.toLight; request-card: requestCard.cta, requestCard.label, requestCard.text, requestCard.title; header-cta: header.cta

------------------------------------------------------------------------
RESULT: FAIL - 9 passed, 1 failed
------------------------------------------------------------------------
```

**EXIT = 1.** Полный вывод также сохранён в `.qa/qa_check-output.txt`.

---

## 4. `scripts/contrast_check.py` — новый скрипт

Самодостаточный (только stdlib, Python 3.8+), читает `assets/css/tokens.css`:

```
python scripts/contrast_check.py
python scripts/contrast_check.py --root <путь>        # другой корень
python scripts/contrast_check.py --tokens <файл.css>  # явный файл токенов
```

**Как разбираются темы.** CSS парсится на правила (с рекурсией в `@media`/`@supports`/`@layer`/
`@container`), комментарии вырезаются с сохранением смещений (номера строк точные).
Объявления раскладываются по контекстам по селектору:

- `:root`, `html`, `body`, `*` (безусловные) → **base** (общие константы);
- `[data-theme="light"]` → **light**;
- `[data-theme="dark"]` → **dark**;
- `:not([data-theme])` → **default** (тема до инициализации / без JS).

Итог: **light = base + light**, **dark = base + default + dark** — повторяет каскад для схемы
«общая база + переопределения на тему», по которой написан `tokens.css`.

**Что считается.** Цвета: `#rgb/#rgba/#rrggbb/#rrggbbaa`, `rgb()/rgba()`, `hsl()/hsla()`,
одноуровневые `var()` с фолбэком. Альфа домешивается на фон темы; для градиентов берётся
**худший** стоп (консервативно). Формула — WCAG 2.1: sRGB → линеаризация → относительная яркость →
`(L1+0.05)/(L2+0.05)`.

**Пары и пороги.**

| Пара | Порог | Влияет на exit code |
|---|---|---|
| `--text` на `--bg` | ≥ 4.5 (обычный текст, SC 1.4.3) | да |
| `--muted` на `--bg` | ≥ 4.5 | да |
| `--on-accent` на `--accent` | ≥ 4.5 | да |
| `--text` на `#D9C3AB` (если в токенах есть такой цвет; сейчас это `--brand-5`) | ≥ 4.5 | да (SKIP, если цвета нет) |
| `--text` на `--grad-2` | ≥ 3.0 (крупный текст / UI, SC 1.4.11) | нет — **advisory** |
| `--text` на `--grad-4` | ≥ 3.0 | нет — **advisory** |

Почему градиентные пары не гейтят exit code: `--grad-2`/`--grad-4` — декоративные заливки, а цвет
текста поверх них задаёт компонент, а не токен темы: `.hero, .hero--dark, .case-hero` и
`.cta-band, .case-cta` в `assets/css/components.css` выставляют локальный скоуп
`color: #FFFFFF; --text: #FFFFFF;` (строки ~424–441 и ~1128–1144). Сравнение «--text темы против
градиента» для светлой темы дало бы ложный провал, поэтому такие пары печатаются с пометкой `*`
и не влияют на код возврата.

Вывод — таблица `THEME / PAIR / FG / BG / RATIO / MIN / RESULT` плюс расшифровка всех семи токенов
с номерами строк и признаком наличия песочного токена.

---

## 5. Полный вывод `scripts/contrast_check.py` (снят 14.11.2026 13:07)

```
========================================================================
 CONTRAST CHECK - portfolio design tokens (WCAG 2.1)
 file: assets/css/tokens.css
 thresholds: normal text >= 4.5 | large text / UI >= 3.0
========================================================================

LIGHT THEME
   --accent     = #E85002   (tokens.css:119)
   --bg         = #F9F9F9   (tokens.css:111)
   --text       = #0A0A0A   (tokens.css:115)
   --muted      = #646464   (tokens.css:116)
   --on-accent  = #0A0A0A   (tokens.css:125)
   --grad-2     = radial-gradient(120% 120% at 50% 100%, #F16001 0%, #C10801 45%, rgba(0, 0, 0, 0) 78%)   (tokens.css:46)
   --grad-4     = radial-gradient(120% 90% at 15% 0%, #1A0E06 0%, #000000 58%, #000000 100%)   (tokens.css:48)
   #D9C3AB      = #D9C3AB found

THEME  PAIR                     FG        BG         RATIO   MIN  RESULT
---------------------------------------------------------------------------
light  text on bg               #0A0A0A   #F9F9F9    18.80   4.5  PASS
light  muted on bg              #646464   #F9F9F9     5.62   4.5  PASS
light  on-accent on accent      #0A0A0A   #E85002     5.26   4.5  PASS
light  text on sand #D9C3AB     #0A0A0A   #D9C3AB    11.64   4.5  PASS
light  text on grad-2           #0A0A0A   #C10801     3.11   3.0  PASS *
light  text on grad-4           #0A0A0A   #1A0E06     1.05   3.0  FAIL *

DARK THEME
   --accent     = #E85002   (tokens.css:158)
   --bg         = #000000   (tokens.css:150)
   --text       = #FFFFFF   (tokens.css:154)
   --muted      = #A7A7A7   (tokens.css:155)
   --on-accent  = #0A0A0A   (tokens.css:164)
   --grad-2     = radial-gradient(120% 120% at 50% 100%, #F16001 0%, #C10801 45%, rgba(0, 0, 0, 0) 78%)   (tokens.css:46)
   --grad-4     = radial-gradient(120% 90% at 15% 0%, #1A0E06 0%, #000000 58%, #000000 100%)   (tokens.css:48)
   #D9C3AB      = #D9C3AB found

THEME  PAIR                     FG        BG         RATIO   MIN  RESULT
---------------------------------------------------------------------------
dark   text on bg               #FFFFFF   #000000    21.00   4.5  PASS
dark   muted on bg              #A7A7A7   #000000     8.73   4.5  PASS
dark   on-accent on accent      #0A0A0A   #E85002     5.26   4.5  PASS
dark   text on sand #D9C3AB     #FFFFFF   #D9C3AB     1.70   4.5  FAIL
dark   text on grad-2           #FFFFFF   #F16001     3.27   3.0  PASS *
dark   text on grad-4           #FFFFFF   #1A0E06    18.93   3.0  PASS *

------------------------------------------------------------------------
 * advisory pair (large text / UI, >= 3.0): printed for information and
   NOT counted in the exit code — those gradients are decorative washes,
   the component on top sets its own text colour (.hero: #FFFFFF etc.).
------------------------------------------------------------------------
ADVISORY notices (not counted in the exit code):
   - light: text on grad-4 = 1.05:1 (min 3.0)

RESULT: FAIL — 7/8 gating pairs pass, 1 gating failure(s), 0 problem(s)
------------------------------------------------------------------------
```

**EXIT = 1.** Полный вывод сохранён в `.qa/contrast_check-output.txt`.

---

## 6. Найденные проблемы

### P1 — (e) `index.html`: 2 `.case-card` вместо 3 (решение продукта/оркестратора)

| Файл:строка | Факт |
|---|---|
| `index.html:63` | `.case-card` → `cases/youtravel.html` |
| `index.html:70` | `.case-card` → `cases/finance-dashboard.html` |
| `index.html:77` | `<aside class="request-card">` — третья ячейка сетки теперь карточка запроса (NDA) |

Проверка (e) (существовала до редизайна) требует ровно 3 `.case-card`. Сейчас их 2 — это осознанное
изменение вёрстки, а не поломка. **Решение за оркестратором:** либо вернуть третью карточку кейса,
либо (после стабилизации макета) изменить контракт проверки (например, «2 `.case-card` + 1 `.request-card`»).
Я (e) не менял: инструкция — не ломать текущие проверки.

### P2 — тёмная тема: `--text` (#FFFFFF) на песке `#D9C3AB` = **1.70:1**

| Файл:строка | Токен/значение |
|---|---|
| `assets/css/tokens.css:21` | `--brand-5: #D9C3AB` — из-за этого токена пара стала обязательной (условие «если такой токен есть» выполнено) |
| `assets/css/tokens.css:154` | dark `--text: #FFFFFF` |

Пара из требований задачи честно проваливается: белый текст на песочном фоне нечитаем.
Фактически в CSS сейчас `#D9C3AB` используется **только как стоп градиента** (`--brand-5`,
`--grad-1:46`, `--grad-text:52`, ховер кнопки `components.css:401`), фоном под `--text` он нигде не стоит,
а `design-notes-v2.md` прямо фиксирует «`#000000` на `#D9C3AB` = 12.34:1 — текст на песочной плашке»
(пересчёт скриптом: `#0A0A0A` на песке = **11.64:1**). **Варианты закрытия:**
(1) дизайнер подтверждает, что песок — только градиент и текст на него не кладётся → пару перевести в
advisory в спецификации; (2) ввести токен тёмного шрифта для песочных плашек (например `--text-on-sand: #0A0A0A`)
и проверять его. Пока гейт красный — это корректный сигнал, а не баг скрипта.

### P3 — advisory: светлая тема, `--text` на `--grad-4` = 1.05:1 (не дефект)

`components.css` (~424–441, ~1128–1144) переопределяют внутри градиентных блоков `--text: #FFFFFF`,
поэтому тёмный текст светлой темы на near-black градиенте не встречается. Пара печатается как
справочная (см. §4) и на exit code не влияет.

### P4 — плейсхолдеры контактов: 18 ссылок (блокирующе для публикации)

| Файл | Вхождений `t.me/USERNAME` + `mailto:EMAIL@EXAMPLE.COM` |
|---|---|
| `index.html` | 6 (в т.ч. **`index.html:31` — новый `header-cta` в шапке**, `:51`, `:82`) |
| `cases/youtravel.html` | 4 |
| `cases/finance-dashboard.html` | 4 |
| `cases/case-3.html` | 4 |

На месте Telegram-ника стоит `USERNAME`, e-mail — `EMAIL@EXAMPLE.COM`. Раньше это были кнопки в
контентных блоках, теперь одна из них — постоянный `header-cta` в шапке, то есть битая ссылка видна на
каждой странице в первом экране. Заменить до деплоя (или вынести в один словарь/константу).

### P5 — расхождение в документации по контрасту оранжевого (мелочь)

`design-notes-v2.md` (§3): `#0A0A0A` на `#E85002` = **5.58:1**; комментарий `tokens.css:165` —
**5.23:1**; пересчёт по WCAG — **5.26:1** (для сравнения: `#FFFFFF` на `#E85002` = **3.76:1**, это в
заметках верно). На гейт не влияет (5.26 ≥ 4.5), но цифру 5.58 в заметках стоит поправить.

### P6 — запас по размеру шрифта к порогу (h) всего 2 588 байт

`assets/css/base.css:13-15` → `url("../fonts/Manrope-Variable.woff2")`; файл **53 788 байт** при пороге
**51 200**. Если при оптимизации/сабсете шрифт ужмётся ниже 50 KB, проверка (h) покраснеет —
это ожидаемое поведение, просто держите в уме.

### P7 — косметика (i): `url()` внутри `@import` учитывался дважды в счётчике

Сообщения дедуплицируются, но счётчик «N CSS url() reference(s) checked» считает и вложенный `url()`.
На вердикт не влияет.

### P8 — гигиена репозитория: `scripts/__pycache__/qa_check.cpython-314.pyc` **отслеживается git**

Проверка `git ls-files scripts/__pycache__` показывает скомпилированный байткод в индексе, а `.gitignore`
его не исключает — любой прогон/`py_compile` грязнит рабочее дерево. Я вернул файл к версии из HEAD
после проверки синтаксиса, но правильнее добавить в `.gitignore` строки `__pycache__/` и `*.pyc`
и убрать файл из индекса (`git rm --cached scripts/__pycache__/*.pyc`). Это решение оркестратора —
`.gitignore` я не трогал.

---

## 7. Что проверено и оказалось в порядке

- **Офлайн:** в CSS нет ни одного внешнего адреса; графика — локальные `assets/img/grain.svg`,
  `assets/img/glow.svg` (`tokens.css:60-61`), шрифт — локальный woff2. Сайт остаётся работоспособным
  по `file://`.
- **Шрифт:** `assets/fonts/Manrope-Variable.woff2` (переменный), `@font-face` в `base.css:13`,
  на всех 4 страницах стоит `<link rel="preload" … as="font" type="font/woff2" crossorigin>`
  (crossorigin для шрифтов нужен даже на своём origin — сделано правильно).
- **Тема до первой отрисовки:** на всех 4 страницах в `<head>` есть инлайн-скрипт
  `localStorage.getItem('portfolio.theme')` → `data-theme`, то есть вспышки чужой темы не будет,
  даже если `main.js` ещё не выполнился.
- **Тумблер темы:** `index.html:25` — `<button class="theme-toggle" id="themeToggle">` (иконка SVG,
  текст не перезаписывается, обновляется только локализованный `aria-label` — `main.js:96-108`).
- **Контракт токенов:** все семь токенов объявлены; тёмная тема — `[data-theme="dark"], html:not([data-theme])`
  (тёмная — по умолчанию, в т.ч. без JS) — `tokens.css:148-149`.
- **i18n:** `python scripts/check_i18n.py` → `OK: all data-i18n keys resolved (153 keys, 4 pages)`, EXIT=0.
- **Ссылки/alt:** 70 относительных ссылок и 10 `<img>` — все валидны.

---

## 8. Чек-лист проверки после завершения редизайна

Прогнать по порядку; гейты — первыми.

1. `python scripts/qa_check.py` → все (a)–(j) PASS, EXIT=0 (сейчас (e) красная — см. P1).
2. `python scripts/contrast_check.py` → 8/8 gating-пар PASS, EXIT=0 (сейчас 7/8 — см. P2).
3. `python scripts/check_i18n.py` → EXIT=0 (153 ключа; после новых текстов число вырастет).
4. **Обе темы × две ширины:** 1440 и 390 (плюс промежуточные 900/640/420).
   - тёмная (по умолчанию) и светлая: `html[data-theme]` переключается, нигде нет светлого текста
     на светлом/тёмного на тёмном фоне;
   - горизонтального скролла нет: `document.documentElement.scrollWidth === clientWidth`;
   - крупные заголовки не расползаются и не ломаются по одному слову; сетка кейсов 3→2→1,
     на 390 карточка `.request-card` не вылезает из контейнера;
   - шапка (sticky) не перекрывает контент, `header-cta` не сжимается в «Написать…».
5. **Переключение темы:** клик по `#themeToggle` меняет `data-theme`, иконка/`aria-label` меняются,
   после перезагрузки выбор сохраняется (`localStorage['portfolio.theme']`), в шапке нет вспышки
   другой темы (проверить с «медленной» сетью или жёстким reload).
6. **Переключение языка:** `#langToggle` меняет RU↔EN на всех 4 страницах, включая новые тексты
   (`theme.*`, `header.cta`, `requestCard.*`), `aria-label` тумблера темы переводится; выбор
   сохраняется (`localStorage['portfolio.lang']`); после смены языка нет «прыжка» вёрстки
   (EN-строки длиннее — проверить шапку и hero на 390).
7. **Шрифт:** в DevTools → Network виден запрос `Manrope-Variable.woff2` со статусом 200 и типом
   `font/woff2`, ровно один раз; нет запросов к внешним доменам (офлайн-режим: открыть
   `index.html` двойным кликом при выключенной сети — всё должно отрисоваться).
8. **Контраст вручную на живых экранах:** кнопки (`--on-accent` на оранжевом), muted-подписи,
   градиентные заголовки (сейчас текст залит градиентом `--grad-text` — проверить читаемость
   на светлой теме и на 390, где кегль меньше).
9. **Доступность/клавиатура:** Tab по шапке — видимый `:focus-visible` на логотипе, навигации,
   `header-cta`, `#themeToggle`, `#langToggle`; Enter/Space на тумблерах работают; цели ≥ 44px.
10. **Публикация:** заменить 18 плейсхолдеров (P4), затем повторить п.1–3 и запушить `main`.

---

## 9. Ограничения скриптов (честно)

- `qa_check.py` (f) проверяет **наличие** `data-theme`, а не допустимость значения; (g) ищет токены
  текстом по CSS, а не по вычисленному каскаду (переменная, объявленная в `:root`, считается
  объявленной для обеих тем — это соответствует контракту «токен есть»).
- `contrast_check.py` аппроксимирует каскад по контекстам селекторов; локальные переопределения
  внутри компонентов (`.hero { --text: #FFFFFF }`) намеренно не учитываются — поэтому градиентные
  пары и вынесены в advisory. `color-mix()`/вложенные `var()` не разворачиваются полностью:
  из значения берутся все явные цвета, и оценивается худший.
- Оба скрипта — статические: они не открывают браузер и не проверяют рантайм (переключение темы
  и языка, реальную загрузку шрифта). Это делает чек-лист §8.

---

## 10. Итог

- Светлая версия защищена: тег `light-classic-v1` и ветка `light-classic` на `a57e58e`.
- `qa_check.py`: **9/10 PASS**, EXIT=1 — единственный FAIL `(e)` вызван осознанной заменой третьей
  карточки кейса на `.request-card` (P1, нужно решение).
- `contrast_check.py`: **7/8 gating-пар PASS**, EXIT=1 — провал `dark: --text (#FFFFFF) на #D9C3AB = 1.70:1`
  (P2, дизайнерское решение: песок не должен нести `--text`).
- Advisory (не гейтит): `light: --text на --grad-4 = 1.05:1` — ложный сигнал, текст там задаётся компонентом.
- Всё остальное из редизайна (офлайн, локальный шрифт, анти-FOUC, тумблеры, i18n) — в порядке.

> Каталог `.qa/` в `.gitignore`, поэтому отчёт и сырые логи выводов (`qa_check-output.txt`,
> `contrast_check-output.txt`) не попадут в коммит — как и в предыдущем отчёте. Если отчёт нужен
> в репозитории, его надо положить вне `.qa/` (например, `docs/qa-redesign.md`).

---

## 11. Правки после ревью техлида

**Дата:** 2026-11-14 (вторая итерация). **Коммит не выполнялся.**

### 11.1 `scripts/qa_check.py` — проверка (e) под лейаут F4

Контракт обновлён с «ровно 3 `.case-card`» на утверждённый редизайном лейаут:
**ровно 2 `.case-card` + ровно 1 `.request-card`**, у `.request-card` обязательна
ссылка на Telegram, все ссылки карточек должны резолвиться.

- Новые константы: `EXPECTED_CASE_CARDS = 2`, `EXPECTED_REQUEST_CARDS = 1`,
  `CARD_CLASSES`, `TELEGRAM_LINK_PREFIXES` (`https://t.me/`, `http://t.me/`,
  `https://telegram.me/`, `http://telegram.me/`, `tg://resolve?domain=`).
- `PageParser` собирает рамки обоих классов: `self.cards` (`.case-card`) и
  `self.request_cards` (`.request-card`), закрытие рамок — по глубине стека,
  как и раньше.
- `check_home_cards()` переписан; сообщения объясняют ожидаемое состояние:
  - `index.html: expected exactly 2 .case-card elements (current home layout: 2 case cards + 1 .request-card), found N`
  - `index.html: expected exactly 1 .request-card element (the NDA block next to the 2 case cards), found N`
  - `index.html:<line>: .request-card #1 has no Telegram link (expected href starting with "https://t.me/", "http://t.me/" or "tg://resolve?domain=")`
- Проверки (a)–(d) и (f)–(j) не изменены (правки только в (e), парсере
  карточек и docstring).
- Негативная проверка на синтетическом `index.html` в скретче:

```
=== A: 3 case-cards, no request-card ===
PASS=False
    index.html: expected exactly 2 .case-card elements (current home layout: 2 case cards + 1 .request-card), found 3
    index.html: expected exactly 1 .request-card element (the NDA block next to the 2 case cards), found 0

=== B: 2 case-cards + request-card WITHOUT telegram ===
PASS=False
    index.html:4: .request-card #1 has no Telegram link (expected href starting with "https://t.me/", "http://t.me/" or "tg://resolve?domain=")
    index.html:4: .request-card #1 href="/cases/x.html" -> not found (...)

=== C: correct layout (2 + 1 with t.me) ===
PASS=True
    index.html: 2 .case-card + 1 .request-card with a Telegram CTA, all links resolve
```

### 11.2 `scripts/contrast_check.py` — песочная пара переведена в ADVISORY

Аудит фактического использования (`grep -rn -i -E "D9C3AB|brand-5" assets/css/`):

| Файл:строка | Объявление | Роль |
|---|---|---|
| `assets/css/tokens.css:21` | `--brand-5: #D9C3AB;   /* gradient stop, warm sand */` | токен; через `var()` не используется нигде |
| `assets/css/tokens.css:46` | `--grad-1: linear-gradient(... #D9C3AB 100%);` | стоп градиента |
| `assets/css/tokens.css:52` | `--grad-text: linear-gradient(... #D9C3AB 100%);` | стоп градиента |
| `assets/css/components.css:405` | `background-image: linear-gradient(100deg, #F16001 0%, #E85002 45%, #D9C3AB 100%);` | стоп градиента `.btn--primary:hover` |

Точные цитаты из файлов:

```
tokens.css:21:  --brand-5: #D9C3AB;   /* gradient stop, warm sand */
tokens.css:46:  --grad-1: linear-gradient(100deg, #000000 0%, #C10801 42%, #F16001 72%, #D9C3AB 100%);
tokens.css:52:  --grad-text: linear-gradient(100deg, #F16001 0%, #E85002 42%, #D9C3AB 100%);
components.css:405:  background-image: linear-gradient(100deg, #F16001 0%, #E85002 45%, #D9C3AB 100%);
```

Объявлений `color: ...#D9C3AB` / `color: var(--brand-5)` в CSS **нет**.
Единственный элемент, чья заливка доходит до песка (`.btn--primary:hover`),
сохраняет `color: var(--on-accent)` (#0A0A0A), то есть на песке лежит тёмный
текст (11.64:1). Белый `--text` тёмной темы на песке не встречается нигде —
гипотетические 1.70:1 не являются дефектом вёрстки. `--grad-text`, кстати,
применяется как `background-clip: text; color: transparent` на
`.hero__title em` (`components.css:547-557`), то есть песок там — часть самого
градиентного текста, а не фон под ним.

Что сделано в скрипте:

- В `PAIR_SPECS` у пары `"text on sand #D9C3AB"` `gating` переключён с `True`
  на `False`: строка таблицы помечена `*`, пояснение печатается и в таблице,
  и в блоке `ADVISORY notices`, на exit code не влияет.
- Docstring и финальный блок скрипта документируют аудит и причину; условие
  SKIP («ни один токен не резолвится в #D9C3AB») сохранено.
- Токен `--text-on-sand` **не добавлялся** — только по согласованию с дизайнером.
  Если песок позже станет фоном под текстом, пару нужно вернуть в gating и
  завести токен.
- Итог: **6/6 gating-пар PASS**, EXIT=0 (было 7/8 и FAIL по этой паре).

### 11.3 `.gitignore` и индекс git

```diff
 .DS_Store
 Thumbs.db
 *.tmp
 .qa/
+__pycache__/
+*.pyc
```

```
$ git rm --cached scripts/__pycache__/qa_check.cpython-314.pyc
rm 'scripts/__pycache__/qa_check.cpython-314.pyc'

$ git ls-files | grep -iE 'pycache|\.pyc'
(none)
```

Файл остался на диске, но теперь игнорируется; в `git status` только снятие с
отслеживания (`D  scripts/__pycache__/qa_check.cpython-314.pyc`). Коммит не
делался.

### 11.4 Полный вывод прогонов после правок

`python scripts/qa_check.py`:

```text
========================================================================
 QA CHECK - portfolio static site
 root: E:\Hermes\Data\profiles\orchestrator\workspace\portfolio
 pages found: 4 | js files found: 2 | css files found: 3
========================================================================

[PASS] (a) required files exist
       all 9 required files present

[PASS] (b) relative links resolve
       70 link targets checked in 4 page(s), all resolve

[PASS] (c) <img> alt attributes
       10 <img> tag(s) checked, all have a non-empty alt

[PASS] (d) no forbidden JS constructs
       2 JS file(s) scanned, no forbidden constructs

[PASS] (e) home page case cards
       index.html: 2 .case-card + 1 .request-card with a Telegram CTA, all links resolve

[PASS] (f) theme markup on every page
       4 page(s): data-theme=dark on <html>, #themeToggle, .header-cta and hero title present

[PASS] (g) dark theme block + token contract in CSS
       dark theme block defined in: assets/css/components.css, assets/css/tokens.css
       contract tokens defined: --accent (assets/css/tokens.css), --grad-1 (assets/css/tokens.css), --grad-2 (assets/css/tokens.css), --grad-3 (assets/css/tokens.css), --grad-4 (assets/css/tokens.css), --fs-display (assets/css/tokens.css), --font-display (assets/css/tokens.css)

[PASS] (h) local @font-face font files
       1 @font-face rule(s) checked; local fonts: assets/fonts/Manrope-Variable.woff2 (53788 bytes)

[PASS] (i) no external URLs in CSS (offline)
       3 CSS url() reference(s) checked, no external domains found

[PASS] (j) i18n keys for new components
       assets/js/i18n.js: theme: theme.toDark, theme.toLight; request-card: requestCard.cta, requestCard.label, requestCard.text, requestCard.title; header-cta: header.cta

------------------------------------------------------------------------
RESULT: PASS - 10 passed, 0 failed
------------------------------------------------------------------------
```

**EXIT = 0.**

`python scripts/contrast_check.py`:

```text
========================================================================
 CONTRAST CHECK - portfolio design tokens (WCAG 2.1)
 file: assets/css/tokens.css
 thresholds: normal text >= 4.5 | large text / UI >= 3.0
========================================================================

LIGHT THEME
   --accent     = #E85002   (tokens.css:119)
   --bg         = #F9F9F9   (tokens.css:111)
   --text       = #0A0A0A   (tokens.css:115)
   --muted      = #646464   (tokens.css:116)
   --on-accent  = #0A0A0A   (tokens.css:125)
   --grad-2     = radial-gradient(120% 120% at 50% 100%, #F16001 0%, #C10801 45%, rgba(0, 0, 0, 0) 78%)   (tokens.css:46)
   --grad-4     = radial-gradient(120% 90% at 15% 0%, #1A0E06 0%, #000000 58%, #000000 100%)   (tokens.css:48)
   #D9C3AB      = #D9C3AB found

THEME  PAIR                     FG        BG         RATIO   MIN  RESULT   
---------------------------------------------------------------------------
light  text on bg               #0A0A0A   #F9F9F9    18.80   4.5  PASS     
light  muted on bg              #646464   #F9F9F9     5.62   4.5  PASS     
light  on-accent on accent      #0A0A0A   #E85002     5.26   4.5  PASS     
light  text on sand #D9C3AB     #0A0A0A   #D9C3AB    11.64   4.5  PASS *     (advisory: #D9C3AB is a decorative gradient stop, not a text background)
light  text on grad-2           #0A0A0A   #C10801     3.11   3.0  PASS *   
light  text on grad-4           #0A0A0A   #1A0E06     1.05   3.0  FAIL *   

DARK THEME
   --accent     = #E85002   (tokens.css:167)
   --bg         = #000000   (tokens.css:159)
   --text       = #FFFFFF   (tokens.css:163)
   --muted      = #A7A7A7   (tokens.css:164)
   --on-accent  = #0A0A0A   (tokens.css:173)
   --grad-2     = radial-gradient(120% 120% at 50% 100%, #F16001 0%, #C10801 45%, rgba(0, 0, 0, 0) 78%)   (tokens.css:46)
   --grad-4     = radial-gradient(120% 90% at 15% 0%, #1A0E06 0%, #000000 58%, #000000 100%)   (tokens.css:48)
   #D9C3AB      = #D9C3AB found

THEME  PAIR                     FG        BG         RATIO   MIN  RESULT   
---------------------------------------------------------------------------
dark   text on bg               #FFFFFF   #000000    21.00   4.5  PASS     
dark   muted on bg              #A7A7A7   #000000     8.73   4.5  PASS     
dark   on-accent on accent      #0A0A0A   #E85002     5.26   4.5  PASS     
dark   text on sand #D9C3AB     #FFFFFF   #D9C3AB     1.70   4.5  FAIL *     (advisory: #D9C3AB is a decorative gradient stop, not a text background)
dark   text on grad-2           #FFFFFF   #F16001     3.27   3.0  PASS *   
dark   text on grad-4           #FFFFFF   #1A0E06    18.93   3.0  PASS *   

------------------------------------------------------------------------
 * advisory pair: printed for information and NOT counted in the exit code.
   Gradient pairs are decorative washes whose text colour is set by the
   component on top (.hero: #FFFFFF etc.); the sand pair is advisory
   because #D9C3AB is only a gradient stop in the CSS, not a text
   background.
------------------------------------------------------------------------
ADVISORY notices (not counted in the exit code):
   - light: text on grad-4 = 1.05:1 (min 3.0)
   - dark: text on sand #D9C3AB = 1.70:1 (min 4.5) — advisory: #D9C3AB is a decorative gradient stop, not a text background

RESULT: PASS — 6/6 gating pairs pass, 0 gating failure(s), 0 problem(s)
------------------------------------------------------------------------
```

**EXIT = 0.**
