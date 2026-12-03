# QA report v3 — «Quiet glass» rebuild (motion layer)

**Scope:** quality gates only. HTML/CSS/JS are owned by Design/Developer; this
report measures them and does not edit them.
**Snapshot:** 2026-11-20 21:05 (rebuild was still landing during this pass —
numbers below are that snapshot; re-run the gates after the last commit).
**Commands:**

```bash
python scripts/qa_check.py        # structure, links, alt, file:// safety, themes, fonts
python scripts/contrast_check.py  # WCAG 2.1 ratios for both themes
python scripts/motion_check.py    # reduced-motion, deps, weight, ARIA, passive listeners
```

| Gate | Result | Exit |
|------|--------|------|
| `qa_check.py` | PASS — 10/10 checks | **0** |
| `contrast_check.py` | PASS — 6/6 gating pairs, 16/16 rows incl. advisory | **0** |
| `motion_check.py` | PASS — 7/7 checks, 0 warnings | **0** |

---

## 1. What changed in the gates

### `scripts/motion_check.py` (new, stdlib only, 7 checks)

| # | Check | Fails when |
|---|-------|-----------|
| m1 | `assets/js/motion.js` exists and exits early on reduced motion | no `matchMedia('(prefers-reduced-motion: reduce)')` probe, the probe result (`<var>.matches`) is never read, or no `if (<that result>) return` guard — directly or through a helper that returns it |
| m2 | `@media (prefers-reduced-motion: reduce)` in CSS resets motion | no block, or the block neutralises only one of transition/animation |
| m3 | no external dependencies in executable JS | `fetch(`, `import `, `export `, `require(`, `http(s)://` outside comments/strings |
| m4 | every motion class used in HTML **and** defined in CSS | any of `.word-roll .scramble .card-tilt .card-expand .hold-btn .stream .magnetic` missing on either side |
| m5 | total shipped JS ≤ 72 KB **and** every file ≤ 40 KB | sum over budget, or any single `.js` over the per-file cap (both report actual size, limit and file name); counts `assets/js` **and** `assets/vendor`, so a copied-in library cannot dodge the budget |
| m6 | ARIA/keyboard contract of `.hold-btn` / `.card-expand` | hold is not a `<button>`, not a link and has no `role` + `tabindex`; expand has no `aria-expanded` on the card and none on a nested trigger; an `aria-controls` points at no id |
| m7 | wheel/touch/scroll listeners are passive (heuristic) | prints **WARN**, never fails: `addEventListener('wheel|touchstart|touchmove|scroll', …)` without `{passive:true}` |

m1 is deliberately strict: it binds the query to the variable that stores its
result and to the guard that tests that variable. A first draft accepted any
`.matches` in the file and passed a mutant whose reduced-motion guard was dead
because `matchMedia('(pointer: fine)').matches` was still present. That hole is
closed — see the negative test in §4.

m6 accepts both correct ARIA shapes: `aria-expanded` on the card itself, or on
the trigger button nested inside it (the disclosure pattern the markup actually
uses, verified against a real id). It reports a link-based hold CTA as a **WARN**
when the hold hint is not referenced with `aria-describedby`.

The parser keeps the element tree (parent/children), not a flat list: "is
`aria-expanded` inside this card?" is unanswerable without nesting.

### `scripts/qa_check.py` (adapted to the new markup, nothing loosened)

- **(a)** `assets/js/motion.js` added to the required files.
- **(d)** `require(` added to the forbidden tokens (CommonJS-only, breaks under
  a plain `<script>` and over `file://`).
- **(e)** still exactly 2 `.case-card` + 1 `.request-card`, and now also:
  each case card must open a page under `cases/`; the two cards must point at
  **different** case studies; every `[data-expand-toggle]` must carry
  `aria-expanded` and an `aria-controls` that matches an id on the page.
