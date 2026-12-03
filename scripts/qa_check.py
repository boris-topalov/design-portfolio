#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qa_check.py — static QA gate for the portfolio site, v5 (green accent).

Self-contained: Python standard library only (Python 3.8+), no third-party
dependencies. Run it from anywhere:

    python scripts/qa_check.py
    python scripts/qa_check.py --root /path/to/project
    python scripts/qa_check.py --strict          # release run
    PORTFOLIO_STRICT=1 python scripts/qa_check.py

Two modes
---------
dev (default)
    (x4) placeholder content is a WARN: every placeholder site is listed, the
    exit code stays 0 so local work is not blocked, but the debt is printed on
    every run. All other checks are FAIL-hard.

strict (--strict or PORTFOLIO_STRICT=1)
    (x4) is FAIL-hard: a placeholder handle, mailbox or fake testimonial blocks
    the release. Use this mode for the release gate / CI.

Both modes end with a "Релизный гейт: ... (strict)" line that evaluates the
release verdict, so a dev run still answers "would this ship?".

Exit code: 0 when no check fails, 1 when at least one check fails.

v4 home structure (reference: antonnevin.com)
--------------------------------------------
    hero (portrait right) -> expertise (3 cards) -> cases (with metrics)
    -> testimonials -> contact

The gate enforces that structure, the portrait <picture>/srcset budget, the
removal of the theme switch, and the i18n keys the new blocks need. It is a
static gate: it never edits a page, it reports file:line defect lists.

Checks
------
(a) required files exist, including assets/js/motion.js
(b) the anchor targets #expertise #cases #testimonials #contact exist in
    index.html and no in-page fragment link dangles
(c) five sections are present in order: hero -> expertise -> cases ->
    testimonials -> contact, each a real <section>
(d) the hero contains a <picture> with srcset and a non-empty alt
(e) every srcset candidate file exists and is <= 400 KB
(f) NO theme switch in HTML or JS: no .theme-toggle / #themeToggle,
    no data-theme attribute, no localStorage 'portfolio.theme',
    no prefers-color-scheme probe, no theme.toLight/theme.toDark strings
