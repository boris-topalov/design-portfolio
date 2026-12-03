# QA-отчёт v4 — портфолио (одна тёмная тема, структура antonnevin.com)

**Снимок:** 2026-12-03, 18:58 (UTC+7). HEAD `bc47036` + незакоммиченные правки дизайнера/разработчика.
**Гейты:** `scripts/contrast_check.py`, `scripts/qa_check.py`, `scripts/motion_check.py`.
**Вердикт:** контраст PASS, движение PASS, структура **FAIL** (2 проверки из 15).

> **v4.1, 2026-12-03 19:11.** Гейт стал двухрежимным, добавлены проверки n1–n5 — см. §8 и §9. Таблица выше и §2 — исторический снимок 18:58, не переписывается.

| гейт | exit | результат |
|---|---|---|
| contrast_check.py | 0 | PASS — 3/3 gating-пары, все 3 якорных цвета совпали со специей |
| motion_check.py | 0 | PASS — 7/7 (файл не изменялся) |
| qa_check.py | 1 | FAIL — 13/15: (f) мёртвая тема в CSS, (x4) плейсхолдеры контактов и отзывов |

Файлы правились во время прогона: дизайнер и разработчик работали параллельно. Номера строк — по снимку.

---

## 1. Что изменено в гейтах (v3 → v4)

### contrast_check.py — переписан под одну тёмную тему
- Двух тем больше нет: палитра резолвится один раз (`:root` + `:not([data-theme])` + `[data-theme="dark"]`), блок `[data-theme="light"]` **не измеряется** — печатается примечание, а сам факт мёртвой светлой темы ловит `qa (f)`.
- Удалены v3-пары и токены (`--grad-4`, `--accent-ink`, вторая-тема `--accent-2`).
- Gating: `text/bg ≥ 7.0` (AAA — новое ужесточение), `muted/bg ≥ 4.5`, `on-accent/accent ≥ 4.5`.
- Advisory: `accent/bg` (амбра), `teal/bg` (тил), `text/surface`, `muted/surface`.
- Тил ищется сначала по значению `#5A9490`, потом по именам-кандидатам (`--teal`, `--accent-2`, `--teal-ink`, …): имя токена ещё не заморожено.
- «PALETTE IDENTITY» (advisory): сверяет `--bg` с `#05070A`, `--accent` с `#C98A3E`, тил с `#5A9490`. Дрейф печатается, но гейт не валит: контраст — то, что гейт может доказать; hex — отчёт.
- `var(--amber)` резолвится: `--accent: var(--amber)` → `#C98A3E`.

### qa_check.py — переписан под v4
Парсер HTML заменён на минимальное DOM-дерево (`Node` + `DomBuilder`): плоский `PageParser` v3 не умел считать вложенные `.metric` и искать `<picture>` внутри hero.

| проверка | что требует |
|---|---|
| (a) | обязательные файлы, включая `assets/js/motion.js` |
| (b) | якоря `#expertise #cases #testimonials #contact` существуют; ни одна `href="#…"` не висит |
| (c) | пять секций **в порядке** hero → expertise → cases → testimonials → contact, каждая — настоящий `<section>` |
| (d) | в hero `<picture>` с `<source srcset>` и `<img>` с непустым `alt` и `src` |
| (e) | каждый кандидат `srcset` существует и ≤ 400 КБ |
| (f) | нет `.theme-toggle` / `#themeToggle` / `data-theme` / `localStorage 'portfolio.theme'` / `prefers-color-scheme` / `theme.toLight` — в HTML, JS **и** CSS |
| (g) | 2–3 `.case-card`, разные кейсы, в каждой ≥ 2 `.metric`, метрика не пустая |
| (h) | ≥ 4 `.testimonial`, у каждого имя и роль непустыми |
| (i) | нет `fetch( / import / export / require(` |
| (j) | шрифт локальный: `@font-face` → существующий файл > 50 КБ под `assets/fonts` |
| (k) | ключи `expertise.*`, `cases.*.metric*`, `testimonials.*`, `contact.*` в `index/ru` **и** `index/en` |
| (x1) | `tokens.css` содержит `--bg --text --muted --accent --on-accent` + тил-токен |
| (x2) | в CSS нет внешних URL (offline) — сохранено из v3 |
| (x3) | `<nav class="nav">` c `aria-label`, `motion.js`, морф-остров с `aria-expanded/aria-controls`, `.header-cta`, заголовок hero — сохранено из v3 |
| (x4) | **новое:** нет пользовательских плейсхолдеров (контакты, имена, «Заглушка/Плейсхолдер», lorem) |

