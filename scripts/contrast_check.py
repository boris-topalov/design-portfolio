#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contrast_check.py — WCAG contrast gate for the v4 single-theme palette.

Self-contained: Python standard library only (Python 3.8+), no third-party
dependencies. Reads assets/css/tokens.css, resolves ONE effective palette
(the dark amber/teal theme) and checks the contrast pairs that carry text.

    python scripts/contrast_check.py
    python scripts/contrast_check.py --root /path/to/project
    python scripts/contrast_check.py --tokens /path/to/tokens.css

Exit code: 0 when every gating pair meets its threshold, 1 otherwise.

v4 scope
--------
The site has ONE theme: near-black base #05070A, amber accent #C98A3E,
teal secondary #5A9490. There is no theme switch, no light palette. The gate
therefore resolves a single palette instead of two:

    base     -- unconditional :root / html / body / * blocks (constants)
    default  -- :not([data-theme]) fallback, if a stylesheet still has one
    dark     -- [data-theme="dark"] override, folded in when present so a
                leftover attribute block cannot hide a failing colour

A [data-theme="light"] block is NOT measured. It cannot apply any more (the
switch is gone); its presence is reported as a one-line note, and qa_check.py
(f) fails on it, which is where a dead theme belongs.

Pairs and thresholds
--------------------
Gating:
    --text      on --bg        >= 7.0   body copy, AAA
    --muted     on --bg        >= 4.5   secondary copy
    --on-accent on --accent    >= 4.5   ink on an amber fill

Advisory (printed, NOT counted in the exit code):
    --accent    on --bg        >= 4.5   amber as text / hairline accent
    --teal      on --bg        >= 4.5   teal as secondary text accent
    --text      on --surface   >= 4.5   cards / elevated surfaces
    --muted     on --surface   >= 4.5   card meta text