(g) 2-3 .case-card elements, distinct case studies, each with >= 2 .metric
(h) >= 4 .testimonial elements, each with a name and a role
(i) no forbidden JS constructs (fetch( / import / export / require() — the
    site has to work when opened directly over file://
(j) the webfont is a local file under assets/fonts
(k) i18n keys for the new blocks: expertise.*, cases.*.metric*, testimonials.*,
    contact.* — present in RU and EN

Supplemental checks kept from v2/v3 so no coverage is lost:
(x1) CSS palette contract: tokens.css defines the measured tokens and contains no
     dead light-theme / theme-switching selectors
(x2) CSS contains no external http(s) references — the site works offline
(x3) per-page chrome: <nav class="nav"> with aria-label, motion.js bundle,
     wired morph-island toggle, header CTA, hero heading

v4.1 additions (n-series)
(n1) every cover <img> carries a numeric width and height (CLS); other images
     without dimensions are reported as a note
(n2) tap targets: .btn / .header-cta / .sticky-cta .btn declare min-height
     >= 44px in CSS — heuristic, WARN-only by design
(n3) index.html contains exactly five <section> blocks, in the order
     top -> expertise -> cases -> testimonials -> contact
(n4) every .testimonial contains a .testimonial__avatar element
(n5) every .case-card has >= 2 non-empty .metric elements and every file name
     in the hero portrait srcset (and the <img src>) exists on disk

v5 additions (p-series) — green accent, full-bleed portrait, slow glow
(p1) index.html hero contains a .hero__bg layer and at least one <picture>
     whose <img>/<source> carries fetchpriority="high" (the LCP portrait must
     be hinted; a hint on some other element does not count)
(p2) assets/img/portrait/portrait-bg-96.webp and .jpg exist and each is
     <= 8 KB — the blurred backdrop copy is meant to be nearly free
(p3) the footer has an animation and every declared duration is >= 20 s.
     The check reads `animation` / `animation-duration` on .site-footer and
     .footer-glow (including ::before/::after), resolves var() through
     tokens.css, and FAILS when a loop is provably faster, when no duration is
     declared (0 s default), when the duration hides behind an unresolvable
     var(), or when the referenced @keyframes does not exist. Fast loops read
     as flicker, which the v5 brief forbids outright.
(p4) inside @media (prefers-reduced-motion: reduce) the footer animation is
     switched off — an explicit .site-footer / .footer-glow rule with
     `animation: none` (or animation-duration <= .01s), or the universal `*`
     reset carrying `animation: none`. Rules outside the media query never
     satisfy it.
(p5) at least 3 of #expertise / #cases / #testimonials / #contact carry a glow
     painted on the section or its ::before/::after (a gradient, blur,
     drop-shadow or box-shadow), and a body::before glow layer exists for the
     page-wide wash. A plain solid background is not a glow.

Missing files are reported as a FAIL with a clear message, never as a
traceback: pages that have not been built yet simply fail the gate.

Known limitations of the JS scan
--------------------------------
It is a lightweight lexical scanner, not a JS parser. It blanks out comments,
string literals, template literals and regex literals, then looks for the
forbidden tokens in what is left. Code inside a template-literal ${...}
substitution is not analysed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REQUIRED_FILES = (
    "index.html",
    "cases/youtravel.html",
    "cases/finance-dashboard.html",
    "cases/case-3.html",
    "assets/css/tokens.css",
    "assets/css/base.css",
    "assets/css/components.css",
    "assets/js/i18n.js",
    "assets/js/main.js",
    "assets/js/motion.js",
)

# (b) anchor ids the v4 home navigation points at.
REQUIRED_ANCHORS = ("expertise", "cases", "testimonials", "contact")

# (c) the five home sections, in order. Each entry is a set of accepted ids.
SECTION_ORDER = (
    ("hero", {"top", "hero"}),
    ("expertise", {"expertise"}),
    ("cases", {"cases"}),
    ("testimonials", {"testimonials"}),
    ("contact", {"contact"}),
)

# (e) portrait / responsive image budget.
MAX_SRCSET_BYTES = 400 * 1024

# (g) home grid: 2-3 case cards, each with at least two metrics.
MIN_CASE_CARDS = 2
MAX_CASE_CARDS = 3
MIN_METRICS_PER_CARD = 2

# (h) social proof block.
MIN_TESTIMONIALS = 4

# (n1)/(n3)/(n4)/(n5) v4.1 additions.
MIN_TAP_TARGET_PX = 44
HOME_SECTIONS = (
    ("hero", {"top", "hero"}),
    ("expertise", {"expertise"}),
    ("cases", {"cases"}),
    ("testimonials", {"testimonials"}),
    ("contact", {"contact"}),
)
STRICT_ENV = "PORTFOLIO_STRICT"
TRUTHY = {"1", "true", "yes", "on"}

# (p1)-(p5) v5 additions: full-bleed hero portrait, green accent glows, a slow
# footer shimmer and its reduced-motion escape hatch.
HERO_BG_CLASS = "hero__bg"
HERO_BG_ASSETS = (
    ("assets/img/portrait/portrait-bg-96.webp", 8 * 1024),
    ("assets/img/portrait/portrait-bg-96.jpg", 8 * 1024),
)
FOOTER_ANIM_SELECTORS = (".site-footer", ".footer-glow")
FOOTER_MIN_ANIMATION_S = 20.0
GLOW_SECTION_TARGETS = (
    ("#expertise", (".expertise",)),
    ("#cases", (".cases",)),
    ("#testimonials", (".testimonials",)),
    ("#contact", (".contact-band",)),
)
MIN_GLOW_SECTIONS = 3
BODY_GLOW_TOKENS = ("body", "html body")
GLOW_STRONG_PROPS = (
    "background", "background-image", "box-shadow", "filter",
    "backdrop-filter",
)
GLOW_VALUE_RE = re.compile(
    r"gradient\(|blur\(|drop-shadow\(|var\(--glow|var\(--grad", re.IGNORECASE
)
TIME_RE = re.compile(r"(-?\d*\.?\d+)\s*(ms|s)\b", re.IGNORECASE)
ANIM_KEYWORDS = {
    "infinite", "linear", "ease", "ease-in", "ease-out", "ease-in-out",
    "step-start", "step-end", "normal", "reverse", "alternate",
    "alternate-reverse", "forwards", "backwards", "both", "none", "running",
    "paused", "initial", "inherit", "unset", "revert",
}

# (i) Constructs that break the site when it is opened over file://.
# require() is CommonJS-only, so it fails in a plain <script> as well.
FORBIDDEN_JS = ("fetch(", "import ", "export ", "require(")

# Same class of defect, reported as a warning only.
WARN_JS = ("import(", "export{")

# (f) Theme-switch leftovers. The v4 site has ONE theme, so any of these means
# the old switch survived the rebuild.
THEME_TOGGLE_PATTERNS = (
    ("theme-toggle class", re.compile(r"theme[\s_-]?toggle", re.IGNORECASE)),
    ("themeToggle id", re.compile(r"\bthemeToggle\b")),
    ("data-theme attribute", re.compile(r"data-theme")),
    ("portfolio.theme storage", re.compile(r"portfolio[.\[\]'\"]{0,3}theme",
                                           re.IGNORECASE)),
    ("prefers-color-scheme probe", re.compile(r"prefers-color-scheme",
                                              re.IGNORECASE)),
    ("dead theme i18n keys", re.compile(r"theme\.(?:to|toggle|switch)",
                                        re.IGNORECASE)),
)

# (x1) palette tokens the contrast gate needs.
PALETTE_TOKENS = ("--bg", "--text", "--muted", "--accent", "--on-accent")
TEAL_CANDIDATES = ("--teal", "--accent-2", "--accent-teal", "--teal-ink",
                   "--accent-secondary", "--secondary", "--color-teal")

# (x1) Dead theme selectors in CSS.
CSS_THEME_PATTERNS = (
    ("light theme selector", re.compile(r"\[\s*data-theme\s*=\s*[\"']?light",
                                        re.IGNORECASE)),
    ("theme-toggle selector", re.compile(r"\.theme[\s_-]?toggle", re.IGNORECASE)),
    ("prefers-color-scheme block", re.compile(r"prefers-color-scheme",
                                              re.IGNORECASE)),
    ("color-scheme: light", re.compile(r"color-scheme\s*:\s*light",
                                       re.IGNORECASE)),
)
CSS_THEME_WARN = (
    ("leftover [data-theme=dark] block",
     re.compile(r"\[\s*data-theme\s*=\s*[\"']?dark", re.IGNORECASE)),
)

# (j) Local webfont requirements.
FONT_DIR_PARTS = ("assets", "fonts")
MIN_FONT_BYTES = 50 * 1024

TELEGRAM_LINK_PREFIXES = (
    "https://t.me/",
    "http://t.me/",
    "https://telegram.me/",
    "http://telegram.me/",
    "tg://resolve?domain=",
)

# Link targets that are not files inside the project.
SKIP_LINK_PREFIXES = (
    "mailto:",
    "tel:",
    "javascript:",
    "data:",
    "http://",
    "https://",
    "//",
)

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

# Directories that never contain site pages.
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".qa", ".design"}


# ---------------------------------------------------------------------------
# Minimal DOM
# ---------------------------------------------------------------------------


class Node:
    """One element of the page tree. Text lives on the nearest element."""

    __slots__ = ("tag", "attrs", "line", "parent", "children", "text")

    def __init__(self, tag, attrs, line, parent):
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.parent = parent
        self.children = []
        self.text = []

    # -- helpers -----------------------------------------------------------
    @property
    def classes(self):
        return (self.attrs.get("class") or "").split()

    def has_class(self, name):
        return name in self.classes

    def iter(self):
        yield self
        for child in self.children:
            yield from child.iter()

    def inner_text(self):
        chunks = []
        for node in self.iter():
            if node.text:
                chunks.extend(node.text)
        return " ".join(" ".join(chunks).split())

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"<{self.tag} line={self.line} class={' '.join(self.classes)}>"


class DomBuilder(HTMLParser):
    """Builds a Node tree. Tolerates unclosed tags, keeps line numbers."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, 1, None)
        self.stack = [self.root]

    @staticmethod
    def _attrs(attrs):
        result = {}
        for name, value in attrs:
            if name not in result:  # browsers keep the first occurrence
                result[name] = value if value is not None else ""
        return result

    def handle_starttag(self, tag, attrs):
        node = Node(tag, self._attrs(attrs), self.getpos()[0], self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, self._attrs(attrs), self.getpos()[0], self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if data.strip():
            self.stack[-1].text.append(data)


def parse_page(path: Path) -> Node:
    builder = DomBuilder()
    builder.feed(path.read_text(encoding="utf-8", errors="replace"))
    builder.close()
    return builder.root


def elements(doc: Node):
    """Every element node, document order."""
    return [node for node in doc.iter() if node.tag != "#document"]


def nodes_with_class(doc: Node, predicate):
    return [node for node in elements(doc) if any(predicate(token)
                                                  for token in node.classes)]


def node_by_id(doc: Node, ids):
    wanted = {ids} if isinstance(ids, str) else set(ids)
    for node in elements(doc):
        if (node.attrs.get("id") or "").strip() in wanted:
            return node
    return None


# ---------------------------------------------------------------------------
# Link resolution
# ---------------------------------------------------------------------------


def resolve_link(base_dir: Path, root: Path, value: str):
    """Resolve a link target. Returns (target_path_or_None, ok, reason)."""
    raw = value.strip()
    if not raw:
        return None, True, "empty"

    lowered = raw.lower()
    if lowered.startswith(SKIP_LINK_PREFIXES):
        return None, True, "external/scheme"
    if raw.startswith("#"):
        return None, True, "fragment"

    path = raw.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return None, True, "fragment/query only"

    path = unquote(path)
    if path.startswith("/"):
        target = (root / path.lstrip("/")).resolve()
    else:
        target = (base_dir / path).resolve()

    if target.exists():
        return target, True, "ok"
    return target, False, "not found"


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def srcset_urls(value: str):
    """First token of every comma-separated srcset candidate."""
    urls = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        url = part.split()[0]
        if url:
            urls.append(url)
    return urls


# ---------------------------------------------------------------------------
# JS scanning
# ---------------------------------------------------------------------------

REGEX_PRECEDERS = set("(,=:[!&|?{};+-*%~^<>\n")
REGEX_KEYWORDS = {
    "return", "typeof", "instanceof", "in", "of", "new", "delete",
    "void", "throw", "case", "do", "else", "yield", "await",
}


def _regex_starts(text: str, index: int) -> bool:
    """Heuristic: does the '/' at *index* open a regex literal?"""
    j = index - 1
    while j >= 0 and text[j] in " \t\r\n":
        j -= 1
    if j < 0:
        return True
    char = text[j]
    if char.isalnum() or char in "_$":
        k = j
        while k >= 0 and (text[k].isalnum() or text[k] in "_$"):
            k -= 1
        return text[k + 1:j + 1] in REGEX_KEYWORDS
    return char in REGEX_PRECEDERS


def _skip_regex(text: str, index: int):
    """Return the index just past the regex literal starting at *index*."""
    j = index + 1
    n = len(text)
    in_class = False
    while j < n:
        char = text[j]
        if char == "\\":
            j += 2
            continue
        if char == "\n":
            return None
        if in_class:
            if char == "]":
                in_class = False
            j += 1
            continue
        if char == "[":
            in_class = True
            j += 1
            continue
        if char == "/":
            j += 1
            break
        j += 1
    else:
        return None
    while j < n and text[j].isalpha():
        j += 1
    return j


def mask_js(text: str) -> str:
    """Blank out comments, strings, templates and regexes, keeping positions."""
    out = []
    i = 0
    n = len(text)
    state = "code"  # code | line | block | str | tmpl
    quote = ""
    while i < n:
        char = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if state == "code":
            if char == "/" and nxt == "/":
                out.append("  ")
                i += 2
                state = "line"
                continue
            if char == "/" and nxt == "*":
                out.append("  ")
                i += 2
                state = "block"
                continue
            if char == "/" and _regex_starts(text, i):
                end = _skip_regex(text, i)
                if end is not None:
                    for k in range(i, end):
                        out.append("\n" if text[k] == "\n" else " ")
                    i = end
                    continue
            if char in "\"'":
                quote = char
                out.append(" ")
                i += 1
                state = "str"
                continue
            if char == "`":
                out.append(" ")
                i += 1
                state = "tmpl"
                continue
            out.append(char)
            i += 1
            continue

        if state == "line":
            if char == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue

        if state == "block":
            if char == "*" and nxt == "/":
                out.append("  ")
                i += 2
                state = "code"
                continue
            out.append("\n" if char == "\n" else " ")
            i += 1
            continue

        # state == "str" or "tmpl"
        if char == "\\":
            out.append("  " if nxt else " ")
            i += 2
            continue
        if (state == "str" and char == quote) or (state == "tmpl" and char == "`"):
            out.append(" ")
            i += 1
            state = "code"
            continue
        out.append("\n" if char == "\n" else " ")
        i += 1

    return "".join(out)


def scan_js(path: Path, root: Path):
    """Return (problems, warnings) for one JS file."""
    problems = []
    warnings = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"{_rel(path, root)}: cannot read file ({exc})"], warnings

    masked = mask_js(text)
    rel = _rel(path, root)

    for token in FORBIDDEN_JS:
        for match in re.finditer(re.escape(token), text):
            start = match.start()
            if masked[start:start + len(token)] == token:
                line = text.count("\n", 0, start) + 1
                problems.append(
                    f"{rel}:{line}: forbidden construct {token!r} "
                    f"(breaks file://)"
                )

    for token in WARN_JS:
        for match in re.finditer(re.escape(token), text):
            start = match.start()
            if masked[start:start + len(token)] == token:
                line = text.count("\n", 0, start) + 1
                warnings.append(
                    f"{rel}:{line}: {token!r} also breaks file:// "
                    f"(warning only)"
                )

    return problems, warnings


# ---------------------------------------------------------------------------
# File discovery
# ---------------------------------------------------------------------------


def _walk_files(root: Path, extensions):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            if name.lower().endswith(extensions):
                found.append(Path(dirpath) / name)
    return sorted(found)


def discover_html(root: Path):
    return _walk_files(root, (".html", ".htm"))


def discover_js(root: Path):
    return _walk_files(root, (".js", ".mjs"))


def discover_css(root: Path):
    return _walk_files(root, (".css",))


# ---------------------------------------------------------------------------
# Checks (a) - (k)
# ---------------------------------------------------------------------------


def check_required_files(root: Path):
    missing = [rel for rel in REQUIRED_FILES if not (root / rel).is_file()]
    if missing:
        details = [
            f"missing {len(missing)} of {len(REQUIRED_FILES)} required files:"
        ]
        details += [f"  - {rel}" for rel in missing]
        return False, details
    return True, [f"all {len(REQUIRED_FILES)} required files present "
                  f"(incl. assets/js/motion.js)"]


def check_links(root: Path, pages, docs):
    if not pages:
        return False, ["no HTML files found under the project root "
                       "(site not built yet)"]
    problems = []
    total = 0
    for page in pages:
        base_dir = page.parent
        for node in elements(docs[page]):
            for attr in ("href", "src"):
                value = node.attrs.get(attr)
                if value is None:
                    continue
                target, ok, _reason = resolve_link(base_dir, root, value)
                if ok:
                    total += 1
                    continue
                problems.append(
                    f"{_rel(page, root)}:{node.line}: {attr}=\"{value}\" -> "
                    f"not found (resolved to {target})"
                )
    if problems:
        return False, problems
    return True, [f"{total} link targets checked in {len(pages)} page(s), "
                  f"all resolve"]


def check_anchors(root: Path, docs):
    """(b) required anchors exist and no in-page fragment dangles."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]

    doc = docs[index]
    ids = {}
    for node in elements(doc):
        value = (node.attrs.get("id") or "").strip()
        if value:
            ids.setdefault(value, node.line)

    problems = []
    for anchor in REQUIRED_ANCHORS:
        if anchor not in ids:
            problems.append(
                f"index.html: no element with id=\"{anchor}\" — the anchor "
                f"#{anchor} is required by the v4 structure and by the "
                f"navigation"
            )

    for node in elements(doc):
        href = node.attrs.get("href") or ""
        if not href.startswith("#") or len(href) < 2:
            continue
        target = href[1:]
        if target.startswith("!"):
            continue
        if target not in ids:
            problems.append(
                f"index.html:{node.line}: href=\"{href}\" dangles — no element "
                f"with id=\"{target}\" on the page"
            )

    if problems:
        return False, problems
    found = ", ".join(f"#{anchor} (line {ids[anchor]})"
                      for anchor in REQUIRED_ANCHORS)
    return True, [f"anchor targets present: {found}; every fragment link "
                  f"resolves"]


def check_sections(root: Path, docs):
    """(c) five sections, in reference order, each a real <section>."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]

    problems = []
    positions = {}
    order = []
    for node in elements(doc):
        order.append(node)

    for name, accepted in SECTION_ORDER:
        node = node_by_id(doc, accepted)
        if node is None:
            wanted = " or ".join(sorted(accepted))
            problems.append(
                f"index.html: section \"{name}\" missing — expected an element "
                f"with id {wanted}"
            )
            continue
        if node.tag != "section":
            problems.append(
                f"index.html:{node.line}: section \"{name}\" is a <{node.tag}>, "
                f"not a <section> — the v4 outline needs five real sections"
            )
        positions[name] = order.index(node)

    if len(positions) == len(SECTION_ORDER):
        actual = [name for name, _ in
                  sorted(positions.items(), key=lambda item: item[1])]
        expected = [name for name, _ in SECTION_ORDER]
        if actual != expected:
            problems.append(
                "index.html: section order is " + " -> ".join(actual) +
                "; expected " + " -> ".join(expected)
            )

    if problems:
        return False, problems
    return True, [
        "five sections in order: " + " -> ".join(
            f"{name} (line {positions[name] + 0})" for name, _ in SECTION_ORDER
        )
    ]


def _hero_node(doc: Node):
    node = node_by_id(doc, {"top", "hero"})
    if node is not None:
        return node
    for candidate in elements(doc):
        if candidate.tag == "section" and candidate.has_class("hero"):
            return candidate
    for candidate in elements(doc):
        if candidate.tag == "section":
            return candidate
    return None


def check_hero_picture(root: Path, docs):
    """(d) hero has <picture> with srcset and a non-empty img alt."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    hero = _hero_node(doc)
    if hero is None:
        return False, ["index.html: no <section> found — cannot locate the hero"]

    pictures = [node for node in hero.iter() if node.tag == "picture"]
    if not pictures:
        return False, [
            f"index.html:{hero.line}: hero has no <picture> — the v4 hero "
            f"needs a responsive portrait (source srcset + img fallback)"
        ]

    problems = []
    usable = []
    for picture in pictures:
        sources = [node for node in picture.iter() if node.tag == "source"]
        with_srcset = [node for node in sources
                       if (node.attrs.get("srcset") or "").strip()]
        images = [node for node in picture.iter() if node.tag == "img"]
        if not with_srcset:
            problems.append(
                f"index.html:{picture.line}: <picture> has no <source srcset> — "
                f"the portrait is not responsive"
            )
        if not images:
            problems.append(
                f"index.html:{picture.line}: <picture> has no <img> fallback"
            )
            continue
        for img in images:
            alt = img.attrs.get("alt")
            if alt is None:
                problems.append(
                    f"index.html:{img.line}: portrait <img> has no alt attribute"
                )
            elif not alt.strip():
                problems.append(
                    f"index.html:{img.line}: portrait <img> has an empty alt "
                    f"(a portrait is content, not decoration)"
                )
            if not (img.attrs.get("src") or "").strip():
                problems.append(
                    f"index.html:{img.line}: portrait <img> has no src"
                )
        if with_srcset and images:
            usable.append(picture)

    if problems:
        return False, problems
    picture = usable[0]
    srcsets = sum(len(srcset_urls(node.attrs.get("srcset") or ""))
                  for node in picture.iter()
                  if node.tag in ("source", "img")
                  and node.attrs.get("srcset"))
    return True, [
        f"index.html:{picture.line}: hero <picture> with srcset "
        f"({srcsets} candidate(s)) and a non-empty alt"
    ]


def check_srcset_assets(root: Path, pages, docs):
    """(e) every srcset candidate exists on disk and is <= 400 KB."""
    problems = []
    checked = 0
    sizes = []
    found_any = False

    for page in pages:
        base_dir = page.parent
        for node in elements(docs[page]):
            value = node.attrs.get("srcset")
            if not value or not value.strip():
                continue
            found_any = True
            for url in srcset_urls(value):
                lowered = url.lower()
                if lowered.startswith(("data:", "http://", "https://", "//")):
                    continue
                checked += 1
                target = (base_dir / unquote(url)).resolve()
                if not target.is_file():
                    problems.append(
                        f"{_rel(page, root)}:{node.line}: srcset candidate "
                        f"\"{url}\" not found (resolved to {target})"
                    )
                    continue
                size = target.stat().st_size
                shown = _rel(target, root)
                sizes.append(f"{shown} ({size // 1024} KB)")
                if size > MAX_SRCSET_BYTES:
                    problems.append(
                        f"{_rel(page, root)}:{node.line}: srcset asset {shown} "
                        f"is {size} bytes ({size / 1024:.0f} KB) > "
                        f"{MAX_SRCSET_BYTES} bytes (400 KB)"
                    )

    if not found_any:
        return False, ["no srcset attribute found in any page — the hero "
                       "portrait is not responsive"]
    if problems:
        return False, problems
    return True, [f"{checked} srcset candidate(s) exist and fit 400 KB: "
                  + ", ".join(sizes)]


def check_no_theme_switch(root: Path, pages, js_files, css_files, docs):
    """(f) no theme switch in HTML or JS."""
    problems = []

    for page in pages:
        rel = _rel(page, root)
        doc = docs[page]
        for node in elements(doc):
            if "data-theme" in node.attrs:
                problems.append(
                    f"{rel}:{node.line}: <{node.tag}> carries data-theme="
                    f"\"{node.attrs['data-theme']}\" — v4 has one theme and no "
                    f"attribute switch"
                )
            for token in node.classes:
                if re.fullmatch(r"theme[\s_-]?toggle", token, re.IGNORECASE):
                    problems.append(
                        f"{rel}:{node.line}: class \"{token}\" is a theme "
                        f"toggle — it must be removed in v4"
                    )
            if (node.attrs.get("id") or "") == "themeToggle":
                problems.append(
                    f"{rel}:{node.line}: id=\"themeToggle\" is a theme toggle "
                    f"— it must be removed in v4"
                )
            if node.tag == "script" and node.text:
                inline = "\n".join(node.text)
                for name, pattern in THEME_TOGGLE_PATTERNS:
                    for match in pattern.finditer(inline):
                        line = node.line + inline.count("\n", 0, match.start())
                        problems.append(
                            f"{rel}:~{line}: inline script still contains "
                            f"{name} ({match.group(0)!r})"
                        )

    for path in js_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        masked = mask_js(text)
        rel = _rel(path, root)
        for name, pattern in THEME_TOGGLE_PATTERNS:
            for match in pattern.finditer(text):
                start = match.start()
                # Skip the match when it only lives inside a comment/string.
                if not masked[start:match.end()].strip():
                    continue
                line = text.count("\n", 0, start) + 1
                problems.append(
                    f"{rel}:{line}: {name} ({match.group(0)!r}) — theme switch "
                    f"code survives the v4 rebuild"
                )

    for path in css_files:
        rel = _rel(path, root)
        text = strip_css_comments(path.read_text(encoding="utf-8",
                                                 errors="replace"))
        for name, pattern in CSS_THEME_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                problems.append(
                    f"{rel}:{line}: {name} ({match.group(0)!r}) — dead theme "
                    f"CSS in a single-theme build"
                )

    notes = []
    for path in css_files:
        rel = _rel(path, root)
        text = strip_css_comments(path.read_text(encoding="utf-8",
                                                 errors="replace"))
        for name, pattern in CSS_THEME_WARN:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                notes.append(
                    f"note: {rel}:{line}: {name} — dead while <html> has no "
                    f"data-theme (the palette resolves through :root), but it "
                    f"reads as a switch that no longer exists"
                )

    if problems:
        return False, problems + notes
    return True, [
        f"{len(pages)} page(s), {len(js_files)} JS file(s) and "
        f"{len(css_files)} CSS file(s): no .theme-toggle, data-theme, "
        f"localStorage 'portfolio.theme' or light-theme CSS"
    ] + notes


def _case_cards(doc: Node):
    return nodes_with_class(doc, lambda token: token == "case-card")


METRIC_TOKEN_RE = re.compile(r"[a-z0-9]*(?:-|__)metric", re.IGNORECASE)


def _metric_nodes(card: Node):
    """Elements that ARE a metric: .metric, .case-metric, .case-card__metric.

    Sub-parts such as .metric__value or .metric--big are not counted: they
    belong to the metric, they are not a second one.
    """
    return [node for node in card.iter()
            if node is not card
            and any(token == "metric" or METRIC_TOKEN_RE.fullmatch(token)
                    for token in node.classes)]


def check_case_cards(root: Path, docs):
    """(g) 2-3 case cards, distinct studies, >= 2 metrics each."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    cards = _case_cards(doc)
    problems = []

    if not (MIN_CASE_CARDS <= len(cards) <= MAX_CASE_CARDS):
        problems.append(
            f"index.html: found {len(cards)} .case-card element(s); the v4 home "
            f"grid expects {MIN_CASE_CARDS}-{MAX_CASE_CARDS}"
        )

    targets = []
    metric_total = 0
    for number, card in enumerate(cards, 1):
        into_cases = []
        for node in card.iter():
            href = node.attrs.get("href")
            if not href:
                continue
            target, ok, _reason = resolve_link(index.parent, root, href)
            if not ok:
                problems.append(
                    f"index.html:{node.line}: .case-card #{number} "
                    f"href=\"{href}\" -> not found (resolved to {target})"
                )
                continue
            if (target is not None
                    and target.suffix.lower() in (".html", ".htm")
                    and target.parent.name == "cases"):
                into_cases.append(href)
        if not into_cases:
            problems.append(
                f"index.html:{card.line}: .case-card #{number} has no href into "
                f"cases/ — the card does not open a case study"
            )
        targets.extend(into_cases)

        metrics = _metric_nodes(card)
        metric_total += len(metrics)
        if len(metrics) < MIN_METRICS_PER_CARD:
            problems.append(
                f"index.html:{card.line}: .case-card #{number} has "
                f"{len(metrics)} .metric element(s); the v4 card shows at least "
                f"{MIN_METRICS_PER_CARD} hard numbers"
            )
        for metric in metrics:
            if not metric.inner_text().strip():
                problems.append(
                    f"index.html:{metric.line}: .metric is empty — a metric "
                    f"without a number is decoration"
                )

    if len(cards) > 1 and len(set(targets)) < len(cards):
        problems.append(
            f"index.html: the {len(cards)} .case-card elements point at only "
            f"{len(set(targets))} distinct case study page(s): "
            + ", ".join(sorted(set(targets)))
        )

    # Expand toggles are optional in v4, but if present they must be wired.
    toggles = [node for node in elements(doc)
               if "data-expand-toggle" in node.attrs]
    ids = {(node.attrs.get("id") or "").strip() for node in elements(doc)}
    for node in toggles:
        if "aria-expanded" not in node.attrs:
            problems.append(
                f"index.html:{node.line}: [data-expand-toggle] has no "
                f"aria-expanded"
            )
        controls = (node.attrs.get("aria-controls") or "").strip()
        if not controls:
            problems.append(
                f"index.html:{node.line}: [data-expand-toggle] has no "
                f"aria-controls"
            )
        elif controls not in ids:
            problems.append(
                f"index.html:{node.line}: aria-controls={controls!r} matches no "
                f"id on the page (the expandable panel is not connected)"
            )

    if problems:
        return False, problems
    return True, [
        f"index.html: {len(cards)} .case-card with {metric_total} .metric total, "
        f"distinct case studies, all links resolve"
    ]


def _testimonials(doc: Node):
    return nodes_with_class(
        doc,
        lambda token: token == "testimonial" or token.startswith("testimonial-"),
    )


def check_testimonials(root: Path, docs):
    """(h) >= 4 testimonials, each with a name and a role."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    items = _testimonials(doc)
    problems = []

    if len(items) < MIN_TESTIMONIALS:
        problems.append(
            f"index.html: found {len(items)} .testimonial element(s); the v4 "
            f"social-proof block needs at least {MIN_TESTIMONIALS}"
        )

    for number, item in enumerate(items, 1):
        name = None
        role = None
        for node in item.iter():
            for token in node.classes:
                lowered = token.lower()
                if name is None and ("name" in lowered or "author" in lowered):
                    if node.inner_text().strip():
                        name = node.inner_text().strip()
                if role is None and ("role" in lowered or "position" in lowered
                                     or "company" in lowered):
                    if node.inner_text().strip():
                        role = node.inner_text().strip()
        if not name:
            problems.append(
                f"index.html:{item.line}: .testimonial #{number} has no author "
                f"name element (class containing \"name\" or \"author\")"
            )
        if not role:
            problems.append(
                f"index.html:{item.line}: .testimonial #{number} has no role "
                f"element (class containing \"role\", \"position\" or "
                f"\"company\")"
            )

    if problems:
        return False, problems
    return True, [f"index.html: {len(items)} .testimonial elements, each with a "
                  f"name and a role"]


def check_js(root: Path, js_files):
    if not js_files:
        return False, ["no JS files found under the project root "
                       "(site not built yet)"], []
    problems = []
    warnings = []
    for path in js_files:
        file_problems, file_warnings = scan_js(path, root)
        problems += file_problems
        warnings += file_warnings
    if problems:
        return False, problems, warnings
    return True, [f"{len(js_files)} JS file(s) scanned, no forbidden constructs"], \
        warnings


FONT_FACE_RE = re.compile(r"@font-face\s*\{([^{}]*)\}", re.IGNORECASE | re.DOTALL)
CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)([^)\"']+)\1\s*\)", re.IGNORECASE)