Почему (x4): (h) доказывает, что четыре отзыва **есть**, но не отличает настоящую цитату от «Имя Фамилия». Гейт, который пропускает заглушки, бесполезен на релизе.

### motion_check.py — не изменён
Все классы движения v4 (`.word-roll .stream .hold-btn .card-tilt .card-expand .magnetic`) на месте в разметке. Негативный тест: если класс исчезает из HTML — **FAIL**, гейт не правится.

---

## 2. Полный вывод гейтов

### scripts/contrast_check.py — exit 0
```
==========================================================================
 CONTRAST CHECK - portfolio v4, single dark theme (WCAG 2.1)
 file: assets/css/tokens.css
 thresholds: body text/bg >= 7.0 (AAA) | muted >= 4.5 | on-accent/accent >= 4.5
==========================================================================

PALETTE
   --bg         = #05070A   (tokens.css:21)
   --text       = #F2F1EE   (tokens.css:27)
   --muted      = #8E948F   (tokens.css:30)
   --accent     = var(--amber)   (tokens.css:48)
   --on-accent  = #0A0A08   (tokens.css:56)
   --surface    = #0D1013   (tokens.css:25)

PAIR                           FG        BG         RATIO   MIN  RESULT   
--------------------------------------------------------------------------
text on bg                     #F2F1EE   #05070A    17.86   7.0  PASS     
muted on bg                    #8E948F   #05070A     6.51   4.5  PASS     
on-accent on accent            #0A0A08   #C98A3E     6.78   4.5  PASS     
accent on bg                   #C98A3E   #05070A     6.90   4.5  PASS *   
teal on bg [--teal]            #5A9490   #05070A     5.83   4.5  PASS *   
text on surface                #F2F1EE   #0D1013    16.89   4.5  PASS *   
muted on surface               #8E948F   #0D1013     6.16   4.5  PASS *   

PALETTE IDENTITY (advisory, not counted in the exit code)
   - --bg = #05070A (matches spec)  [tokens.css:21]
   - --accent = #C98A3E (matches spec)  [tokens.css:48]
   - teal = #5A9490 via --teal (matches spec)

--------------------------------------------------------------------------
 * advisory rows: printed for information and NOT counted in the exit code.
   Gating = text/bg (>=7.0 AAA), muted/bg, on-accent/accent. Amber and
   teal on bg are advisory accents: they are checked where the design
   uses them as text, not as large fills.
--------------------------------------------------------------------------
RESULT: PASS — 3/3 gating pairs pass, 0 gating failure(s), 0 problem(s)
--------------------------------------------------------------------------
```