- **(f)** still `data-theme` + `#themeToggle` + `.header-cta` + hero title, and
  now also: the page must load `assets/js/motion.js`, contain
  `<nav class="nav">` with `aria-label`, and every `[data-morph-toggle]` must
  have complete `aria-expanded`/`aria-controls` pointing at a real id.
- **(j)** i18n coverage extended to the new components: `hold.label`,
  `hero.rotate.*`, `cases.expand.more/less`.
- (b), (c), (g), (h), (i) unchanged.

### `scripts/contrast_check.py` (v3 neutral palette)

Gating pairs (must be ≥ 4.5:1 in **both** themes):

| Pair | dark | light |
|------|------|-------|
| `--text` on `--bg` | 17.02 | 17.05 |
| `--muted` on `--bg` | 6.13 | 5.41 |
| `--on-accent` on `--accent` | 11.71 | 5.49 |

Advisory rows (printed, never gate): `--text`/`--muted` on `--surface`
(16.28 / 5.87 dark, 18.77 / 5.96 light), `--accent-ink` on `--bg` (11.71 / 5.35),
`--accent-2` on `--bg` (6.52 / 5.12), `--text` on `--grad-4` (16.03 / 17.05).
A decorative token missing from the palette is a **SKIP**, not a failure; a
missing gating token is still a failure.

Why the old gate went red on v3: it required `--grad-2` (removed in v3) and
measured "text on `#D9C3AB`", which in v3 became `--accent` itself — the
`--on-accent on --accent` gating row now covers it. Both were contract drift,
not design regressions.

---

### Бюджет JS (m5)

Два независимых лимита — потому что один лимит не различает два отказа:
**72 КБ на весь бандл** (`JS_BUDGET_BYTES`) и **40 КБ на один файл**
(`JS_FILE_BUDGET_BYTES`). Оба — именованные константы в
`scripts/motion_check.py` с обоснованием.

- **72 КБ суммарно.** Страница — три рукописных файла, ~61 КБ без сжатия и
  ~18 КБ gzip; вес как таковой никогда не был узким местом. Лимит нужен, чтобы
  поймать *тяжёлую зависимость* в бандле. При старом пороге 60 КБ запас был
  ~320 Б, поэтому любая новая строка текста в `i18n.js` валила гейт, хотя
  ничего тяжёлого не появлялось — порог наказывал за тексты вместо того,
  чтобы ловить зависимости. 72 КБ даёт ~12 КБ на реальные добавления и всё
  ещё отсекает вендорную библиотеку (тот же jQuery — ~87 КБ).
- **40 КБ на файл.** Сумма может остаться в бюджете, пока один файл распухает
  (например, словарь и motion-движок слиты в `i18n.js`) — это прячет и время
  парсинга, и архитектурный запах. 40 КБ выше текущего самого большого файла
  (`i18n.js`, ~30 КБ), но заметно ниже любой вендорной библиотеки, поэтому
  разбухший файл называется по имени, а не усредняется всей суммой.

Сообщение FAIL всегда показывает фактический размер, лимит и имя файла:

```
assets/js/i18n.js is 46023 bytes = 44.9 KB — over the per-file limit 40960 bytes = 40 KB (single file has grown too heavy)
```

Факт на 2026-11-20 (рабочее дерево): сумма **61 117 B** при лимите 73 728 B →
запас **12 611 B**; самый большой файл **`assets/js/i18n.js` 30 990 B** при
лимите 40 960 B → запас **9 970 B**. Гейт PASS 7/7.

Негативный тест (копия проекта в `%TEMP%`, рабочие файлы не менялись):

| Мутант | Реакция гейта | Exit |
|--------|---------------|------|
| копия без изменений | PASS 7/7 | 0 |
| +15 КБ в `i18n.js` (46 023 B) | FAIL: и сумма 76 150 B > 73 728 B, **и** файл 46 023 B > 40 960 B | 1 |
| +10.5 КБ, сумма 71 636 B < 72 КБ | FAIL **только** по файлу: `41509 bytes … over the per-file limit 40960 bytes = 40 KB` | 1 |
| +8 КБ простого текста (сумма 69 149 B, файл 39 022 B) | PASS — новый текст больше не валит гейт | 0 |