def strip_css_comments(text: str) -> str:
    """Replace /* ... */ comments with whitespace, preserving offsets/lines."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                end = n - 2
            chunk = text[i:end + 2]
            out.append("".join("\n" if ch == "\n" else " " for ch in chunk))
            i = end + 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def check_local_fonts(root: Path, css_files):
    """(j) @font-face uses an existing local font file (>50 KB) from assets/fonts."""
    if not css_files:
        return False, ["no CSS files found under the project root"]
    problems = []
    faces = 0
    ok_fonts = []
    fonts_dir = root.joinpath(*FONT_DIR_PARTS).resolve()

    for path in css_files:
        rel = _rel(path, root)
        text = strip_css_comments(path.read_text(encoding="utf-8",
                                                 errors="replace"))
        for match in FONT_FACE_RE.finditer(text):
            faces += 1
            body = match.group(1)
            line = _line_of(text, match.start())
            urls = CSS_URL_RE.findall(body)
            if not urls:
                problems.append(f"{rel}:{line}: @font-face has no url() source")
                continue
            for _quote, raw in urls:
                target_url = unquote(raw.strip())
                lowered = target_url.lower()
                if lowered.startswith(("http://", "https://", "//")):
                    problems.append(
                        f"{rel}:{line}: @font-face points to external URL "
                        f"{target_url!r}"
                    )
                    continue
                if lowered.startswith("data:"):
                    problems.append(
                        f"{rel}:{line}: @font-face uses a data: URI instead of a "
                        f"local font file"
                    )
                    continue
                if target_url.startswith("/"):
                    target = (root / target_url.lstrip("/")).resolve()
                else:
                    target = (path.parent / target_url).resolve()
                try:
                    target.relative_to(fonts_dir)
                except ValueError:
                    problems.append(
                        f"{rel}:{line}: font file is not under assets/fonts: "
                        f"{target_url!r}"
                    )
                    continue
                if not target.is_file():
                    problems.append(
                        f"{rel}:{line}: font file not found: "
                        f"{_rel(target, root)}"
                    )
                    continue
                size = target.stat().st_size
                if size <= MIN_FONT_BYTES:
                    problems.append(
                        f"{rel}:{line}: font file too small: "
                        f"{_rel(target, root)} = {size} bytes "
                        f"(need > {MIN_FONT_BYTES})"
                    )
                    continue
                ok_fonts.append(f"{_rel(target, root)} ({size} bytes)")

    if faces == 0:
        problems.append("no @font-face rule found in CSS")
    if problems:
        return False, problems
    return True, [
        f"{faces} @font-face rule(s) checked; local fonts: " + ", ".join(ok_fonts)
    ]


def load_i18n(path: Path):
    """Return the parsed window.I18N object, or None when unreadable."""
    if not path.is_file():
        return None
    source = path.read_text(encoding="utf-8", errors="replace")
    marker = "window.I18N ="
    start = source.find(marker)
    if start == -1:
        return None
    raw = source[start + len(marker):].strip()
    if raw.endswith(";"):
        raw = raw[:-1].strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


# (k) key families the v4 blocks need: (label, regex, min count)
I18N_FAMILIES = (
    ("expertise.*", re.compile(r"^expertise\.[A-Za-z0-9_.]+$"), 1),
    ("cases.*.metric*", re.compile(r"^cases\.[A-Za-z0-9]+\.metric[A-Za-z0-9_.]*$"), 2),
    ("testimonials.*", re.compile(r"^testimonials\.[A-Za-z0-9_.]+$"), 4),
    ("contact.*", re.compile(r"^contact\.[A-Za-z0-9_.]+$"), 2),
)


def check_i18n_keys(root: Path):
    """(k) i18n keys for the new v4 blocks, in RU and EN."""
    path = root / "assets" / "js" / "i18n.js"
    data = load_i18n(path)
    if data is None:
        return False, [f"{_rel(path, root)}: cannot read or parse the dictionary"]

    page = data.get("index")
    if not isinstance(page, dict):
        return False, [f"{_rel(path, root)}: no 'index' page dictionary"]

    problems = []
    details = []
    for lang in ("ru", "en"):
        keys = page.get(lang)
        if not isinstance(keys, dict):
            problems.append(f"{_rel(path, root)}: index/{lang} dictionary missing")
            continue
        for label, pattern, minimum in I18N_FAMILIES:
            matches = sorted({key for key in keys if pattern.match(str(key))})
            if len(matches) < minimum:
                problems.append(
                    f"{_rel(path, root)}: index/{lang}: {len(matches)} key(s) "
                    f"match {label} (need >= {minimum})"
                )
            else:
                details.append(
                    f"index/{lang} {label}: {len(matches)} key(s) "
                    f"({', '.join(matches[:3])}{' …' if len(matches) > 3 else ''})"
                )

    if problems:
        return False, problems
    return True, details


# ---------------------------------------------------------------------------
# Supplemental checks (x1) - (x3)
# ---------------------------------------------------------------------------


def check_palette_css(root: Path, css_files, docs, pages):
    """(x1) tokens.css defines the palette the other gates measure."""
    if not css_files:
        return False, ["no CSS files found under the project root"]
    tokens_path = root / "assets" / "css" / "tokens.css"
    problems = []
    details = []

    if not tokens_path.is_file():
        problems.append("assets/css/tokens.css not found")
    else:
        text = strip_css_comments(tokens_path.read_text(encoding="utf-8",
                                                       errors="replace"))
        for name in PALETTE_TOKENS:
            match = re.search(re.escape(name) + r"\s*:\s*([^;]+);", text)
            if not match:
                problems.append(f"assets/css/tokens.css: token {name} is not "
                                f"defined")
                continue
            line = _line_of(text, match.start())
            details.append(f"{name} = {match.group(1).strip()} (line {line})")
        soft = re.search(r"--accent-soft\s*:\s*([^;]+);", text)
        if soft:
            details.append(f"--accent-soft = {soft.group(1).strip()} "
                           f"(line {_line_of(text, soft.start())})")
        else:
            details.append("--accent-soft is not defined (advisory row in "
                           "contrast_check.py will SKIP)")
        # v5 collapsed the cool secondary into the accent, so a separate teal
        # token is optional; the alias is reported when it survives.
        secondary = [name for name in TEAL_CANDIDATES
                     if re.search(re.escape(name) + r"\s*:", text)]
        if secondary:
            details.append("secondary alias still defined: "
                           + ", ".join(secondary))

    if problems:
        return False, problems

    return True, details + [
        "palette tokens defined; single-theme CSS (no light selector) "
        "verified in check (f)"
    ]


def check_offline_css(root: Path, css_files):
    """(x2) CSS must not reference external domains (offline operation)."""
    if not css_files:
        return False, ["no CSS files found under the project root"]
    problems = []
    checked = 0

    for path in css_files:
        rel = _rel(path, root)
        text = strip_css_comments(path.read_text(encoding="utf-8",
                                                 errors="replace"))

        for match in CSS_URL_RE.finditer(text):
            checked += 1
            raw = unquote(match.group(2).strip())
            if raw.lower().startswith(("http://", "https://", "//")):
                problems.append(
                    f"{rel}:{_line_of(text, match.start())}: external URL in "
                    f"CSS: {raw!r}"
                )

        for match in re.finditer(r"@import\s+([^;]+);", text, re.IGNORECASE):
            statement = match.group(1)
            line = _line_of(text, match.start())
            external = [
                unquote(url.strip())
                for _quote, url in CSS_URL_RE.findall(statement)
                if url.strip().lower().startswith(("http://", "https://", "//"))
            ]
            bare = re.match(r'\s*["\']([^"\']+)["\']', statement)
            if bare and bare.group(1).lower().startswith(("http://", "https://",
                                                          "//")):
                external.append(bare.group(1))
            for target in external:
                problems.append(f"{rel}:{line}: external @import: {target!r}")

    if problems:
        return False, problems
    return True, [f"{checked} CSS url() reference(s) checked, no external "
                  f"domains found"]


PLACEHOLDER_PATTERNS = (
    ("placeholder author name", re.compile(r"Имя\s+Фамилия", re.IGNORECASE)),
    ("placeholder testimonial copy", re.compile(r"Заглушка|Плейсхолдер",
                                                re.IGNORECASE)),
    ("placeholder telegram handle", re.compile(r"t\.me/USERNAME", re.IGNORECASE)),
    ("placeholder e-mail", re.compile(r"EMAIL@EXAMPLE\.COM|mailto:[^\"']*example\.com",
                                      re.IGNORECASE)),
    ("lorem ipsum", re.compile(r"lorem ipsum", re.IGNORECASE)),
)

# Patterns that mean a broken contact route: these fail on every page, stub or
# not, because a visitor who clicks them reaches a 404 or a dead mailbox.
CONTACT_KINDS = ("placeholder telegram handle", "placeholder e-mail")


def strip_html_comments(text: str) -> str:
    """Blank <!-- ... --> while preserving offsets and line numbers."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("<!--", i):
            end = text.find("-->", i + 4)
            end = n if end == -1 else end + 3
            chunk = text[i:end]
            out.append("".join("\n" if ch == "\n" else " " for ch in chunk))
            i = end
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def mask_marked_placeholders(text: str) -> str:
    """Blank the inside of elements carrying data-placeholder (offsets kept)."""
    out = list(text)
    for match in re.finditer(
        r"<(?P<tag>[a-zA-Z][\w-]*)\b[^>]*\bdata-placeholder\b[^>]*>"
        r".*?</(?P=tag)\s*>",
        text,
        re.DOTALL,
    ):
        for i in range(match.start(), match.end()):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def check_placeholders(root: Path, pages):
    """(x4) no user-visible placeholder content.

    (h) proves that four testimonial blocks exist; it cannot tell a real quote
    from "Имя Фамилия". This check closes that gap: a page that ships
    t.me/USERNAME or a placeholder testimonial is not shippable, however
    correct its structure is. HTML comments are blanked first, so a dev note
    that mentions a placeholder is not a defect.

    Returns (problems, notes). Severity is decided by the caller: the same
    problems are a WARN in dev mode and a FAIL in strict mode, so the debt is
    always visible but only blocks a release.

    Policy (do not weaken without an explicit owner decision):
      * contact handles — t.me/USERNAME, EMAIL@EXAMPLE.COM — are defects on
        every page, including noindex stubs: a dead primary action ships to
        whoever opens the URL;
      * placeholder copy on the public landing page (index.html) is a defect
        even when the block carries data-placeholder="true" — the marker
        explains the intent, it does not make fake social proof shippable;
      * placeholder copy on a noindex stub page is reported as a note: the
        page says in its own markup that it is not published yet.

    An earlier revision of this file downgraded contact handles to notes and
    skipped noindex pages wholesale. Both let a 404 CTA pass the gate; they
    were reverted deliberately. The dev/strict switch below does not weaken
    the rule, it only moves it out of the local exit code.
    """
    if not pages:
        return ["no HTML files found under the project root"], []
    problems = []
    notes = []
    for page in pages:
        rel = _rel(page, root)
        text = strip_html_comments(page.read_text(encoding="utf-8",
                                                  errors="replace"))
        is_noindex_stub = bool(re.search(
            r'<meta[^>]+name=["\']robots["\'][^>]*noindex', text, re.IGNORECASE))
        visible = mask_marked_placeholders(text)
        for name, pattern in PLACEHOLDER_PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                where = f"{rel}:{line}: {name} ({match.group(0)!r})"
                marked = visible[match.start()] != text[match.start()]
                is_contact = name in CONTACT_KINDS
                if not is_contact and is_noindex_stub:
                    notes.append(f"{where} — noindex stub, not published")
                elif marked:
                    problems.append(
                        f"{where} — marked data-placeholder=\"true\"; still a "
                        f"placeholder on a published page"
                    )
                else:
                    problems.append(f"{where} — replace before launch")

    return problems, notes