Gating tokens missing from the palette are a FAIL: body copy cannot be measured
without them. Advisory tokens missing are a SKIP, so a decorative rename never
turns the gate red. The teal token is located by value first (#5A9490) and by
candidate name second (--teal, --accent-2, --teal-ink, ...), because the design
system has not frozen that name yet.

Palette identity (advisory)
---------------------------
The three v4 anchor colours are reported against the spec:
--bg #05070A, --accent #C98A3E, teal #5A9490. Drift is printed, never gating:
a designer may legitimately nudge the base a few levels, and a gate that fails
on a hex it cannot prove is inaccessible would be noise. Contrast is the gate;
identity is the report.

Alpha channels are composited over the resolved background; multi-stop values
(gradients) are judged by their worst stop.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS_REL = Path("assets/css/tokens.css")

# v4 spec anchors — reported, not gated.
SPEC_BG = "#05070A"
SPEC_ACCENT = "#C98A3E"
SPEC_TEAL = "#5A9490"

# Gating tokens: without them the text pairs cannot be measured at all.
REQUIRED_TOKENS = (
    "--bg",
    "--text",
    "--muted",
    "--accent",
    "--on-accent",
)

# Names the teal secondary may ship under. The value match wins over the name.
TEAL_CANDIDATES = (
    "--teal",
    "--accent-2",
    "--accent-teal",
    "--teal-ink",
    "--accent-secondary",
    "--secondary",
    "--color-teal",
)

BODY_MIN = 7.0     # AAA normal text — v4 gate for body copy on the page
NORMAL_MIN = 4.5   # WCAG 2.1 SC 1.4.3 — normal text
LARGE_MIN = 3.0    # WCAG 2.1 SC 1.4.11 — large text / UI components

ADVISORY_SKIP_NOTE = "token not defined in this palette (advisory row skipped)"

# ---------------------------------------------------------------------------
# CSS scaffolding
# ---------------------------------------------------------------------------

DARK_RE = re.compile(r'\[\s*data-theme\s*=\s*["\']?dark["\']?\s*\]', re.IGNORECASE)
LIGHT_RE = re.compile(r'\[\s*data-theme\s*=\s*["\']?light["\']?\s*\]', re.IGNORECASE)
NO_ATTR_RE = re.compile(r':not\(\s*\[\s*data-theme\s*\]\s*\)', re.IGNORECASE)
BASE_SELECTOR_RE = re.compile(r"^(?::root|html|body|\*)$", re.IGNORECASE)

RECURSIVE_AT_RULES = (
    "@media", "@supports", "@layer", "@container", "@document", "@scope",
)


def strip_comments(text: str) -> str:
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


def extract_blocks(text: str, offset: int = 0):
    """Yield (selector, body, body_offset) for style rules, recursing at-rules."""
    blocks = []
    i = 0
    n = len(text)
    while i < n:
        brace = text.find("{", i)
        if brace == -1:
            break
        selector = text[i:brace].strip()

        depth = 1
        j = brace + 1
        quote = None
        while j < n and depth:
            ch = text[j]
            if quote:
                if ch == "\\":
                    j += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            j += 1

        body = text[brace + 1:j - 1]
        lowered = selector.lower()
        if any(lowered.startswith(at) for at in RECURSIVE_AT_RULES):
            blocks.extend(extract_blocks(body, offset + brace + 1))
        elif selector and not lowered.startswith("@"):
            blocks.append((selector, body, offset + brace + 1))
        i = j
    return blocks


def declarations(body: str):
    """Yield (name, value, relative_offset) for the custom properties."""
    items = []
    start = 0
    depth = 0
    quote = None
    i = 0
    n = len(body)
    while i < n:
        ch = body[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            items.append((start, body[start:i]))
            start = i + 1
        i += 1
    if body[start:].strip():
        items.append((start, body[start:]))

    result = []
    for rel, raw in items:
        name, sep, value = raw.partition(":")
        if not sep:
            continue
        name = name.strip()
        value = value.strip()
        if name.startswith("--") and value:
            result.append((name, value, rel))
    return result


def selector_contexts(selector: str) -> set:
    """Map one selector list to the palette contexts it applies in."""
    contexts = set()
    for part in selector.split(","):
        part = part.strip()
        if not part:
            continue
        if DARK_RE.search(part):
            contexts.add("dark")
        if LIGHT_RE.search(part):
            contexts.add("light")
        if NO_ATTR_RE.search(part):
            contexts.add("default")
        if BASE_SELECTOR_RE.match(part):
            contexts.add("base")
    return contexts


def collect_tokens(css_text: str):
    """Return {context: {token: (value, line)}} for the stylesheet."""
    text = strip_comments(css_text)
    contexts = {"base": {}, "light": {}, "dark": {}, "default": {}}
    for selector, body, body_offset in extract_blocks(text):
        targets = selector_contexts(selector)
        if not targets:
            continue
        for name, value, rel in declarations(body):
            line = text.count("\n", 0, body_offset + rel) + 1
            for target in targets:
                contexts[target][name] = (value, line)
    return contexts


def effective_palette(contexts):
    """Fold every context that can still apply into the single v4 palette."""
    palette = dict(contexts["base"])
    palette.update(contexts["default"])
    palette.update(contexts["dark"])
    return palette


# ---------------------------------------------------------------------------
# Colour parsing
# ---------------------------------------------------------------------------

HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})(?![0-9a-fA-F])")
FUNC_RE = re.compile(r"\b(rgba?|hsla?)\(([^()]*)\)", re.IGNORECASE)
VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^()]*))?\)")


def _clamp(value, low=0.0, high=255.0):
    return max(low, min(high, value))


def _parse_hex(token: str):
    body = token[1:]
    if len(body) in (3, 4):
        digits = [int(ch * 2, 16) for ch in body]
    elif len(body) in (6, 8):
        digits = [int(body[k:k + 2], 16) for k in range(0, len(body), 2)]
    else:
        return None
    alpha = digits[3] / 255.0 if len(digits) == 4 else 1.0
    return (float(digits[0]), float(digits[1]), float(digits[2]), alpha)


def _split_args(body: str):
    return [part for part in re.split(r"[,\s/]+", body.strip()) if part]


def _alpha_value(token):
    if token is None:
        return 1.0
    token = token.strip()
    if token.endswith("%"):
        return _clamp(float(token[:-1]) / 100.0, 0.0, 1.0)
    return _clamp(float(token), 0.0, 1.0)


def _parse_rgb(match):
    args = _split_args(match.group(2))
    if len(args) < 3:
        return None
    channels = []
    for arg in args[:3]:
        if arg.endswith("%"):
            channels.append(_clamp(float(arg[:-1]) * 2.55, 0.0, 255.0))
        else:
            channels.append(_clamp(float(arg), 0.0, 255.0))
    alpha = _alpha_value(args[3]) if len(args) > 3 else 1.0
    return (channels[0], channels[1], channels[2], alpha)