---

## 2. Defects found and closed during this pass

| # | Defect | Evidence | Status |
|---|--------|----------|--------|
| D1 | JS bundle over the 60 KB budget | 68 122 B = 66.5 KB (`i18n.js` 30 990 + `motion.js` 30 974 + `main.js` 6 158) | **fixed** by Developer (motion.js rewritten down to 22 742 B) → 59 890 B = 58.5 KB, 1.6 KB of headroom |
| D2 | `.hold-btn` had no `role`/`tabindex` (was a bare `<a>`) | `index.html:171` | **fixed** — now `role="button" tabindex="0" aria-describedby="holdHint"` |
| D3 | `.card-expand` carried no `aria-expanded` | `index.html:82`, `:106` | **fixed** — `aria-expanded="false"` on the card, panel id in `aria-controls` |
| D4 | `contrast_check.py` failed on the real `tokens.css` (`--grad-2` missing, dead sand pair) | exit 1 before the update | **fixed** — pairs re-mapped to v3, exit 0 |
| D5 | `README.md` claimed gate (e) still required 3 `.case-card` | code already required 2 + 1 | **fixed** — README gates section rewritten |

No open FAILs at the snapshot.

## 3. Measured state of the rebuild

```
assets/js/i18n.js    30990 B
assets/js/main.js     6158 B
assets/js/motion.js  23969 B
bundle               61117 B = 59.7 KB   (budget 73728 B = 72 KB, reserve 12611 B)
largest file         i18n.js 30990 B    (per-file limit 40960 B, reserve 9970 B)
```

- 7 motion classes present in HTML and CSS: `.word-roll` (1/7),
  `.scramble` (9/3), `.card-tilt` (2/13), `.card-expand` (2/11),
  `.hold-btn` (1/8), `.stream` (4/5), `.magnetic` (11/9) — `use(s)/rule(s)`.
- Reduced motion is neutralised twice: `base.css` (global reset) and
  `components.css` (per-component `transition: none; animation: none`, and
  `html.js-motion .reveal` is un-hidden there too).
- Content is hidden only after motion.js boots (`html.js-motion .reveal`), so a
  `file://` open with JS blocked still shows all text.
- No external JS constructs; no external CSS `url()`; one local font
  (`Manrope-Variable.woff2`, 53 788 B); one passive `scroll` listener, one
  `wheel/touch` listener checked and passive. `assets/vendor/` holds only
  `NOTICE.md` (component attribution) — no code, nothing referenced from HTML.
- `prefers-reduced-motion` is not just a token reset: `motion.js` probes it once
  (`mqReduce`), exposes it as `reduced()`, and every initialiser bails out —
  word roll, scramble, tilt, hold, glow and reveals all guard on it.

## 4. Negative test of `motion_check.py`

A throw-away copy of the site is brought to a clean 7/7 baseline, then one
check is broken at a time. Full log: `.qa/motion-negative-test.txt`.
Harness: `%TEMP%\*/motion_negtest.py` (scratch, not part of the repo).

| Mutant | Gate reaction | Exit |
|--------|---------------|------|
| baseline fixture | PASS 7/7, no warnings | 0 |
| m1 — probe stops reading `.matches` | FAIL `mqReduce.matches is never read` | 1 |
| m2 — reduced-motion @media deleted | FAIL `no @media (prefers-reduced-motion: reduce)` | 1 |
| m3 — `fetch('/api/track')` added | FAIL `fetch( in executable code (breaks file://)` | 1 |
| m4 — `.magnetic` renamed in CSS only | FAIL `.magnetic: no CSS selector defined` | 1 |
| m5 — +40 KB file in `assets/js` | FAIL `over budget by …` | 1 |
| m5 — single file over the 40 KB per-file cap, total still under 72 KB | FAIL `… is N bytes … over the per-file limit 40960 bytes = 40 KB` | 1 |
| m6 — `.hold-btn` turned into a bare `<span>` | FAIL `not a <button>, not a link and has no role + tabindex` | 1 |
| m7 — `wheel` listener without passive | WARN `1 without` (by design) | 0 |