def summarise_placeholders(problems, notes):
    """One-line breakdown by kind for the WARN/FAIL headline."""
    counts = {}
    for entry in problems:
        kind = entry.split(": ", 1)[-1].split(" (", 1)[0]
        counts[kind] = counts.get(kind, 0) + 1
    parts = [f"{count} {kind}" for kind, count in sorted(counts.items(),
                                                        key=lambda kv: -kv[1])]
    head = f"{len(problems)} placeholder site(s)"
    if parts:
        head += ": " + ", ".join(parts)
    if notes:
        head += f"; {len(notes)} note(s) on noindex stubs"
    return head


def check_page_chrome(root: Path, pages, docs):
    """(x3) nav semantics, motion bundle, morph toggle, header CTA, hero head."""
    if not pages:
        return False, ["no HTML files found under the project root "
                       "(site not built yet)"]
    problems = []
    for page in pages:
        rel = _rel(page, root)
        doc = docs[page]

        scripts = [(node.attrs.get("src") or "").strip().lower()
                   for node in elements(doc) if node.tag == "script"]
        if not any(source.endswith("assets/js/motion.js") for source in scripts):
            problems.append(
                f"{rel}: does not load assets/js/motion.js — the page would "
                f"render without the motion layer"
            )

        navs = [node for node in elements(doc)
                if node.tag == "nav" and node.has_class("nav")]
        if not navs:
            problems.append(f"{rel}: no <nav class=\"nav\"> found")
        for nav in navs:
            if not (nav.attrs.get("aria-label") or "").strip():
                problems.append(
                    f"{rel}:{nav.line}: <nav class=\"nav\"> has no aria-label"
                )

        ids = {(node.attrs.get("id") or "").strip() for node in elements(doc)}
        for node in elements(doc):
            if "data-morph-toggle" not in node.attrs:
                continue
            for required in ("aria-expanded", "aria-controls"):
                if required not in node.attrs:
                    problems.append(
                        f"{rel}:{node.line}: morph navigation toggle has no "
                        f"{required}"
                    )
            controls = (node.attrs.get("aria-controls") or "").strip()
            if controls and controls not in ids:
                problems.append(
                    f"{rel}:{node.line}: morph toggle aria-controls={controls!r} "
                    f"matches no id on the page"
                )

        if not any(node.has_class("header-cta") for node in elements(doc)):
            problems.append(
                f"{rel}: no element with class \"header-cta\" found"
            )

        if not any(node.tag in ("h1",) or node.has_class("hero__title")
                   for node in elements(doc)):
            problems.append(f"{rel}: no <h1> or .hero__title heading found")

    if problems:
        return False, problems
    return True, [
        f"{len(pages)} page(s): nav aria-label, motion.js bundle, morph toggle "
        f"aria contract, header CTA and hero heading present"
    ]