### scripts/motion_check.py — exit 0
```
========================================================================
 MOTION CHECK - portfolio animated layer
 root: E:\Hermes\Data\profiles\orchestrator\workspace\portfolio
 pages: 4 | js: 3 | css: 3
 motion.js: present
========================================================================

[PASS] (m1) motion.js + prefers-reduced-motion early exit
       assets/js/motion.js:13: reduced-motion query present
       assets/js/motion.js: probe stored in `mqReduce`
       `mqReduce.matches` is read
       helpers exposing the result: reduced
       assets/js/motion.js:83: early-exit guard `if (reduced() || !inView) { return`
       reduced-motion is honoured before any animation is attached

[PASS] (m2) CSS reduced-motion block resets transitions/animations
       2 reduced-motion block(s) found
       assets/css/base.css:463: transitions + animations neutralised inside the block
       assets/css/components.css:2790: transitions + animations neutralised inside the block

[PASS] (m3) no external JS dependencies
       3 JS file(s) scanned: no fetch/import/export/require/http(s) outside comments and strings

[PASS] (m4) motion classes present in HTML and CSS
       .word-roll: 1 use(s) / 7 rule(s) — first use index.html:44, first rule assets/css/base.css:388
       .scramble: 9 use(s) / 3 rule(s) — first use cases/case-3.html:41, first rule assets/css/components.css:1121
       .card-tilt: 2 use(s) / 13 rule(s) — first use index.html:119, first rule assets/css/base.css:428
       .card-expand: 2 use(s) / 17 rule(s) — first use index.html:119, first rule assets/css/components.css:1675
       .hold-btn: 1 use(s) / 8 rule(s) — first use index.html:270, first rule assets/css/components.css:627
       .stream: 4 use(s) / 6 rule(s) — first use cases/case-3.html:108, first rule assets/css/components.css:1085
       .magnetic: 11 use(s) / 9 rule(s) — first use cases/case-3.html:111, first rule assets/css/components.css:760

[PASS] (m5) total JS weight <= 72 KB and no file over 40 KB
       total JS weight 61380 bytes = 59.9 KB (budget 73728 bytes = 72 KB; 3 file(s), assets/js + assets/vendor)
       largest file assets/js/i18n.js: 35797 bytes (limit 40960 bytes = 40 KB)
       assets/js/i18n.js: 35797 bytes
       assets/js/main.js: 3978 bytes
       assets/js/motion.js: 21605 bytes

[PASS] (m6) ARIA/keyboard contract for .hold-btn / .card-expand
       1 .hold-btn and 2 .card-expand checked
       index.html:270: .hold-btn is a native <a href> — focusable and Enter-activatable
       index.html:119: .card-expand carries aria-expanded='false'
       index.html:153: .card-expand carries aria-expanded='false'

[PASS] (m7) passive pointer/scroll listeners (heuristic)
       1 scroll/touch/wheel listener(s) inspected, 1 with passive:true, 0 without

------------------------------------------------------------------------
RESULT: PASS - 7/7 checks passed, 0 failed, 0 with warnings
------------------------------------------------------------------------
```

### scripts/qa_check.py — exit 1
```
==========================================================================
 QA CHECK - portfolio static site, v4 (single dark theme)
 root: E:\Hermes\Data\profiles\orchestrator\workspace\portfolio
 pages: 4 | js: 3 | css: 3
==========================================================================

[PASS] (a) required files exist
       all 10 required files present (incl. assets/js/motion.js)

[PASS] (b) anchor targets exist
       anchor targets present: #expertise (line 80), #cases (line 111), #testimonials (line 202), #contact (line 263); every fragment link resolves

[PASS] (c) five home sections in order
       five sections in order: hero (line 23) -> expertise (line 43) -> cases (line 61) -> testimonials (line 120) -> contact (line 158)

[PASS] (d) hero <picture> with srcset + alt
       index.html:61: hero <picture> with srcset (3 candidate(s)) and a non-empty alt

[PASS] (e) srcset assets exist and fit 400 KB
       3 srcset candidate(s) exist and fit 400 KB: assets/img/portrait/portrait-480.webp (12 KB), assets/img/portrait/portrait-800.webp (32 KB), assets/img/portrait/portrait-1200.webp (60 KB)

[FAIL] (f) no theme switch (HTML/JS/CSS)
       assets/css/components.css:444: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:469: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:474: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:484: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:488: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:492: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:499: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:2729: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       assets/css/components.css:2815: theme-toggle selector ('.theme-toggle') — dead theme CSS in a single-theme build
       note: assets/css/tokens.css:20: leftover [data-theme=dark] block — dead while <html> has no data-theme (the palette resolves through :root), but it reads as a switch that no longer exists

[PASS] (g) case cards with >= 2 metrics
       index.html: 2 .case-card with 4 .metric total, distinct case studies, all links resolve

[PASS] (h) >= 4 testimonials with name + role
       index.html: 4 .testimonial elements, each with a name and a role

[PASS] (i) no forbidden JS constructs
       3 JS file(s) scanned, no forbidden constructs

[PASS] (j) local @font-face font files
       1 @font-face rule(s) checked; local fonts: assets/fonts/Manrope-Variable.woff2 (53788 bytes)

[PASS] (k) i18n keys for v4 blocks
       index/ru expertise.*: 9 key(s) (expertise.e1.desc, expertise.e1.title, expertise.e2.desc …)
       index/ru cases.*.metric*: 4 key(s) (cases.c1.metric1, cases.c1.metric2, cases.c2.metric1 …)
       index/ru testimonials.*: 23 key(s) (testimonials.kicker, testimonials.lead, testimonials.t1.name …)
       index/ru contact.*: 4 key(s) (contact.email, contact.lead, contact.telegram …)
       index/en expertise.*: 9 key(s) (expertise.e1.desc, expertise.e1.title, expertise.e2.desc …)
       index/en cases.*.metric*: 4 key(s) (cases.c1.metric1, cases.c1.metric2, cases.c2.metric1 …)
       index/en testimonials.*: 23 key(s) (testimonials.kicker, testimonials.lead, testimonials.t1.name …)
       index/en contact.*: 4 key(s) (contact.email, contact.lead, contact.telegram …)

[PASS] (x1) v4 palette tokens in tokens.css
       --bg = #05070A (line 24)
       --text = #F2F1EE (line 30)
       --muted = #8E948F (line 31)
       --accent = var(--amber) (line 51)
       --on-accent = #0A0A08 (line 57)
       v4 palette tokens defined; single-theme CSS (no light selector) verified in check (f)

[PASS] (x2) no external URLs in CSS (offline)
       2 CSS url() reference(s) checked, no external domains found

[PASS] (x3) page chrome (nav/motion/morph/CTA)
       4 page(s): nav aria-label, motion.js bundle, morph toggle aria contract, header CTA and hero heading present

[FAIL] (x4) no placeholder content
       cases/case-3.html:29: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/case-3.html:111: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/case-3.html:130: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/case-3.html:113: placeholder e-mail ('mailto:EMAIL@EXAMPLE.COM') — replace before launch
       cases/finance-dashboard.html:28: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/finance-dashboard.html:142: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/finance-dashboard.html:161: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/finance-dashboard.html:144: placeholder e-mail ('mailto:EMAIL@EXAMPLE.COM') — replace before launch
       cases/youtravel.html:28: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/youtravel.html:129: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/youtravel.html:148: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       cases/youtravel.html:131: placeholder e-mail ('mailto:EMAIL@EXAMPLE.COM') — replace before launch
       index.html:213: placeholder author name ('Имя Фамилия') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:225: placeholder author name ('Имя Фамилия') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:237: placeholder author name ('Имя Фамилия') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:249: placeholder author name ('Имя Фамилия') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:211: placeholder testimonial copy ('Заглушка') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:223: placeholder testimonial copy ('Заглушка') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:235: placeholder testimonial copy ('Заглушка') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:247: placeholder testimonial copy ('Заглушка') — marked data-placeholder="true"; still a placeholder on a published page
       index.html:28: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       index.html:55: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       index.html:192: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       index.html:270: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       index.html:293: placeholder telegram handle ('t.me/USERNAME') — replace before launch
       index.html:277: placeholder e-mail ('mailto:EMAIL@EXAMPLE.COM') — replace before launch
       cases/case-3.html:64: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:72: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:75: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:76: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:84: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:88: placeholder testimonial copy ('Плейсхолдер') — noindex stub, not published
       cases/case-3.html:89: placeholder testimonial copy ('Заглушка') — noindex stub, not published
       cases/case-3.html:99: placeholder testimonial copy ('Заглушка') — noindex stub, not published

--------------------------------------------------------------------------
RESULT: FAIL - 13 passed, 2 failed
--------------------------------------------------------------------------
```

---

## 3. Дефекты

### P0 — блокирует релиз

| # | дефект | где |
|---|---|---|
| P0-1 | Все Telegram-ссылки ведут на `t.me/USERNAME` → 404 у главного CTA (12 мест) | `index.html:28,55,192,270,293`; `cases/case-3.html:29,111,130`; `cases/finance-dashboard.html:28,142,161`; `cases/youtravel.html:28,129,148` |
| P0-2 | `mailto:EMAIL@EXAMPLE.COM` — кнопка «Написать на email» не работает (3 места) | `index.html:277`; `cases/case-3.html:113`; `cases/finance-dashboard.html:144`; `cases/youtravel.html:131` |
| P0-3 | 4 отзыва на главной — заглушки («Заглушка: здесь будет отзыв…», «Имя Фамилия»). Блоки помечены `data-placeholder="true"` — намерение зафиксировано, но фальшивые отзывы всё равно не shipping-контент | `index.html:211,213,223,225,235,237,247,249` |

### P1 — портит качество / противоречит «одна тема»

| # | дефект | где |
|---|---|---|
| P1-1 | Мёртвый CSS переключателя тем: `.theme-toggle`, `[data-theme-icon]` (9 мест, включая мобильный и reduced-motion блоки). На рендер не влияет — элементов нет, — но вернёт переключатель при первом копипасте | `assets/css/components.css:444,469,474,484,488,492,499,2698,2784` |
| P1-2 | Селектор `html[data-theme="dark"]` в токенах: атрибута в HTML нет, палитра резолвится через `:root`; селектор мёртв и читается как оставшийся переключатель | `assets/css/tokens.css:20` |
| P1-3 | **(процесс)** Кто-то вне QA-периметра правил `scripts/qa_check.py` в 18:55: понизил контакты-плейсхолдеры до «примечаний», выкинул noindex-страницы из проверки и разрешил `data-placeholder="true"` без падения. Гейт на минуту стал зелёным при мёртвых CTA. Возвращено к строгой политике; в коде оставлен комментарий с обоснованием | `scripts/qa_check.py` (check_placeholders) |

### P2 — заметки, не блокируют

| # | дефект | где |
|---|---|---|
| P2-1 | Обложки кейсов без `width`/`height` → сдвиг вёрстки (CLS) при загрузке | `index.html` (обложки кейсов), все `<img>` на страницах кейсов |
| P2-2 | Метрики кейсов — объём работы, а не результат: «2 локали», «4 экрана», «237 узлов», «4 KPI». Референс показывает эффект («+38%», «−41%») | `index.html` (блоки `.metric`) |
| P2-3 | Тап-таргеты на 390 px: 27–38 px по высоте (навигация 28, кнопки 38). WCAG 2.2 AA (24 px) проходит, Apple/Google рекомендуют 44 | header/nav, `.btn` на мобильном |
| P2-4 | `cases/case-3.html` — явная страница-заглушка «Кейс в подготовке» (`noindex`, ссылок на неё нет, описано в README). Тексты-заглушки по политике гейта — примечания, контакты — по-прежнему FAIL. Решение: не линковать до готовности | `cases/case-3.html:8` |
| P2-5 | Артефакты исследования не в `.gitignore`: `content/_raw_contact.json`, `content/_raw_home_widths.json`, `content/_raw_type_widths.json`, `content/reference-anatomy.md` | `git status` |

---

## 4. Чек-лист

| пункт | статус | доказательство |
|---|---|---|
| Одна тема, переключателя нет | ✅ | `document.documentElement.getAttribute('data-theme')` = `null`; `.theme-toggle` в DOM: 0; `body` background `rgb(5,7,10)`; `qa (f)` ловит только мёртвый CSS (P1-1) |
| Палитра ровно по специи | ✅ | `--bg #05070A`, `--accent #C98A3E` (через `var(--amber)`), `--teal #5A9490` — все «matches spec» |
| Контраст | ✅ | text/bg 17.86 (≥7), muted/bg 6.51 (≥4.5), on-accent/accent 6.78 (≥4.5); амбра 6.90, тил 5.83 — advisory PASS |
| 5 секций, порядок | ✅ | hero → expertise → cases → testimonials → contact (строки 23/43/61/120/158) |
| Портрет справа | ✅ | `<picture>` с 3 кандидатами (480/800/1200 webp) + jpg-фолбэк; при 1440 портрет 796…1289 px (правая половина), h1 заканчивается на 738 — перекрытия нет |
| 1440 px | ✅ | нет горизонтального скролла (`scrollWidth 1425`), секции 832/662/1254/893/513 px |
| 768 px | ✅ | нет overflow, hero 1109 px (портрет под текстом) |
| 390 px | ✅ | нет overflow, hero 925 px, портрет 358 px |
| reduced-motion | ✅ | `prefers-reduced-motion: reduce` → `.word-roll` animation `none`, transition `1e-06s`, tilt `none`, все 22 `.reveal` с `opacity 1` (контент не спрятан) |
| Клавиатура | ✅ | Tab: логотип → 4 пункта навигации → CTA; у каждого `outline: solid 2px`; `.hold-btn` — `<a href role="button" tabindex="0">`, Enter работает |
| file:// | ✅ | открыто файлом: 5 секций, портрет загружен (800w webp), 0 битых картинок, Manrope загружен (`document.fonts.check` = true) |
| Вес страницы | ✅ | первый экран ≈ **246 КБ** несжато (html 17 + css ~80 + js ~57 + шрифт 52.5 + портрет 12.6–32.6); html/css/js в gzip ≈ **40 КБ**; кандидаты srcset 12–60 КБ (лимит 400 КБ) |
| i18n новых блоков | ✅ | expertise 9, cases.*.metric 4, testimonials 23, contact 4 — в RU и EN |

Скриншоты снимка: `.qa/v4-live-1440.png`, `.qa/v4-live-768.png`, `.qa/v4-live-390.png`.

---

## 5. Проверка самих гейтов (чтобы не быть «зелёными всегда»)

**Негативный тест контраста** — `.qa/legacy/bad-tokens.css` (text `#6B6B6B`, muted `#575757`, on-accent `#FFFFFF`): `text on bg 3.78 FAIL`, `muted on bg 2.79 FAIL`, `on-accent on accent 2.92 FAIL`, exit 1.

**Позитивный тест структуры** — синтетический v4-сайт `v4-fixture`: **15/15 PASS**, exit 0. Гейт выполним на корректной разметке, а не только красный.

**Пустой проект** — `qa_check --root <пусто>`: «no HTML files found…», exit 1, без traceback. `contrast_check --tokens <пустой css>`: «no custom properties were extracted», exit 1.

**Точечные мутации** (каждая ломает ровно одну проверку):

| мутация | поймала |
|---|---|
| убрать второй `.metric` у карточки | (g) |
| убрать роль у отзыва | (h) |
| добавить `data-theme` + `.theme-toggle` | (f) |
| поменять местами кейсы и экспертизу | (c) |
| `href="#expertise-typo"` | (b) |
| пустой `alt` у портрета | (d) |
| srcset-кандидат 410 КБ | (e) |
| убрать `class="nav"` | (x3) |
| `.word-roll` → другой класс в разметке | motion (m4) → FAIL, гейт не правился |

---

## 6. Ограничения

- Гейты статические: не видят, как страница выглядит. Композицию (портрет справа, ритм секций) проверяет человек или скриншот-ревью.
- `qa (h)` проверяет наличие имени/роли, а не правдивость цитаты; подлинность — только у владельца (P0-3).
- `qa (k)` смотрит только `index`; страницы кейсов проверяет `scripts/check_i18n.py` (тоже гейт, вне моего периметра правок).
- `motion_check (m7)` — эвристика по passive-слушателям, WARN-only.
- `contrast_check` не измеряет текст на полупрозрачном стекле точно: берётся худший стоп и композит над `--bg`; фактический фон карточки обычно светлее, то есть реальный контраст выше расчётного.

---

## 7. Что требует решения владельца

1. **Реальные контакты** — Telegram-ник и почта (P0-1, P0-2). Сейчас любой CTA ведёт в 404: это единственный по-настоящему блокирующий релиз пункт.
2. **Отзывы** — 4 настоящие цитаты с именами и ролями (P0-3) либо снять блок до появления реальных. Ослаблять `qa (h)/(x4)` под заглушки — плохой путь: гейт перестанет отличать фальшивку от отзыва.
3. **Метрики кейсов** — эффект в числах или честная подпись «scope of work», чтобы цифры не читались как обещание результата (P2-2).
4. **Кто имеет право править гейты** (P1-3). Предлагаю: `scripts/*_check.py` меняет только QA-роль, любое исключение — с явной пометкой в отчёте, а не тихим понижением FAIL→note.
5. **Судьба `case-3`** — оставить как noindex-заглушку до готовности материалов или убрать из репозитория (P2-4).

---

## 8. Двухрежимный гейт (v4.1)

**Снимок:** 2026-12-03, 19:11 (UTC+7). Дерево правится параллельно (дизайнер/разработчик), поэтому номера строк и счётчики ниже — на момент прогона. Сами правила от содержимого не зависят.

### Зачем

`(x4)` смешивал две разные вещи: «в репозитории лежит долг» и «релиз нельзя катить». Красный гейт на каждой локальной сборке обесценивает гейт. Теперь режим меняет **только серьёзность (x4)**; список мест печатается всегда.

| режим | включение | `(x4)` | exit |
|---|---|---|---|
| **dev** (по умолчанию) | — | `WARN`: полный список мест + сводка по видам + подсказка, как включить strict | 0, если нет других FAIL |
| **strict** | `--strict` **или** `PORTFOLIO_STRICT=1` | `FAIL`: тот же список + строка `strict mode: … release blocked` | 1 |

Все остальные проверки ведут себя одинаково в обоих режимах: 14 старых — FAIL-hard, `n2` — WARN-only по построению (эвристика), `n1/n3/n4/n5` — FAIL-hard. `--strict` не ослабляет и не усиливает их.

Режим печатается в шапке: `mode: dev via default — pass --strict for the release gate` / `mode: STRICT (release) via --strict` / `… via PORTFOLIO_STRICT=1`.

### Конец вывода: «Релизный гейт»

Обе моды заканчиваются оценкой релиза, посчитанной **всегда в strict-логике** (даже если прогон dev):

```
RESULT: FAIL - 16 passed, 2 warning(s), 2 failed of 20 checks
Релизный гейт: НЕ ПРОЙДЕН (strict) — 14 blocking defect(s) in 3 check(s):
       - (x4) no placeholder content: 8
       - (n1) cover <img> width/height (CLS): 2
       - (n4) .testimonial__avatar in every testimonial: 4
```

На зелёном дереве: `Релизный гейт: ПРОЙДЕН (strict) — ни одного блокирующего дефекта, заглушек нет`.

### Прогоны 19:11

| команда | mode | exit | итог |
|---|---|---|---|
| `python3 scripts/qa_check.py` | dev | **1** | 16 PASS, 2 WARN, 2 FAIL — валят `n1`, `n4`; `x4` — WARN |
| `python3 scripts/qa_check.py --strict` | strict | **1** | 16 PASS, 1 WARN, 3 FAIL — добавился `x4` |
| `PORTFOLIO_STRICT=1 python3 scripts/qa_check.py` | strict | **1** | идентично `--strict` |

Dev-exit здесь 1 **не из-за заглушек**, а из-за двух настоящих дефектов разметки (§9). Изоляция `(x4)` проверена на фикстуре, где все данные реальные: возврат одного `t.me/USERNAME` даёт dev `exit 0` (`WARN`) и strict `exit 1` (`FAIL`), см. §9, тест m6.

Полные логи: `.qa/qa_check-dev-output.txt`, `.qa/qa_check-strict-output.txt` (артефакты, в git не попадают).

### Совместимость CLI

`contrast_check.py` и `motion_check.py` приняли `--strict` как no-op: у них нет dev-only проверок, флаг нужен, чтобы все три гейта запускались одной командой. Их поведение и коды выхода не изменились (contrast 3/3, motion 7/7 в обеих модах).

---

## 9. Новые проверки n1–n5

### Что проверяют

| # | требование | реализация | статус 19:11 |
|---|---|---|---|
| n1 | у всех `<img>` обложек есть числовые `width` и `height` (CLS) | «обложка» = `<img>` внутри `.case-card*`, `.case-hero*`, `*cover*`, `.hero__portrait`; остальные `<img>` без размеров — WARN-заметка, не FAIL | **FAIL** — 2 обложки |
| n2 | тап-таргет CTA ≥ 44px | разбор CSS (комментарии сняты, `@media/@supports/@layer` развёрнуты): селекторы `.btn`, `.header-cta`, `.sticky-cta .btn` и их контекстные варианты (`… .btn`); читается `min-height`/`min-block-size`, `px` и `rem` (16px база) | **WARN** — 6 объявлений < 44px |
| n3 | в `index.html` ровно 5 `<section>` в порядке top → expertise → cases → testimonials → contact | секции внутри `<main>`; проверяются и количество, и позиционные id | **PASS** — `#top (36) → #expertise (78) → #cases (109) → #testimonials (199) → #contact (260)` |
| n4 | в каждом `.testimonial` есть `.testimonial__avatar` | BEM-модификаторы `--*` допускаются; `<img>` без атрибута `alt` — WARN | **FAIL** — 4 отзыва |
| n5 | в каждой `.case-card` ≥ 2 непустых `.metric`; все файлы из `srcset` портрета (и `src` fallback) существуют | портрет — `<source>/<img>` внутри hero; пустой файл (0 байт) тоже дефект | **PASS** — 2 карточки, 4 файла |

`n2` — эвристика: она не считает фактический тап-таргет (padding, line-height, transform), только `min-height` в объявлении. Поэтому WARN, а не FAIL. `n5` намеренно перекрывается с `(g)` и `(e)` — это cross-check «числа и файлы портрета настоящие», а не замена.

### Дефекты, которые новые проверки нашли

| # | проверка | дефект | место |
|---|---|---|---|
| D1 | n1 | обложки кейсов без `width`/`height`; `.case-card__media` не задаёт `aspect-ratio`, `img` авто-высоты → реальный сдвиг при загрузке | `index.html:120` (`youtravel/cover.svg`, нативно 1600×900), `index.html:154` (`dashboard-overview.png`, 1440×1680) |
| D2 | n2 | тап-таргеты ниже 44px | `components.css`: `.header-cta` 38px и 34px (мобильный), `.sticky-cta .btn` 42px и 40px, `.case-card__actions .btn` 38px, `.card-expand__actions .btn` 38px |
| D3 | n4 | ни в одном отзыве нет `.testimonial__avatar` — 56px-диск из `components.css:1922` не рендерится | `index.html` — 4 `figcaption.testimonial__person` |
| D4 | n1 (WARN) | ещё 8 `<img>` на страницах кейсов без размеров (`.case-block` без ratio-бокса) — тот же класс CLS-дефекта, вне гейта | `cases/*.html` |

**D3 требует решения владельца/дизайнера.** `.design/design-notes-v4.md:184–188` прямо фиксирует: аватары **не** добавлены, стили готовы, включаются появлением фото. То есть `n4` сейчас превращает осознанное решение «без фото — без кружков» в блокер. Два честных выхода: (а) когда придут реальные отзывы, к ним прикладываются фото 56×56 — `n4` и `x4` закрываются одним действием владельца; (б) если фото не будет — `n4` снимается явным решением, а не тихим WARN.

### Проверка, что проверки кусаются (негативные тесты)

Метод: `portfolio-green` — копия проекта, где все 20 проверок зелёные (добавлены размеры обложек, аватары, реальные имена/цитаты, `min-height` ≥ 44px). На ней: **20/20 PASS, exit 0 в dev и strict**, contrast 3/3, motion 7/7. Затем каждая мутация — в отдельной копии.

| мутация | dev exit | strict exit | поймали |
|---|---|---|---|
| m1 убрать `width`/`height` у обложки | 1 | 1 | только `n1` |
| m2 `.btn` `min-height` 46px → 40px | **0** | **0** | только `n2` (WARN — не валит) |
| m3 добавить 6-ю секцию `#newsletter` | 1 | 1 | только `n3` |
| m4 убрать аватар у одного отзыва | 1 | 1 | только `n4` |
| m5a `hero <img src>` → несуществующий файл | 1 | 1 | только `n5` |
| m5b убрать `.metric` у карточки | 1 | 1 | `n5` **и** `(g)` — намеренный cross-check |
| m8 поменять местами expertise и cases | 1 | 1 | `n3` **и** `(c)` — обе про порядок, так и задумано |
| m6 вернуть один `t.me/USERNAME` | **0** | 1 | только `x4` (dev WARN / strict FAIL) |
| m7 убрать `class="nav"` | 1 | 1 | только `(x3)` — старая проверка остаётся FAIL-hard в dev |

Отдельно: `m2` и `m6` — доказательство, что dev-прогон не молчит, но и не блокирует; `m1/m3/m4/m7` — что «мягким» стал только `x4`.

### Ограничения n-серии

- `n1` судит по атрибутам, а не по рендеру: `aspect-ratio` в CSS формально снимает CLS, но атрибуты всё равно нужны для раннего резервирования бокса и для случая «CSS не загрузился».
- `n2` не видит `padding`/`line-height`/фактическую высоту после рендера и не проверяет `rem` с нестандартным корнем.
- `n3` считает `<section>` внутри `<main>`: если появится осмысленная вложенная секция, счётчик надо будет уточнить (сейчас ровно 5).
- `n4` проверяет наличие элемента, а не лицо на фото; подлинность — только у владельца.
- `n5` не проверяет `sizes`/`w`-дескрипторы — только существование файлов и непустоту метрик.