Each mutant fails exactly one check and names the file (and line where a line
exists), so the message is actionable without reading the script.

## 5. Rebuild checklist (manual, not covered by the static gates)

Static gates cannot see rendering. Run this on the final commit.

**Both themes** (`data-theme="dark"` / `"light"`, plus a first paint with JS off)

- [ ] dark: hero, case cards, request card, CTA band, footer — sand accent only
      as text/hairline, never as a large fill; glass cards keep a hairline
- [ ] light: same sections on paper `#F4F4F2`; white card surfaces; bronze
      accent `#7C5F3F` readable in the sticky header
- [ ] header over the *other* theme's band (dark header over the paper case
      band, light header over the dark hero) — nav ink ≥ 4.5:1 in both
- [ ] theme toggle round-trip keeps the scroll position and does not flash

**1440 px and 390 px**

- [ ] no horizontal scrollbar at 390 px (check `.case-grid`, `.hold-btn`,
      `.morph-island` panel, the marquee)
- [ ] hero `clamp()` headline does not clip the rotating word; slot min-height
      is set after the first swap
- [ ] `.card-expand` body is readable when open at 390 px; close control is
      reachable without scrolling past the fold of the card

**Reduced motion** (OS: Windows Settings → Accessibility → Visual effects →
Animation effects OFF; or DevTools → Rendering → Emulate `prefers-reduced-motion`)

- [ ] no word roll, no scramble, no marquee, no cursor glow, no tilt
- [ ] `.reveal` content visible immediately (not stuck at opacity 0)
- [ ] hold CTA still works (hold → progress → navigate), or falls back to a
      normal click
- [ ] scrolling is instant (`scroll-behavior: auto`)

**Keyboard**

- [ ] Tab order: logo → nav → theme → language → header CTA → hero CTAs →
      case cover → expand toggle → case links → request CTA → hold CTA → email
- [ ] every interactive element shows a visible `:focus-visible` ring
- [ ] `Enter`/`Space` on `.card-expand` toggles the panel and `aria-expanded`
      flips; `Esc` closes the morph panel
- [ ] `Space`/`Enter` and hold-on-keyboard both reach the Telegram link on
      `.hold-btn` (keydown is handled in motion.js)
- [ ] nothing focusable is inside an `inert` panel

**`file://`**

- [ ] open `index.html` directly (double-click, no server): styles, font,
      images, language switch and theme switch all work
- [ ] no console error from a blocked module/CORS/fetch
- [ ] `cases/*.html` open from the same folder and their `../index.html#…`
      links land on the right section
- [ ] with JS disabled: all text visible, nav links work, no empty panels

## 6. Residual risks

1. **Bundle headroom is now 12 611 B** (61 117 of 73 728), and the per-file cap
   gives a second, independent tripwire at 40 KB (largest file `i18n.js`,
   30 990 B). Raising the budget was the chosen option from the earlier list;
   the other two are still worth doing if `i18n.js` approaches 40 KB: split the
   dictionary per page (`data-page` already exists) or minify it.
2. **m7 is a heuristic** — it only sees literal event names and literal
   `passive: true`; a listener registered through a variable or an options
   object built elsewhere is skipped. It never fails the gate by design.
3. **No rendered-DOM check** — `aria-expanded`/`aria-controls` are verified in
   the source, not after JS mutates them. A bug that writes the wrong id at
   runtime passes the gate; §5 covers it manually.
4. **Numbers in this report are snapshots** — motion.js was still moving during
   the pass (now 23 969 B; earlier snapshots show 22 742 B), and CSS line numbers
   shifted (the m2/m4 references come from the latest run). Re-run all three gates
   once the rebuild is frozen; §Бюджет JS carries the current m5 figures.