# ---------------------------------------------------------------------------
# v4.1 checks (n1-n5)
# ---------------------------------------------------------------------------


# An <img> is a "cover" when it sits inside .case-card*, .case-hero, a *cover*
# wrapper, or the hero portrait figure. Those images are above the fold or
# large: a missing width/height there is a visible layout shift.
COVER_TOKEN_RE = re.compile(r"(^|[-_])cover($|[-_])|^case-card|^case-hero", re.I)


def _cover_context(node):
    current = node
    while current is not None and current.tag != "#document":
        for token in current.classes:
            if token == "hero__portrait" or COVER_TOKEN_RE.search(token):
                return current
        current = current.parent
    return None


def _positive_int(raw):
    raw = (raw or "").strip()
    return bool(re.fullmatch(r"\d+", raw)) and int(raw) > 0


def check_cover_image_dimensions(root, pages, docs):
    """(n1) every cover <img> declares width and height (CLS guard)."""
    problems = []
    notes = []
    checked = 0
    for page in pages:
        rel = _rel(page, root)
        for node in elements(docs[page]):
            if node.tag != "img":
                continue
            unusable = [attr for attr in ("width", "height")
                        if not _positive_int(node.attrs.get(attr))]
            src = (node.attrs.get("src") or "").strip() or "(no src)"
            if not unusable:
                if _cover_context(node) is not None:
                    checked += 1
                continue
            if _cover_context(node) is not None:
                problems.append(
                    f"{rel}:{node.line}: cover <img> {src} has no usable "
                    f"{' / '.join(unusable)} — the browser reserves no box, so "
                    f"the page shifts while the image loads (CLS)"
                )
            else:
                notes.append(
                    f"{rel}:{node.line}: <img> {src} without "
                    f"{' / '.join(unusable)} (not a cover; CLS note only)"
                )

    if problems:
        return False, problems, notes
    return True, ([f"{checked} cover image(s) declare numeric width and height"],
                  notes)


# CSS tap-target heuristic --------------------------------------------------

TAP_TARGET_SELECTORS = (".btn", ".header-cta", ".sticky-cta .btn")


def _norm_selector(selector):
    return " ".join(selector.replace(">", " ").replace("+", " ").split())


def _is_tap_selector(norm):
    if norm in TAP_TARGET_SELECTORS:
        return True
    return norm.endswith(" .btn") or norm.endswith(" .header-cta")


def _px_value(raw):
    raw = re.sub(r"\s*!important\s*$", "", raw.strip(), flags=re.I).strip()
    match = re.fullmatch(r"(\d+(?:\.\d+)?)px", raw, re.I)
    if match:
        return float(match.group(1))
    match = re.fullmatch(r"(\d+(?:\.\d+)?)rem", raw, re.I)
    if match:
        return float(match.group(1)) * 16.0
    return None


def _walk_css(text):
    """Yield (selector_list, declaration_body) for style rules, at-rules
    unwrapped. Never raises on malformed CSS: it just stops at EOF."""
    index = 0
    length = len(text)
    while index < length:
        if text[index] in " \t\r\n;":
            index += 1
            continue
        opening = text.find("{", index)
        if opening == -1:
            return
        prelude = text[index:opening].strip()
        depth = 1
        cursor = opening + 1
        while cursor < length and depth:
            char = text[cursor]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            cursor += 1
        body = text[opening + 1:cursor - 1]
        if prelude.startswith("@"):
            if re.match(r"@(media|supports|layer|container)\b", prelude, re.I):
                yield from _walk_css(body)
        elif prelude:
            yield prelude, body
        index = cursor


def iter_css_rules(text):
    cleaned = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), text,
                     flags=re.S)
    yield from _walk_css(cleaned)


def _declarations(body):
    for chunk in body.split(";"):
        if ":" not in chunk:
            continue
        prop, value = chunk.split(":", 1)
        yield prop.strip().lower(), value.strip()