def _hsl_to_rgb(hue, sat, light):
    chroma = (1 - abs(2 * light - 1)) * sat
    hp = (hue % 360) / 60.0
    x = chroma * (1 - abs(hp % 2 - 1))
    if hp < 1:
        r, g, b = chroma, x, 0
    elif hp < 2:
        r, g, b = x, chroma, 0
    elif hp < 3:
        r, g, b = 0, chroma, x
    elif hp < 4:
        r, g, b = 0, x, chroma
    elif hp < 5:
        r, g, b = x, 0, chroma
    else:
        r, g, b = chroma, 0, x
    m = light - chroma / 2
    return ((r + m) * 255.0, (g + m) * 255.0, (b + m) * 255.0)


def _parse_hsl(match):
    args = _split_args(match.group(2))
    if len(args) < 3:
        return None
    hue = float(args[0].lower().rstrip("deg"))
    sat = float(args[1].rstrip("%")) / 100.0
    light = float(args[2].rstrip("%")) / 100.0
    alpha = _alpha_value(args[3]) if len(args) > 3 else 1.0
    return (*_hsl_to_rgb(hue, sat, light), alpha)


def colors_in(value: str):
    """Every colour mentioned in a token value (a gradient yields all stops)."""
    found = []
    for match in HEX_RE.finditer(value):
        colour = _parse_hex(match.group(0))
        if colour:
            found.append(colour)
    for match in FUNC_RE.finditer(value):
        name = match.group(1).lower()
        colour = _parse_rgb(match) if name.startswith("rgb") else _parse_hsl(match)
        if colour:
            found.append(colour)
    return found


def resolve_value(value: str, tokens, depth: int = 0) -> str:
    """Substitute var(--x[, fallback]) references a few levels deep."""
    if depth > 5 or "var(" not in value:
        return value

    def replace(match):
        name, fallback = match.group(1), match.group(2)
        entry = tokens.get(name)
        if entry:
            return resolve_value(entry[0], tokens, depth + 1)
        return (fallback or "").strip()

    return VAR_RE.sub(replace, value)


def to_hex(colour) -> str:
    return "#%02X%02X%02X" % (
        int(round(_clamp(colour[0]))),
        int(round(_clamp(colour[1]))),
        int(round(_clamp(colour[2]))),
    )


# ---------------------------------------------------------------------------
# WCAG math
# ---------------------------------------------------------------------------


def _linear(channel: float) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(colour) -> float:
    r, g, b = colour[:3]
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast_ratio(fg, bg) -> float:
    l1, l2 = luminance(fg), luminance(bg)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def composite(colour, underlay):
    """Blend a possibly translucent colour over an opaque underlay."""
    r, g, b, a = colour
    if a >= 1.0:
        return (r, g, b)
    ur, ug, ub = underlay[:3]
    return (r * a + ur * (1 - a), g * a + ug * (1 - a), b * a + ub * (1 - a))


def worst_case(fg_colours, bg_colours, underlay):
    """Lowest contrast across every fg/bg stop combination."""
    worst = None
    worst_pair = None
    for fg in fg_colours:
        for bg in bg_colours:
            bg_solid = composite(bg, underlay)
            fg_solid = composite(fg, bg_solid)
            ratio = contrast_ratio(fg_solid, bg_solid)
            if worst is None or ratio < worst:
                worst = ratio
                worst_pair = (fg_solid, bg_solid)
    return worst, worst_pair


def find_teal_token(tokens):
    """Locate the teal secondary: by spec value first, then by candidate name."""
    for name, (value, _line) in tokens.items():
        for colour in colors_in(resolve_value(value, tokens)):
            if to_hex(colour) == SPEC_TEAL:
                return name
    for name in TEAL_CANDIDATES:
        if name in tokens:
            return name
    return None