def check_tap_targets(root, css_files):
    """(n2) CTA controls declare a >= 44px minimum height. WARN-only."""
    warnings = []
    checked = 0
    base_found = set()
    for css in css_files:
        rel = _rel(css, root)
        try:
            text = css.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # noqa: BLE001
            warnings.append(f"{rel}: cannot read ({exc})")
            continue
        for prelude, body in iter_css_rules(text):
            declarations = [(prop, value) for prop, value in _declarations(body)
                            if prop in ("min-height", "min-block-size")]
            if not declarations:
                continue
            for selector in prelude.split(","):
                norm = _norm_selector(selector)
                if not norm or not _is_tap_selector(norm):
                    continue
                if norm in TAP_TARGET_SELECTORS:
                    base_found.add(norm)
                for prop, value in declarations:
                    checked += 1
                    pixels = _px_value(value)
                    if pixels is None:
                        warnings.append(
                            f"{rel}: {norm} {{ {prop}: {value} }} — not a "
                            f"px/rem length, 44px target unverified"
                        )
                    elif pixels < MIN_TAP_TARGET_PX:
                        warnings.append(
                            f"{rel}: {norm} {{ {prop}: {value} }} = "
                            f"{pixels:g}px < {MIN_TAP_TARGET_PX}px tap target"
                        )
    for wanted in TAP_TARGET_SELECTORS:
        if wanted not in base_found:
            warnings.append(
                f"no min-height rule found for {wanted} — the tap target "
                f"cannot be verified statically"
            )

    seen = set()
    unique = []
    for warning in warnings:
        if warning not in seen:
            seen.add(warning)
            unique.append(warning)
    if unique:
        return True, [], unique
    return True, [f"{checked} CTA min-height declaration(s) checked, every "
                  f"one >= {MIN_TAP_TARGET_PX}px"], []


def check_home_section_count(root, docs):
    """(n3) index.html has exactly five <section> blocks, in v4 order."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]

    main = next((node for node in elements(doc) if node.tag == "main"), None)
    scope = list(main.iter()) if main is not None else elements(doc)
    sections = [node for node in scope if node.tag == "section"]

    found = [((node.attrs.get("id") or "").strip(), node.line)
             for node in sections]
    problems = []
    expected = len(HOME_SECTIONS)

    if len(sections) != expected:
        problems.append(
            f"index.html: {len(sections)} <section> block(s) found, v4 has "
            f"exactly {expected} ("
            + " -> ".join(name for name, _ in HOME_SECTIONS) + ")"
        )

    if len(sections) == expected:
        for position, (name, accepted) in enumerate(HOME_SECTIONS):
            ident, line = found[position]
            if ident not in accepted:
                problems.append(
                    f"index.html:{line}: section #{position + 1} has id "
                    f"{ident or '(no id)'!r}; expected \"{name}\" "
                    f"({' or '.join(sorted(accepted))})"
                )
    elif found:
        problems.append("index.html: section order is " + " -> ".join(
            f"#{ident or '?'} ({line})" for ident, line in found))

    if problems:
        return False, problems
    return True, ["exactly 5 sections in order: " + " -> ".join(
        f"#{ident} ({line})" for ident, line in found)]


AVATAR_CLASS = "testimonial__avatar"


def _avatar_nodes(item):
    found = []
    for node in item.iter():
        for token in node.classes:
            if token == AVATAR_CLASS or token.startswith(AVATAR_CLASS + "--"):
                found.append(node)
                break
    return found


def check_testimonial_avatars(root, docs):
    """(n4) every .testimonial carries a .testimonial__avatar element."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    items = _testimonials(doc)
    if not items:
        return False, ["index.html: no .testimonial elements found — see (h)"]

    problems = []
    warnings = []
    for number, item in enumerate(items, 1):
        avatars = _avatar_nodes(item)
        if not avatars:
            problems.append(
                f"index.html:{item.line}: .testimonial #{number} has no ."
                f"{AVATAR_CLASS} — the person block falls back to plain text "
                f"and the 56px disc in components.css never renders"
            )
            continue
        for avatar in avatars:
            if avatar.tag == "img" and "alt" not in avatar.attrs:
                warnings.append(
                    f"index.html:{avatar.line}: .{AVATAR_CLASS} <img> has no "
                    f"alt attribute — add alt=\"\" for a decorative disc"
                )

    if problems:
        return False, problems + warnings
    return True, [f"{len(items)} .testimonial element(s), each with a ."
                  f"{AVATAR_CLASS}"], warnings


def check_case_metrics_and_portrait(root, docs):
    """(n5) case-card metrics and the portrait srcset files exist.

    Cross-checks (g) and (e) on purpose: it fails on the same defects but
    reports them as a single "the numbers and the portrait files are real"
    unit, which is what a release review reads.
    """
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    problems = []

    cards = _case_cards(doc)
    if not cards:
        problems.append("index.html: no .case-card elements found")
    for number, card in enumerate(cards, 1):
        metrics = _metric_nodes(card)
        if len(metrics) < MIN_METRICS_PER_CARD:
            problems.append(
                f"index.html:{card.line}: .case-card #{number} has "
                f"{len(metrics)} .metric element(s); at least "
                f"{MIN_METRICS_PER_CARD} required"
            )
        for metric in metrics:
            if not metric.inner_text().strip():
                problems.append(
                    f"index.html:{metric.line}: .metric is empty — the number "
                    f"is missing"
                )

    files = []
    hero = _hero_node(doc)
    if hero is None:
        problems.append("index.html: no hero <section> found")
    else:
        references = []
        for node in hero.iter():
            value = (node.attrs.get("srcset") or "").strip()
            if value:
                for url in srcset_urls(value):
                    references.append((url, node.line))
        images = [node for node in hero.iter() if node.tag == "img"]
        if not any((img.attrs.get("srcset") or "").strip() for img in images) \
                and not any(node.tag == "source" for node in hero.iter()):
            references = []
        for image in images:
            src = (image.attrs.get("src") or "").strip()
            if src:
                references.append((src, image.line))
        if not references:
            problems.append(
                f"index.html:{hero.line}: hero portrait references no local "
                f"file — nothing to verify"
            )
        for url, line in references:
            if url.lower().startswith(("data:", "http://", "https://", "//")):
                continue
            target = (index.parent / unquote(url)).resolve()
            shown = _rel(target, root)
            if not target.is_file():
                problems.append(
                    f"index.html:{line}: portrait file \"{url}\" not found "
                    f"(resolved to {shown})"
                )
            elif target.stat().st_size == 0:
                problems.append(f"index.html:{line}: portrait file {shown} is "
                                f"empty (0 bytes)")
            else:
                files.append(shown)

    if problems:
        return False, problems
    unique_files = sorted(set(files))
    return True, [
        f"{len(cards)} .case-card with >= {MIN_METRICS_PER_CARD} non-empty "
        f".metric; {len(unique_files)} portrait file(s) exist: "
        + ", ".join(unique_files)
    ]


# ---------------------------------------------------------------------------
# v5 CSS helpers — context-aware rule walker
# ---------------------------------------------------------------------------
# iter_css_rules() above deliberately unwraps @media, which is right for
# "does a rule exist anywhere" questions but wrong for the v5 checks: the
# reduced-motion reset (`animation: none`) would be mistaken for the real
# footer animation. These helpers keep the @media prelude so a rule can be
# attributed to its context.

AT_RULE_RE = re.compile(r"@(media|supports|layer|container|document|scope)\b",
                        re.IGNORECASE)
REDUCED_MOTION_RE = re.compile(r"prefers-reduced-motion\s*:\s*reduce",
                               re.IGNORECASE)


def _match_brace(text, open_index):
    depth = 0
    for index in range(open_index, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _collect_rules(text, contexts, base_offset, out):
    """Fill `out` with (contexts, prelude, body, char_index)."""
    index = 0
    length = len(text)
    while index < length:
        if text[index] in " \t\r\n;":
            index += 1
            continue
        opening = text.find("{", index)
        if opening == -1:
            return
        prelude = text[index:opening].strip()
        close = _match_brace(text, opening)
        if close == -1:
            return
        body = text[opening + 1:close]
        if prelude.startswith("@"):
            if AT_RULE_RE.match(prelude):
                _collect_rules(body, contexts + (prelude,),
                               base_offset + opening + 1, out)
        elif prelude:
            out.append((contexts, prelude, body, base_offset + index))
        index = close + 1


def css_rules_with_context(text):
    """[(contexts, prelude, body, index)] with comments blanked out."""
    masked = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), text,
                    flags=re.S)
    rules = []
    _collect_rules(masked, (), 0, rules)
    return rules, masked


def _selector_parts(prelude):
    return [part.strip() for part in prelude.split(",") if part.strip()]


def _selector_hits(selector, tokens):
    """True when the selector names one of the tokens as a whole word/class."""
    for token in tokens:
        pattern = r"(?<![\w-])" + re.escape(token) + r"(?![\w-])"
        if re.search(pattern, selector):
            return True
    return False


def load_css_vars(root, css_files=None):
    """--name -> raw value. tokens.css first, then any other stylesheet."""
    variables = {}
    candidates = []
    tokens_path = root / "assets" / "css" / "tokens.css"
    if tokens_path.is_file():
        candidates.append(tokens_path)
    candidates += [path for path in (css_files or []) if path not in candidates]
    for source in candidates:
        try:
            text = source.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in re.finditer(r"(--[\w-]+)\s*:\s*([^;{}]+);", text):
            variables.setdefault(match.group(1), match.group(2).strip())
    return variables


def expand_vars(value, variables, depth=0):
    """Resolve var(--x[, fallback]) so a duration behind a token is readable."""
    if depth > 4 or "var(" not in value:
        return value

    def replace(match):
        name = match.group(1)
        fallback = match.group(2)
        raw = variables.get(name)
        if raw is None:
            raw = fallback if fallback is not None else ""
        return raw

    pattern = r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)"
    expanded = re.sub(pattern, replace, value)
    if expanded == value:
        return value
    return expand_vars(expanded, variables, depth + 1)


def _animation_durations(value):
    seconds = []
    for number, unit in TIME_RE.findall(value):
        try:
            amount = float(number)
        except ValueError:
            continue
        seconds.append(amount / 1000.0 if unit.lower() == "ms" else amount)
    return seconds


def _animation_names(value):
    """Identifiers left after removing times, numbers, keywords and easings."""
    if value.strip().lower() in ("none", "initial", "inherit", "unset"):
        return []
    cleaned = TIME_RE.sub(" ", value)
    cleaned = re.sub(r"(?:steps|linear|cubic-bezier)\([^)]*\)", " ", cleaned)
    names = []
    for chunk in re.split(r"[\s,]+", cleaned):
        token = chunk.strip()
        if not token or token.lower() in ANIM_KEYWORDS:
            continue
        if re.fullmatch(r"-?\d*\.?\d+", token):
            continue
        if token.lower().startswith("var("):
            continue        # a name behind a token cannot be verified statically
        names.append(token)
    return names


def _is_glow_rule(body):
    """A rule paints a glow when it sets a gradient/blur/box-shadow painted layer."""
    hits = []
    for prop, value in _declarations(body):
        if prop not in GLOW_STRONG_PROPS:
            continue
        if prop == "box-shadow" or GLOW_VALUE_RE.search(value):
            flat = " ".join(value.split())
            hits.append(f"{prop}: {flat[:64]}")
    return hits