def build_pair_specs(tokens):
    """(label, fg, bg, min_ratio, gating) with the resolved teal token."""
    teal = find_teal_token(tokens)
    specs: list = [
        ("text on bg", "--text", "--bg", BODY_MIN, True),
        ("muted on bg", "--muted", "--bg", NORMAL_MIN, True),
        ("on-accent on accent", "--on-accent", "--accent", NORMAL_MIN, True),
        ("accent on bg", "--accent", "--bg", NORMAL_MIN, False),
    ]
    if teal:
        specs.append((f"teal on bg [{teal}]", teal, "--bg", NORMAL_MIN, False))
    else:
        specs.append(("teal on bg", None, "--bg", NORMAL_MIN, False))
    specs += [
        ("text on surface", "--text", "--surface", NORMAL_MIN, False),
        ("muted on surface", "--muted", "--surface", NORMAL_MIN, False),
    ]
    return specs


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def evaluate(palette, pair_specs):
    """Return (rows, problems). Rows are dicts ready for printing."""
    rows = []
    problems = []

    missing = [name for name in REQUIRED_TOKENS if name not in palette]
    if missing:
        problems.append("missing gating token(s): " + ", ".join(missing))

    underlay = (255.0, 255.0, 255.0)
    bg_entry = palette.get("--bg")
    if bg_entry:
        bg_colours = colors_in(resolve_value(bg_entry[0], palette))
        if bg_colours:
            underlay = composite(bg_colours[0], (255.0, 255.0, 255.0))

    for label, fg_name, bg_name, minimum, gating in pair_specs:
        fg_entry = palette.get(fg_name) if fg_name else None
        bg_entry = palette.get(bg_name)

        missing_token = None
        if fg_name is None:
            missing_token = "teal token (none of " + ", ".join(TEAL_CANDIDATES) + ")"
        elif fg_entry is None:
            missing_token = fg_name
        elif bg_entry is None:
            missing_token = bg_name
        if missing_token:
            if gating:
                problems.append(f"{label}: token {missing_token} is missing")
            rows.append({
                "pair": label, "fg": fg_name or "-", "bg": bg_name,
                "ratio": None, "min": minimum, "gating": gating,
                "status": "FAIL" if gating else "SKIP",
                "note": (f"{missing_token} missing"
                         if gating else ADVISORY_SKIP_NOTE),
            })
            continue

        fg_value = resolve_value(fg_entry[0], palette)
        bg_value = resolve_value(bg_entry[0], palette)
        fg_colours = colors_in(fg_value)
        bg_colours = colors_in(bg_value)

        if not fg_colours or not bg_colours:
            side = "foreground" if not fg_colours else "background"
            problems.append(f"{label}: cannot parse {side} colour")
            rows.append({
                "pair": label,
                "fg": to_hex(fg_colours[0]) if fg_colours else fg_value[:12],
                "bg": to_hex(bg_colours[0]) if bg_colours else bg_value[:12],
                "ratio": None, "min": minimum, "gating": gating,
                "status": "FAIL", "note": f"cannot parse {side} colour",
            })
            continue

        ratio, pair = worst_case(fg_colours, bg_colours, underlay)
        if ratio is None or pair is None:
            problems.append(f"{label}: contrast could not be computed")
            rows.append({
                "pair": label,
                "fg": to_hex(fg_colours[0]), "bg": to_hex(bg_colours[0]),
                "ratio": None, "min": minimum, "gating": gating,
                "status": "FAIL", "note": "contrast could not be computed",
            })
            continue

        rows.append({
            "pair": label,
            "fg": to_hex(pair[0]),
            "bg": to_hex(pair[1]),
            "ratio": ratio,
            "min": minimum,
            "gating": gating,
            "status": "PASS" if ratio >= minimum else "FAIL",
            "note": "",
        })

    return rows, problems