# ---------------------------------------------------------------------------
# (p1)-(p5) v5 checks
# ---------------------------------------------------------------------------


def check_hero_bg(root, docs):
    """(p1) hero has a .hero__bg layer and a <picture> loaded fetchpriority=high."""
    index = root / "index.html"
    if index not in docs:
        return False, ["index.html not found in the project root"]
    doc = docs[index]
    hero = _hero_node(doc)
    if hero is None:
        return False, ["index.html: no <section> found — cannot locate the hero"]

    problems = []
    bg_nodes = [node for node in hero.iter() if node.has_class(HERO_BG_CLASS)]
    if not bg_nodes:
        problems.append(
            f"index.html:{hero.line}: hero has no .{HERO_BG_CLASS} layer — v5 "
            f"puts a screen-filling copy of the portrait behind the hero"
        )

    pictures = [node for node in hero.iter() if node.tag == "picture"]
    if not pictures:
        problems.append(
            f"index.html:{hero.line}: hero has no <picture> — cannot mark the "
            f"portrait as fetchpriority=high"
        )

    high_inside = []
    high_outside = []
    for picture in pictures:
        members = [node for node in picture.iter()
                   if (node.attrs.get("fetchpriority") or "").strip().lower()
                   == "high"]
        if members:
            high_inside.append((picture, members[0]))
    if pictures:
        inside_ids = {id(node) for _picture, node in high_inside}
        for node in hero.iter():
            if (node.attrs.get("fetchpriority") or "").strip().lower() == "high" \
                    and id(node) not in inside_ids:
                high_outside.append(node)

    if pictures and not high_inside:
        line = pictures[0].line
        problems.append(
            f"index.html:{line}: hero <picture> carries no fetchpriority=\"high\" "
            f"— the LCP portrait must be hinted, otherwise the browser "
            f"discovers it late"
        )
    if high_outside and not high_inside:
        node = high_outside[0]
        problems.append(
            f"index.html:{node.line}: fetchpriority=\"high\" sits on a <{node.tag}> "
            f"outside the hero <picture>; the hint has to be on the portrait "
            f"itself"
        )

    if problems:
        return False, problems
    picture, node = high_inside[0]
    details = [
        f"index.html:{bg_nodes[0].line}: .{HERO_BG_CLASS} layer present "
        f"({len(bg_nodes)} element(s))",
        f"index.html:{picture.line}: hero <picture> with "
        f"fetchpriority=\"high\" on <{node.tag}> (line {node.line})",
    ]
    return True, details


def check_hero_bg_assets(root, docs):
    """(p2) the two 96px background copies exist and stay inside the 8 KB budget."""
    problems = []
    details = []
    for rel, limit in HERO_BG_ASSETS:
        path = (root / rel).resolve()
        if not path.is_file():
            problems.append(
                f"{rel}: missing — v5 ships a tiny background copy of the "
                f"portrait for both formats (<= {limit // 1024} KB each)"
            )
            continue
        size = path.stat().st_size
        details.append(
            f"{rel}: {size} B = {size / 1024:.1f} KB (limit {limit // 1024} KB)"
        )
        if size > limit:
            problems.append(
                f"{rel}: {size} B = {size / 1024:.1f} KB > {limit // 1024} KB "
                f"budget — the blur layer is meant to stay nearly free"
            )
    if problems:
        return False, problems
    details.insert(0, f"{len(HERO_BG_ASSETS)} background asset(s) within budget")
    return True, details


def _normalise_selector(selector):
    """Selector text as a comparison key (`:before` -> `::before`, flat space)."""
    flat = " ".join(selector.split())
    return re.sub(r"(?<!:):(before|after)\b", r"::\1", flat)


def check_footer_slow_animation(root, css_files):
    """(p3) the footer shimmer animates at >= 20 s — no fast flicker anywhere.

    Durations are resolved with a minimal cascade model: a responsive override
    that only swaps `animation-name` (`.site-footer::before { animation-name:
    footer-breathe-green-sm }` inside a media query) inherits the duration the
    base rule already set, exactly like the browser. Treating such an override
    as "0s" would fail a correct implementation.
    """
    if not css_files:
        return False, ["no CSS files found under the project root"]

    variables = load_css_vars(root, css_files)
    keyframes = set()
    entries = []
    problems = []

    for path in css_files:
        rel = _rel(path, root)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:  # noqa: BLE001
            problems.append(f"{rel}: cannot read ({exc})")
            continue
        rules, masked = css_rules_with_context(text)
        keyframes.update(match.group(1)
                         for match in re.finditer(r"@keyframes\s+([\w-]+)",
                                                  masked))
        for contexts, prelude, body, position in rules:
            if any(REDUCED_MOTION_RE.search(context) for context in contexts):
                continue        # the reset is not the animation
            selectors = [selector for selector in _selector_parts(prelude)
                         if _selector_hits(selector, FOOTER_ANIM_SELECTORS)]
            if not selectors:
                continue
            declarations = list(_declarations(body))
            names, durations, raw = [], [], []
            for prop, value in declarations:
                expanded = expand_vars(value, variables)
                if prop == "animation":
                    if expanded.strip().lower() in ("none", "initial", "unset",
                                                    "inherit"):
                        continue
                    names += _animation_names(expanded)
                    durations += _animation_durations(expanded)
                    raw.append("animation: " + " ".join(value.split()))
                elif prop == "animation-name":
                    names += _animation_names(expanded)
                    raw.append("animation-name: " + " ".join(value.split()))
                elif prop == "animation-duration":
                    durations += _animation_durations(expanded)
                    raw.append("animation-duration: " + " ".join(value.split()))
            if not names and not durations:
                continue
            line = _line_of(masked, position)
            for selector in selectors:
                entries.append({
                    "rel": rel, "line": line, "selector": selector,
                    "names": list(names), "durations": list(durations),
                    "raw": "; ".join(raw), "media": bool(contexts),
                    "leftover_var": "var(" in " ".join(raw),
                })

    if not entries:
        return False, [
            "no animation is declared for .site-footer or .footer-glow in any "
            "CSS file — v5 needs the slow footer shimmer (>= "
            f"{FOOTER_MIN_ANIMATION_S:g}s)"
        ]

    # Donors: rules that carry the duration for a given selector. A non-media
    # rule wins over a media query, because that is the one the base cascade
    # reads from at every breakpoint.
    donors = {}
    for entry in entries:
        if not entry["durations"]:
            continue
        key = _normalise_selector(entry["selector"])
        current = donors.get(key)
        if current is None or (current["media"] and not entry["media"]):
            donors[key] = entry

    details = []
    for entry in entries:
        where = (f"{entry['rel']}:{entry['line']}: {entry['selector']} → "
                 f"{entry['raw']}")
        name_text = ", ".join(entry["names"]) or "(no name parsed)"
        if not entry["durations"]:
            donor = donors.get(_normalise_selector(entry["selector"]))
            if donor is not None:
                entry["durations"] = donor["durations"]
                where += (f"; duration {donor['durations'][0]:g}s inherited "
                          f"from {donor['rel']}:{donor['line']}")
            elif entry["leftover_var"]:
                problems.append(
                    f"{where} — duration hides behind a var() that does not "
                    f"resolve to a time; the >= "
                    f"{FOOTER_MIN_ANIMATION_S:g}s floor cannot be verified"
                )
                continue
            else:
                problems.append(
                    f"{where} — animation '{name_text}' declares no duration "
                    f"and no base rule for this selector sets one (defaults to "
                    f"0s, i.e. a jump cut)"
                )
                continue
        slowest = max(entry["durations"])
        fastest = min(entry["durations"])
        if fastest < FOOTER_MIN_ANIMATION_S:
            problems.append(
                f"{where} — footer animation '{name_text}' runs at "
                f"{fastest:g}s < {FOOTER_MIN_ANIMATION_S:g}s: a fast loop "
                f"reads as flicker, which is exactly what v5 forbids"
            )
        else:
            details.append(
                f"{where} — {fastest:g}s..{slowest:g}s "
                f"(>= {FOOTER_MIN_ANIMATION_S:g}s)"
            )
        for name in entry["names"]:
            if name not in keyframes:
                problems.append(
                    f"{where} — animation name '{name}' has no @keyframes "
                    f"definition in any CSS file"
                )

    if problems:
        return False, problems
    details.insert(0, f"{len(entries)} footer animation declaration(s) checked")
    return True, details


def _animation_off(declarations):
    """Evidence that a declaration block switches animation off."""
    for prop, value in declarations:
        lowered = value.strip().lower()
        if prop == "animation" and lowered.startswith("none"):
            return f"animation: {value.strip()}"
        if prop == "animation-name" and lowered == "none":
            return f"animation-name: {value.strip()}"
        if prop == "animation-duration":
            seconds = _animation_durations(lowered)
            if seconds and max(seconds) <= 0.01:
                return f"animation-duration: {value.strip()}"
    return None


def check_footer_reduced_motion(root, css_files):
    """(p4) prefers-reduced-motion: reduce kills the footer animation."""
    if not css_files:
        return False, ["no CSS files found under the project root"]

    reduced_rules = []
    for path in css_files:
        rel = _rel(path, root)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rules, masked = css_rules_with_context(text)
        for contexts, prelude, body, position in rules:
            if not any(REDUCED_MOTION_RE.search(context) for context in contexts):
                continue
            reduced_rules.append({
                "rel": rel, "line": _line_of(masked, position),
                "selectors": _selector_parts(prelude),
                "declarations": list(_declarations(body)),
            })

    if not reduced_rules:
        return False, [
            "no @media (prefers-reduced-motion: reduce) block in any CSS file — "
            "the v5 background animation would ignore the OS setting"
        ]

    explicit = []
    universal = []
    for rule in reduced_rules:
        evidence = _animation_off(rule["declarations"])
        if not evidence:
            continue
        for selector in rule["selectors"]:
            if _selector_hits(selector, FOOTER_ANIM_SELECTORS):
                explicit.append((rule, selector, evidence))
            elif re.fullmatch(r"\s*\*(\s*::?(?:before|after))?\s*", selector):
                universal.append((rule, selector, evidence))

    if explicit:
        rule, selector, evidence = explicit[0]
        return True, [
            f"{rule['rel']}:{rule['line']}: {selector} {{ {evidence} }} inside "
            f"@media (prefers-reduced-motion: reduce) — the footer animation is "
            f"switched off explicitly"
        ]
    if universal:
        rule, selector, evidence = universal[0]
        return True, [
            f"{rule['rel']}:{rule['line']}: universal reset {selector!r} "
            f"{{ {evidence} }} inside @media (prefers-reduced-motion: reduce) — "
            f"the footer animation is neutralised through the global reset "
            f"(no footer-specific rule)"
        ]
    return False, [
        "the @media (prefers-reduced-motion: reduce) block "
        f"({reduced_rules[0]['rel']}:{reduced_rules[0]['line']}) neutralises "
        "other selectors but never reaches .site-footer / .footer-glow — the "
        "v5 shimmer would keep looping for a reduced-motion user"
    ]


def check_section_glows(root, css_files):
    """(p5) glows on >= 3 sections and a body::before wash behind the page."""
    if not css_files:
        return False, ["no CSS files found under the project root"]

    found = {}
    body_glow = []
    scanned = 0

    for path in css_files:
        rel = _rel(path, root)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rules, masked = css_rules_with_context(text)
        for _contexts, prelude, body, position in rules:
            glow = _is_glow_rule(body)
            if not glow:
                continue
            scanned += 1
            line = _line_of(masked, position)
            for selector in _selector_parts(prelude):
                is_pseudo = bool(re.search(r"::?(?:before|after)", selector))
                for name, aliases in GLOW_SECTION_TARGETS:
                    if not _selector_hits(selector, (name,) + aliases):
                        continue
                    if not (is_pseudo or "glow" in selector.lower()):
                        continue
                    found.setdefault(name, f"{rel}:{line}: {selector} → {glow[0]}")
                if _selector_hits(selector, BODY_GLOW_TOKENS) and is_pseudo:
                    body_glow.append(f"{rel}:{line}: {selector} → {glow[0]}")

    problems = []
    details = []
    for name, _aliases in GLOW_SECTION_TARGETS:
        if name in found:
            details.append(f"{name}: {found[name]}")
    missing = [name for name, _aliases in GLOW_SECTION_TARGETS if name not in found]
    if len(found) < MIN_GLOW_SECTIONS:
        problems.append(
            f"only {len(found)} of {len(GLOW_SECTION_TARGETS)} sections carry a "
            f"glow (need >= {MIN_GLOW_SECTIONS}); nothing found for: "
            + (", ".join(missing) if missing else "-")
        )
    if not body_glow:
        problems.append(
            "no body::before glow layer — v5 lights the whole page with one "
            "background wash behind the content"
        )
    else:
        details.append(f"body::before: {body_glow[0]}")

    if problems:
        return False, problems
    details.insert(0, f"{len(found)} section glow(s) + body::before "
                      f"({scanned} glow rule(s) scanned)")
    return True, details


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


class CheckResult:
    """One gate line: PASS / WARN (soft, does not fail) / FAIL."""

    def __init__(self, name, passed, details, warnings=None, status=None,
                 release_blockers=0):
        self.name = name
        self.passed = bool(passed)
        self.details = list(details or [])
        self.warnings = list(warnings or [])
        self.release_blockers = int(release_blockers)
        if status is None:
            status = "PASS" if self.passed else "FAIL"
        self.status = status


def run_check(name, func):
    """Run one check. A crash is always a FAIL — never a traceback."""
    try:
        outcome = func()
    except Exception as exc:  # noqa: BLE001 - a QA gate must never traceback
        return CheckResult(name, False,
                           [f"check crashed: {type(exc).__name__}: {exc}"],
                           release_blockers=1)
    warnings = []
    if isinstance(outcome, tuple) and len(outcome) == 3:
        passed, details, warnings = outcome
    else:
        passed, details = outcome
    warnings = list(warnings or [])
    if passed and warnings:
        return CheckResult(name, True, details, warnings, status="WARN")
    return CheckResult(name, passed, list(details), warnings,
                       release_blockers=0 if passed else max(1, len(details)))


def placeholder_result(name, root, pages, strict):
    """(x4) dev = WARN with the full list, strict = FAIL and exit 1."""
    try:
        problems, notes = check_placeholders(root, pages)
    except Exception as exc:  # noqa: BLE001
        return CheckResult(name, False,
                           [f"check crashed: {type(exc).__name__}: {exc}"],
                           release_blockers=1)
    if not problems:
        return CheckResult(name, True,
                           [f"{len(pages)} page(s): no placeholder contacts, "
                            f"names or testimonial copy"] + notes)

    headline = summarise_placeholders(problems, notes)
    if strict:
        details = problems + notes + [
            f"strict mode: {headline} — release blocked until real data lands"
        ]
        return CheckResult(name, False, details,
                           release_blockers=len(problems))
    details = problems + notes + [
        f"dev mode: {headline}; WARN only, exit code stays 0 — run with "
        f"--strict / PORTFOLIO_STRICT=1 to make this a release blocker"
    ]
    return CheckResult(name, True, details, status="WARN",
                       release_blockers=len(problems))


def resolve_mode(strict_flag, environ):
    """strict when --strict is passed or PORTFOLIO_STRICT is truthy."""
    if strict_flag:
        return True, "--strict"
    value = (environ.get(STRICT_ENV) or "").strip().lower()
    if value in TRUTHY:
        return True, f"{STRICT_ENV}={environ.get(STRICT_ENV)}"
    return False, "default"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Static QA checks for the portfolio site (v5).")
    parser.add_argument("--root", default=str(ROOT),
                        help="project root (default: auto-detect)")
    parser.add_argument("--strict", action="store_true",
                        help="release mode: (x4) placeholder content fails the "
                             "gate instead of warning")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: project root does not exist: {root}", file=sys.stderr)
        return 1

    strict, mode_source = resolve_mode(args.strict, os.environ)

    pages = discover_html(root)
    js_files = discover_js(root)
    css_files = discover_css(root)
    docs = {}
    for page in pages:
        try:
            docs[page] = parse_page(page)
        except Exception as exc:  # noqa: BLE001
            print(f"error: cannot parse {_rel(page, root)}: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    print("=" * 74)
    print(" QA CHECK - portfolio static site, v5 (green accent, full-bleed portrait)")
    print(f" root: {root}")
    print(f" pages: {len(pages)} | js: {len(js_files)} | css: {len(css_files)}")
    print(f" mode: {'STRICT (release)' if strict else 'dev'} via {mode_source}"
          + ("" if strict else " — pass --strict for the release gate"))
    print("=" * 74)
    print()

    results = []
    results.append(run_check("(a) required files exist",
                             lambda: check_required_files(root)))
    results.append(run_check("(b) anchor targets exist",
                             lambda: check_anchors(root, docs)))
    results.append(run_check("(c) five home sections in order",
                             lambda: check_sections(root, docs)))
    results.append(run_check("(d) hero <picture> with srcset + alt",
                             lambda: check_hero_picture(root, docs)))
    results.append(run_check("(e) srcset assets exist and fit 400 KB",
                             lambda: check_srcset_assets(root, pages, docs)))
    results.append(run_check("(f) no theme switch (HTML/JS/CSS)",
                             lambda: check_no_theme_switch(root, pages, js_files,
                                                          css_files, docs)))
    results.append(run_check("(g) case cards with >= 2 metrics",
                             lambda: check_case_cards(root, docs)))
    results.append(run_check("(h) >= 4 testimonials with name + role",
                             lambda: check_testimonials(root, docs)))
    results.append(run_check("(i) no forbidden JS constructs",
                             lambda: check_js(root, js_files)))
    results.append(run_check("(j) local @font-face font files",
                             lambda: check_local_fonts(root, css_files)))
    results.append(run_check("(k) i18n keys for v4 blocks",
                             lambda: check_i18n_keys(root)))
    results.append(run_check("(x1) palette tokens in tokens.css",
                             lambda: check_palette_css(root, css_files, docs,
                                                       pages)))
    results.append(run_check("(x2) no external URLs in CSS (offline)",
                             lambda: check_offline_css(root, css_files)))
    results.append(run_check("(x3) page chrome (nav/motion/morph/CTA)",
                             lambda: check_page_chrome(root, pages, docs)))
    results.append(placeholder_result("(x4) no placeholder content", root,
                                      pages, strict))
    results.append(run_check("(n1) cover <img> width/height (CLS)",
                             lambda: check_cover_image_dimensions(root, pages,
                                                                  docs)))
    results.append(run_check("(n2) CTA tap target >= 44px (CSS heuristic)",
                             lambda: check_tap_targets(root, css_files)))
    results.append(run_check("(n3) exactly 5 home sections, v4 order",
                             lambda: check_home_section_count(root, docs)))
    results.append(run_check("(n4) .testimonial__avatar in every testimonial",
                             lambda: check_testimonial_avatars(root, docs)))
    results.append(run_check("(n5) case metrics + portrait srcset files",
                             lambda: check_case_metrics_and_portrait(root,
                                                                     docs)))
    results.append(run_check("(p1) hero .hero__bg + fetchpriority=high picture",
                             lambda: check_hero_bg(root, docs)))
    results.append(run_check("(p2) portrait-bg-96.webp/.jpg exist, <= 8 KB",
                             lambda: check_hero_bg_assets(root, docs)))
    results.append(run_check("(p3) footer animation >= 20s (no fast flicker)",
                             lambda: check_footer_slow_animation(root,
                                                                css_files)))
    results.append(run_check("(p4) reduced-motion stops the footer animation",
                             lambda: check_footer_reduced_motion(root,
                                                                css_files)))
    results.append(run_check("(p5) section glows (>=3) + body::before wash",
                             lambda: check_section_glows(root, css_files)))

    for result in results:
        print(f"[{result.status}] {result.name}")
        for detail in result.details:
            print(f"       {detail}")
        for warning in result.warnings:
            print(f"   WARN {warning}")
        print()

    warnings = []
    for path in js_files:
        _problems, file_warnings = scan_js(path, root)
        warnings += file_warnings
    if warnings:
        print("WARNINGS (do not fail the gate):")
        for warning in warnings:
            print(f"       {warning}")
        print()

    passed = [r for r in results if r.status == "PASS"]
    warned = [r for r in results if r.status == "WARN"]
    failed = [r for r in results if r.status == "FAIL"]
    print("-" * 74)
    print(f"RESULT: {'PASS' if not failed else 'FAIL'} - {len(passed)} passed, "
          f"{len(warned)} warning(s), {len(failed)} failed "
          f"of {len(results)} checks")
    print("-" * 74)

    blockers = [r for r in results if r.release_blockers]
    if blockers:
        total = sum(r.release_blockers for r in blockers)
        print(f"Релизный гейт: НЕ ПРОЙДЕН (strict) — {total} blocking defect(s) "
              f"in {len(blockers)} check(s):")
        for result in blockers:
            print(f"       - {result.name}: {result.release_blockers}")
    else:
        print("Релизный гейт: ПРОЙДЕН (strict) — ни одного блокирующего дефекта, "
              "заглушек нет")
    print()

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