def print_table(rows):
    header = (
        f"{'PAIR':<30} {'FG':<9} {'BG':<9} "
        f"{'RATIO':>6} {'MIN':>5}  {'RESULT':<9}"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        ratio = f"{row['ratio']:.2f}" if row["ratio"] is not None else "-"
        marker = "" if row["gating"] else " *"
        note = f"  ({row['note']})" if row["note"] else ""
        print(
            f"{row['pair']:<30} {row['fg']:<9} {row['bg']:<9} "
            f"{ratio:>6} {row['min']:>5}  {(row['status'] + marker):<9}{note}"
        )
    print()


def identity_notes(palette):
    """Compare the three v4 anchor colours with the spec (advisory only)."""
    notes = []
    for name, spec in (("--bg", SPEC_BG), ("--accent", SPEC_ACCENT)):
        entry = palette.get(name)
        if not entry:
            notes.append(f"{name}: not defined (spec {spec})")
            continue
        colours = colors_in(resolve_value(entry[0], palette))
        if not colours:
            notes.append(f"{name}: value is not a plain colour ({entry[0][:40]})")
            continue
        actual = to_hex(colours[0])
        mark = "matches spec" if actual == spec else f"DIFFERS from spec {spec}"
        notes.append(f"{name} = {actual} ({mark})  [tokens.css:{entry[1]}]")

    teal = find_teal_token(palette)
    if teal:
        colours = colors_in(resolve_value(palette[teal][0], palette))
        actual = to_hex(colours[0]) if colours else "?"
        mark = "matches spec" if actual == SPEC_TEAL else f"DIFFERS from spec {SPEC_TEAL}"
        notes.append(f"teal = {actual} via {teal} ({mark})")
    else:
        notes.append(f"teal: no token resolves to {SPEC_TEAL} and no candidate "
                     f"name is defined")
    return notes


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="WCAG contrast gate for the v4 single-theme palette."
    )
    parser.add_argument("--root", default=str(ROOT),
                        help="project root (default: auto-detect)")
    parser.add_argument("--tokens", default=None,
                        help="explicit path to tokens.css")
    parser.add_argument("--strict", action="store_true",
                        help="release mode (this gate has no dev-only checks; "
                             "the flag exists so all three gates share a CLI)")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    path = Path(args.tokens).resolve() if args.tokens else (root / TOKENS_REL)
    if not path.is_file():
        print(f"error: tokens.css not found: {path}", file=sys.stderr)
        return 1

    css = path.read_text(encoding="utf-8", errors="replace")
    contexts = collect_tokens(css)
    palette = effective_palette(contexts)

    try:
        shown = path.relative_to(root).as_posix()
    except ValueError:
        shown = str(path)

    print("=" * 74)
    print(" CONTRAST CHECK - portfolio v4, single dark theme (WCAG 2.1)")
    print(f" file: {shown}")
    print(" thresholds: body text/bg >= 7.0 (AAA) | muted >= 4.5 | "
          "on-accent/accent >= 4.5")
    print("=" * 74)
    print()

    if contexts["light"]:
        print(f" note: {len(contexts['light'])} declaration(s) under a light-theme "
              f"selector were ignored —")
        print("       v4 is single-theme; qa_check.py (f) fails on a dead light "
              "palette.")
        print()

    if not palette:
        print("RESULT: FAIL — no custom properties were extracted from the palette")
        return 1

    print("PALETTE")
    for name in REQUIRED_TOKENS + ("--surface",):
        entry = palette.get(name)
        if entry:
            print(f"   {name:<12} = {entry[0]}   (tokens.css:{entry[1]})")
        else:
            print(f"   {name:<12} = (not defined)")
    print()

    pair_specs = build_pair_specs(palette)
    rows, problems = evaluate(palette, pair_specs)
    print_table(rows)

    print("PALETTE IDENTITY (advisory, not counted in the exit code)")
    for note in identity_notes(palette):
        print(f"   - {note}")
    print()

    print("-" * 74)
    print(" * advisory rows: printed for information and NOT counted in the exit code.")
    print("   Gating = text/bg (>=7.0 AAA), muted/bg, on-accent/accent. Amber and")
    print("   teal on bg are advisory accents: they are checked where the design")
    print("   uses them as text, not as large fills.")
    print("-" * 74)

    if problems:
        print("PROBLEMS:")
        for problem in problems:
            print(f"   - {problem}")
        print()

    gate_rows = [row for row in rows if row["gating"]]
    gate_passed = sum(1 for row in gate_rows if row["status"] == "PASS")
    gate_failed = [row for row in gate_rows if row["status"] != "PASS"]
    advisory_fails = [row for row in rows
                      if not row["gating"] and row["status"] == "FAIL"]

    if advisory_fails:
        print("ADVISORY notices (not counted in the exit code):")
        for row in advisory_fails:
            ratio = f"{row['ratio']:.2f}" if row["ratio"] is not None else "-"
            note = f" — {row['note']}" if row["note"] else ""
            print(f"   - {row['pair']} = {ratio}:1 (min {row['min']}){note}")
        print()

    status = "PASS" if not problems and not gate_failed else "FAIL"
    print(f"RESULT: {status} — {gate_passed}/{len(gate_rows)} gating pairs pass, "
          f"{len(gate_failed)} gating failure(s), {len(problems)} problem(s)")
    print("-" * 74)

    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
