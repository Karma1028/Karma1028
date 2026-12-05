#!/usr/bin/env python3
"""The Karma Times — Daily SVG broadsheet press for GitHub profile README.

Fetches live GitHub REST + GraphQL + Open-Meteo Goa weather data, subsets OFL
fonts per SVG to used glyphs (WOFF base64), typesets justified columns and
halftone graphics, and prints Day + Night editions plus README.md & archive.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import io
import json
import math
import os
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

# Contact address comes from the workflow env (set in .github/workflows/press.yml).
CONTACT = os.environ.get("PRESS_CONTACT", "").strip() or "contact on GitHub"

USER = "Karma1028"
ACCOUNT_START = dt.date(2025, 8, 9)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GOA_LAT, GOA_LON = 15.49, 73.83
SKIP_LANGS = {"Jupyter Notebook"}

ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT / "fonts"
DATA_DIR = ROOT / "data"
ARCHIVE_DIR = ROOT / "archive"

PALETTES = {
    "day": {
        "name": "day",
        "paper": "#F3EEE3",
        "ink": "#16130F",
        "muted": "#5A5247",
        "rule": "#16130F",
        "rule_op": "1",
        "red": "#B3261E",
        "green": "#2F7D32",
        "halftone": "#16130F",
        "grain_op": "0.06",
        "is_night": False,
    },
    "night": {
        "name": "night",
        "paper": "#111010",
        "ink": "#ECE5D8",
        "muted": "#A39A8B",
        "rule": "#ECE5D8",
        "rule_op": "0.7",
        "red": "#E25A4C",
        "green": "#2F7D32",
        "halftone": "#ECE5D8",
        "grain_op": "0.05",
        "is_night": True,
    },
}

UPPER_ACRONYMS = {
    "ai", "ui", "ux", "ml", "os", "clv", "sql", "api", "llm", "llms", "css",
    "html", "js", "ts", "pdf", "svg", "spa", "cta", "ci", "cd", "tts", "asr",
    "d3", "garch", "lstm", "ibm", "tmcv", "tmpv", "pptx", "json", "ist", "utc",
}
LOWER_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "nor", "of", "on", "or", "per", "so", "the", "to", "up", "via", "vs", "with",
}

ARTICLES = [
    {
        "slug": "article-clv",
        "section": "DATA SCIENCE",
        "headline": "9,134 Customers, One Question: Who Pays The Bills?",
        "body": (
            "Which customers bleed money, and which ones pay the bills? Across "
            "9,134 customers and 24 variables, an XGBoost model predicts lifetime "
            "value with cross-validated R² of 0.68 and a $1,378 mean error. Four "
            "customer segments emerge inside an interactive web story."
        ),
        "chips": [("9,134", "customers"), ("R² 0.68", "cross-val"), ("$1,378", "mean error")],
        "viz": "clv",
        "repo": "CLV_IBM-project",
        "url": "https://github.com/Karma1028/CLV_IBM-project",
        "private": False,
    },
    {
        "slug": "article-quant",
        "section": "MARKETS",
        "headline": "After The Tata Motors Split, Did ML Beat Buy-And-Hold?",
        "body": (
            "When Tata Motors split into TMCV and TMPV, every equity pipeline had "
            "to be rebuilt. Across 23 research notebooks and six Streamlit app "
            "pages, ML models pair with a GARCH risk gate and LLM advisor. Best "
            "accuracy reached ~55%, reported plainly."
        ),
        "chips": [("23", "notebooks"), ("6", "app pages"), ("~55%", "best accuracy")],
        "viz": "quant",
        "repo": "Stock_App",
        "url": "https://github.com/Karma1028/Stock_App",
        "private": False,
    },
    {
        "slug": "article-os",
        "section": "AI SYSTEMS",
        "headline": "Ten Dashboard Views Turn Daily Habits Into Data",
        "body": (
            "My life wired as an operating system dashboard in React, D3 and "
            "Zustand. Ten routed views track workouts, music, vault notes and AI "
            "agents on a single screen to test what correlates. Built and tuned "
            "for a single user: me."
        ),
        "chips": [("10", "views"), ("React", "D3 · Zustand"), ("1", "user: me")],
        "viz": "os",
        "repo": "Karma-OS",
        "url": "https://github.com/Karma1028/Karma-OS",
        "private": False,
    },
    {
        "slug": "article-radio",
        "section": "CULTURE",
        "headline": "Five Rooms, All Night: An Always-On Hostel Radio",
        "body": (
            "An always-on radio built for Indian hostel life after midnight, "
            "where every room is a mood and every hour shifts the vibe. Five "
            "themed rooms pair Hinglish copy with Spotify embeds and a realtime "
            "Supabase counter tracking who is awake."
        ),
        "chips": [("5", "rooms"), ("Realtime", "Supabase"), ("Hinglish", "all copy")],
        "viz": "radio",
        "repo": "hostel-vibes-radio",
        "url": "https://github.com/Karma1028/hostel-vibes-radio",
        "private": False,
    },
    {
        "slug": "article-case",
        "section": "STRATEGY",
        "headline": "From Messy Case Brief To Defended Slide Deck",
        "body": (
            "Built to carry a messy competition brief straight to a defended "
            "presentation deck. Semantic HTML compiles into native PowerPoint "
            "slides with an automated fidelity gate on every frame. Failed checks "
            "trigger an auto-improve loop before export."
        ),
        "chips": [("HTML→PPTX", "native export"), ("gates", "fidelity checks"), ("loop", "auto-improve")],
        "viz": "case",
        "repo": "private",
        "url": None,
        "private": True,
    },
    {
        "slug": "article-reel",
        "section": "MEDIA",
        "headline": "Twenty-Four AI Agents Staff A Short-Video Desk",
        "body": (
            "A crew of 24 specialized AI agents researches, scripts, voices and "
            "renders short videos from a brief. Local TTS speech synthesis and "
            "ASR alignment run on-device before Remotion renders the cut. I "
            "approve each stage before the next runs."
        ),
        "chips": [("24", "agents"), ("local", "TTS + ASR"), ("Remotion", "render")],
        "viz": "reel",
        "repo": "private",
        "url": None,
        "private": True,
    },
]


# ---------------------------------------------------------------------------
# XML / Text sanitization helpers
# ---------------------------------------------------------------------------

def esc(s: str) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def clean_commit_headline(msg: str) -> str:
    first = (msg or "").splitlines()[0].strip()
    first = re.sub(
        r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?\s*:\s*",
        "",
        first,
        flags=re.IGNORECASE,
    )
    first = re.sub(r"\s+", " ", first).strip(" .;-")
    if not first:
        return "Repository Update Filed At Press Time"
    tokens = first.split(" ")
    out = []
    for idx, tok in enumerate(tokens):
        m = re.match(r"^([^A-Za-z0-9]*)([A-Za-z0-9][A-Za-z0-9'/_.-]*)([^A-Za-z0-9]*)$", tok)
        if not m:
            out.append(tok)
            continue
        pre, core, post = m.groups()
        low = core.lower()
        if low in UPPER_ACRONYMS:
            word = low.upper()
        elif any(c.isupper() for c in core[1:]) or any(c.isdigit() for c in core):
            # Keep intentional camelCase/mixed tokens like Journey.tsx or 768px
            word = core[0].upper() + core[1:] if core[0].islower() and not any(c.isdigit() for c in core) else core
        elif idx not in (0, len(tokens) - 1) and low in LOWER_WORDS:
            word = low
        else:
            word = core.capitalize()
        out.append(f"{pre}{word}{post}")
    return " ".join(out)


def sanitize_letter(title: str, body: str) -> str:
    t = re.sub(r"^letter\s*:\s*", "", (title or "").strip(), flags=re.IGNORECASE).strip()
    body_line = ""
    for raw_ln in (body or "").splitlines():
        ln = raw_ln.strip()
        if not ln or ln.startswith("#") or ln.lower() == "_no response_":
            continue
        body_line = ln
        break
    if t and body_line and body_line.lower() != t.lower():
        combined = f"{t} — {body_line}"
    else:
        combined = t or body_line
    combined = re.sub(r"<[^>]+>", " ", combined)
    combined = re.sub(r"https?://\S+|www\.\S+", "", combined, flags=re.IGNORECASE)
    combined = re.sub(r"@[A-Za-z0-9_-]+", "", combined)
    combined = re.sub(r"[*_~`>#\[\]()]", "", combined)
    combined = "".join(ch for ch in combined if ch.isprintable())
    combined = re.sub(r"\s+", " ", combined).strip(" -—·")
    if len(combined) > 140:
        combined = combined[:139].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"
    return combined


def wmo_to_word(code: int | None) -> str:
    if code is None:
        return "Clear"
    if code in (0, 1):
        return "Clear"
    if code in (2, 3):
        return "Cloudy"
    if code in (45, 48):
        return "Fog"
    if code in (51, 53, 55, 56, 57):
        return "Drizzle"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain"
    if code in (95, 96, 99):
        return "Storm"
    return "Cloudy"


def relative_time_str(iso_ts: str, now_utc: dt.datetime) -> str:
    try:
        ts = dt.datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    except ValueError:
        return "recently"
    diff = max(dt.timedelta(0), now_utc - ts)
    secs = int(diff.total_seconds())
    if secs < 3600:
        mins = max(1, secs // 60)
        return f"{mins} min ago"
    if secs < 86400:
        hrs = secs // 3600
        return f"{hrs} hr{'s' if hrs != 1 else ''} ago"
    days = secs // 86400
    if days == 1:
        return "yesterday"
    if days < 60:
        return f"{days} days ago"
    months = days // 30
    return f"{months} mo ago"


# ---------------------------------------------------------------------------
# Font loader, glyph metrics, wrapper, justifier, and per-SVG WOFF subsetter
# ---------------------------------------------------------------------------

class TypeCase:
    """Holds instantiated TTFonts, computes exact glyph advances, and subsets WOFF."""

    def __init__(self, fonts_dir: Path) -> None:
        self._raw_bytes: dict[str, bytes] = {}
        self._metrics: dict[str, tuple[int, dict[int, int], int]] = {}
        self._subset_cache: dict[tuple[str, str], str] = {}

        specs = {
            "masthead": (fonts_dir / "UnifrakturMaguntia-Book.ttf", None),
            "head900": (fonts_dir / "PlayfairDisplay-Variable.ttf", {"wght": 900}),
            "head700": (fonts_dir / "PlayfairDisplay-Variable.ttf", {"wght": 700}),
            "body": (fonts_dir / "LibreCaslonText-Regular.ttf", {"wght": 400}),
            "body700": (fonts_dir / "LibreCaslonText-Regular.ttf", {"wght": 700}),
            "italic": (fonts_dir / "LibreCaslonText-Italic.ttf", {"wght": 400}),
            "mono": (fonts_dir / "IBMPlexMono-Medium.ttf", None),
        }
        for key, (path, axes) in specs.items():
            tt = TTFont(str(path))
            if axes and "fvar" in tt:
                tt = instantiateVariableFont(tt, axes, inplace=False)
            if key == "italic" and "GSUB" in tt:
                # LibreCaslonText-Italic places historical s_p / s_t ligatures inside standard 'liga'
                for lookup in tt["GSUB"].table.LookupList.Lookup:
                    if lookup.LookupType == 4:
                        for st in lookup.SubTable:
                            if hasattr(st, "ligatures"):
                                st.ligatures.pop("s", None)
            buf = io.BytesIO()
            tt.save(buf)
            self._raw_bytes[key] = buf.getvalue()

            upm = tt["head"].unitsPerEm
            cmap = tt.getBestCmap() or {}
            hmtx = tt["hmtx"].metrics
            adv_map: dict[int, int] = {}
            for cp, gname in cmap.items():
                if gname in hmtx:
                    adv_map[cp] = hmtx[gname][0]
            space_adv = adv_map.get(32, int(upm * 0.28))
            self._metrics[key] = (upm, adv_map, space_adv)

    def measure(self, key: str, text: str, size_px: float, letter_spacing: float = 0.0) -> float:
        if not text:
            return 0.0
        upm, adv_map, space_adv = self._metrics[key]
        fallback = int(upm * 0.52)
        units = sum(adv_map.get(ord(ch), space_adv if ch == " " else fallback) for ch in text)
        w = (units / upm) * size_px
        if letter_spacing and len(text) > 1:
            w += letter_spacing * (len(text) - 1)
        return w

    def truncate(self, key: str, text: str, size_px: float, max_w: float, letter_spacing: float = 0.0) -> str:
        if self.measure(key, text, size_px, letter_spacing) <= max_w:
            return text
        ell = "…"
        words = text.split(" ")
        while len(words) > 1:
            words.pop()
            cand = " ".join(words).rstrip(" ,;:-") + ell
            if self.measure(key, cand, size_px, letter_spacing) <= max_w:
                return cand
        out = text
        while out and self.measure(key, out + ell, size_px, letter_spacing) > max_w:
            out = out[:-1]
        return (out.rstrip() + ell) if out else ell

    def wrap(
        self,
        key: str,
        text: str,
        size_px: float,
        max_w: float,
        max_lines: int | None = None,
        letter_spacing: float = 0.0,
    ) -> list[str]:
        words = [w for w in text.strip().split(" ") if w]
        if not words:
            return []
        lines: list[str] = []
        cur = words[0]
        for idx in range(1, len(words)):
            w = words[idx]
            cand = f"{cur} {w}"
            if self.measure(key, cand, size_px, letter_spacing) <= max_w:
                cur = cand
            else:
                if max_lines and len(lines) + 1 >= max_lines:
                    rest = " ".join([cur] + words[idx:])
                    lines.append(self.truncate(key, rest, size_px, max_w, letter_spacing))
                    return lines
                lines.append(cur)
                cur = w
        if max_lines and len(lines) >= max_lines:
            lines[-1] = self.truncate(key, lines[-1] + " " + cur, size_px, max_w, letter_spacing)
        else:
            lines.append(cur)
        return lines

    def wrap_widths(
        self,
        key: str,
        text: str,
        size_px: float,
        line_widths: list[float],
    ) -> list[tuple[str, float, bool]]:
        """Wraps text across explicit per-line widths; returns (line, word_spacing, is_last)."""
        words = [w for w in text.strip().split(" ") if w]
        if not words:
            return []
        result_raw: list[tuple[str, float]] = []
        wi = 0
        li = 0
        while wi < len(words) and li < len(line_widths):
            max_w = line_widths[li]
            is_final_slot = li == len(line_widths) - 1
            if is_final_slot:
                rest = " ".join(words[wi:])
                result_raw.append((self.truncate(key, rest, size_px, max_w), max_w))
                wi = len(words)
                break
            cur = words[wi]
            wi += 1
            while wi < len(words):
                cand = f"{cur} {words[wi]}"
                if self.measure(key, cand, size_px) <= max_w:
                    cur = cand
                    wi += 1
                else:
                    break
            result_raw.append((cur, max_w))
            li += 1

        out: list[tuple[str, float, bool]] = []
        for idx, (ln, target_w) in enumerate(result_raw):
            is_last = idx == len(result_raw) - 1
            spaces = ln.count(" ")
            ws = 0.0
            if not is_last and spaces >= 1:
                nat = self.measure(key, ln, size_px)
                extra = target_w - nat
                if 0 < extra <= target_w * 0.35:
                    ws = min(9.5, extra / spaces)
            out.append((ln, ws, is_last))
        return out

    def balance_two_columns(
        self,
        key: str,
        text: str,
        size_px: float,
        col_w: float,
        drop_indent: float,
    ) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
        """Balances text across two columns (col 1 with 3-line drop-cap indent) within ±1 line."""
        words = [w for w in text.strip().split(" ") if w]
        if not words:
            return [], []
        normal_space = self.measure(key, " ", size_px)

        best_choice: tuple[int, int, int, list[tuple[str, float]], list[tuple[str, float]]] | None = None
        for n1 in range(3, 9):
            widths1 = [col_w - drop_indent] * 3 + [col_w] * (n1 - 3)
            wi = 0
            c1_raw: list[tuple[str, float]] = []
            for slot_w in widths1:
                if wi >= len(words):
                    break
                cur = words[wi]
                wi += 1
                while wi < len(words) and self.measure(key, f"{cur} {words[wi]}", size_px) <= slot_w:
                    cur = f"{cur} {words[wi]}"
                    wi += 1
                c1_raw.append((cur, slot_w))

            c2_raw: list[tuple[str, float]] = []
            while wi < len(words):
                cur = words[wi]
                wi += 1
                while wi < len(words) and self.measure(key, f"{cur} {words[wi]}", size_px) <= col_w:
                    cur = f"{cur} {words[wi]}"
                    wi += 1
                c2_raw.append((cur, col_w))

            diff = abs(len(c1_raw) - len(c2_raw))
            cand = (diff, max(len(c1_raw), len(c2_raw)), -len(c1_raw), c1_raw, c2_raw)
            if best_choice is None or cand[:3] < best_choice[:3]:
                best_choice = cand

        assert best_choice is not None
        _, _, _, raw1, raw2 = best_choice

        def _justify_col(col_lines: list[tuple[str, float]]) -> list[tuple[str, float]]:
            out_col: list[tuple[str, float]] = []
            for idx, (ln, target_w) in enumerate(col_lines):
                is_last = idx == len(col_lines) - 1
                w_parts = ln.split(" ")
                n_words = len(w_parts)
                spaces = n_words - 1
                ws = 0.0
                if not is_last and n_words >= 6 and spaces >= 5:
                    nat = self.measure(key, ln, size_px)
                    extra_gap = (target_w - nat) / spaces
                    if 0.0 < extra_gap <= 2.0 * normal_space:
                        ws = extra_gap
                out_col.append((ln, ws))
            return out_col

        return _justify_col(raw1), _justify_col(raw2)

    def subset_woff_b64(self, key: str, chars: str) -> str:
        uniq = "".join(sorted(set(chars + " ")))
        cache_key = (key, uniq)
        if cache_key in self._subset_cache:
            return self._subset_cache[cache_key]
        tt = TTFont(io.BytesIO(self._raw_bytes[key]))
        opts = Options()
        opts.flavor = "woff"
        opts.layout_features = ["kern", "liga", "calt"]
        opts.name_IDs = [1, 2, 4, 6]
        subsetter = Subsetter(options=opts)
        subsetter.populate(text=uniq)
        subsetter.subset(tt)
        buf = io.BytesIO()
        tt.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        self._subset_cache[cache_key] = b64
        return b64


class SvgDoc:
    """Collects SVG elements + exact per-font character sets, then emits compact SVG."""

    FONT_CLASS = {
        "masthead": ("FM", "UnifrakturMaguntia", "400", "normal"),
        "head900": ("FH9", "PlayfairDisplay900", "900", "normal"),
        "head700": ("FH7", "PlayfairDisplay700", "700", "normal"),
        "body": ("FB", "LibreCaslon", "400", "normal"),
        "body700": ("FBB", "LibreCaslonBold", "700", "normal"),
        "italic": ("FI", "LibreCaslonItalic", "400", "italic"),
        "mono": ("FMN", "IBMPlexMono", "500", "normal"),
    }

    def __init__(self, tc: TypeCase, w: int, h: int, label: str, pal: dict) -> None:
        self.tc = tc
        self.w = w
        self.h = h
        self.label = label
        self.pal = pal
        self.used_chars: dict[str, set[str]] = {}
        self.defs: list[str] = []
        self.css_extra: list[str] = []
        self.body: list[str] = []

    def use(self, font_key: str, text: str) -> str:
        self.used_chars.setdefault(font_key, set()).update(text)
        return self.FONT_CLASS[font_key][0]

    def text(
        self,
        font_key: str,
        x: float,
        y: float,
        text: str,
        size: float,
        fill: str,
        anchor: str = "",
        letter_spacing: float = 0.0,
        word_spacing: float = 0.0,
        opacity: str = "",
        extra_attrs: str = "",
    ) -> None:
        cls = self.use(font_key, text)
        attrs = [f'class="{cls}"', f'x="{x:.1f}"'.rstrip("0").rstrip(".") if isinstance(x, float) else f'x="{x}"']
        attrs = [f'class="{cls}"', f'x="{_num(x)}"', f'y="{_num(y)}"', f'font-size="{_num(size)}"', f'fill="{fill}"']
        if anchor:
            attrs.append(f'text-anchor="{anchor}"')
        if letter_spacing:
            attrs.append(f'letter-spacing="{_num(letter_spacing)}"')
        if word_spacing > 0.02:
            attrs.append(f'word-spacing="{word_spacing:.2f}"')
        if opacity:
            attrs.append(f'fill-opacity="{opacity}"')
        if extra_attrs:
            attrs.append(extra_attrs)
        self.body.append(f'<text {" ".join(attrs)}>{esc(text)}</text>')

    def rule_h(self, x1: float, x2: float, y: float, sw: float = 1.0, color: str | None = None, op: str | None = None) -> None:
        c = color or self.pal["rule"]
        o = op if op is not None else self.pal["rule_op"]
        op_attr = f' stroke-opacity="{o}"' if o != "1" else ""
        self.body.append(
            f'<line x1="{_num(x1)}" y1="{_num(y)}" x2="{_num(x2)}" y2="{_num(y)}" '
            f'stroke="{c}" stroke-width="{_num(sw)}"{op_attr}/>'
        )

    def rule_v(self, x: float, y1: float, y2: float, sw: float = 1.0) -> None:
        o = self.pal["rule_op"]
        op_attr = f' stroke-opacity="{o}"' if o != "1" else ""
        self.body.append(
            f'<line x1="{_num(x)}" y1="{_num(y1)}" x2="{_num(x)}" y2="{_num(y2)}" '
            f'stroke="{self.pal["rule"]}" stroke-width="{_num(sw)}"{op_attr}/>'
        )

    def box(self, x: float, y: float, w: float, h: float, sw: float = 1.0, fill: str = "none", dash: str = "") -> None:
        o = self.pal["rule_op"]
        op_attr = f' stroke-opacity="{o}"' if o != "1" else ""
        d_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.body.append(
            f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" '
            f'fill="{fill}" stroke="{self.pal["rule"]}" stroke-width="{_num(sw)}"{op_attr}{d_attr}/>'
        )

    def render(self, bg_fill: str | None = None) -> str:
        font_rules = []
        cls_rules = []
        for fkey, chars in self.used_chars.items():
            if not chars:
                continue
            cls, fam, wt, st = self.FONT_CLASS[fkey]
            b64 = self.tc.subset_woff_b64(fkey, "".join(chars))
            font_rules.append(
                f"@font-face{{font-family:{fam};font-weight:{wt};font-style:{st};"
                f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
            )
            cls_rules.append(f".{cls}{{font-family:{fam},Georgia,serif;font-weight:{wt};font-style:{st}}}")

        style_inner = (
            "".join(font_rules)
            + "text{font-variant-ligatures:no-discretionary-ligatures no-historical-ligatures;"
            + 'font-feature-settings:"dlig" 0,"hlig" 0,"hist" 0;}'
            + "".join(cls_rules)
            + "".join(self.css_extra)
            + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        )
        grain_filter = (
            '<filter id="g" x="0%" y="0%" width="100%" height="100%">'
            '<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" stitchTiles="stitch" result="n"/>'
            '<feColorMatrix type="saturate" values="0" in="n"/>'
            "</filter>"
        )
        bg = bg_fill or self.pal["paper"]
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" aria-label="{esc(self.label)}">',
            f"<style>{style_inner}</style>",
            f"<defs>{grain_filter}{''.join(self.defs)}</defs>",
            f'<rect width="{self.w}" height="{self.h}" fill="{bg}"/>',
            "".join(self.body),
            f'<rect width="{self.w}" height="{self.h}" filter="url(#g)" opacity="{self.pal["grain_op"]}" pointer-events="none"/>',
            "</svg>",
        ]
        return "".join(out)


def _num(v: float | int) -> str:
    if isinstance(v, int) or float(v).is_integer():
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------
# Live network fetchers (urllib + GH_TOKEN only)
# ---------------------------------------------------------------------------

def _http_json(url: str, token: str | None = None, method: str = "GET", payload: dict | None = None, timeout: int = 15):
    headers = {
        "User-Agent": "The-Karma-Times-Press/1.0",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_github_profile_and_repos(token: str) -> tuple[dict, list[dict], dict[str, int]]:
    user = _http_json(f"https://api.github.com/users/{USER}", token)
    repos = _http_json(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner", token)
    non_fork = [r for r in repos if not r.get("fork")]
    langs: dict[str, int] = {}
    for r in non_fork:
        rname = urllib.parse.quote(r["name"])
        repo_langs = _http_json(f"https://api.github.com/repos/{USER}/{rname}/languages", token)
        for lang, count in repo_langs.items():
            if lang not in SKIP_LANGS:
                langs[lang] = langs.get(lang, 0) + int(count)
    return user, non_fork, langs


def fetch_contribution_calendar(token: str) -> dict:
    query = (
        f'{{user(login:"{USER}"){{contributionsCollection{{'
        "totalCommitContributions "
        "contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}"
        "}}}"
    )
    res = _http_json("https://api.github.com/graphql", token, method="POST", payload={"query": query})
    if "errors" in res:
        raise RuntimeError(f"GraphQL error: {res['errors']}")
    return res["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def _is_skipped_commit(msg: str, author_str: str, parents_count: int = 1) -> bool:
    low_m = (msg or "").strip().lower()
    low_a = (author_str or "").lower()
    if not low_m or parents_count > 1 or low_m.startswith("merge "):
        return True
    if any(b in low_a for b in ("[bot]", "feed-bot", "gpt-engineer", "lovable", "github-actions")):
        return True
    if (
        "chore: refresh" in low_m
        or "daily feed refresh" in low_m
        or low_m.startswith("press: edition")
        or low_m == "changes"
        or low_m == "lovable update"
    ):
        return True
    return False


def fetch_recent_commits(token: str, non_fork_repos: list[dict]) -> list[dict]:
    repo_desc = {r["name"]: (r.get("description") or "Public repository by Tuhin Bhattacharya.") for r in non_fork_repos}
    seen_shas: set[str] = set()
    collected: list[dict] = []

    # 1. Public events API (PushEvent)
    try:
        events = _http_json(f"https://api.github.com/users/{USER}/events/public?per_page=100", token)
    except Exception:
        events = []

    for ev in events:
        if ev.get("type") != "PushEvent":
            continue
        full_repo = (ev.get("repo") or {}).get("name", "")
        short_repo = full_repo.split("/", 1)[-1]
        if short_repo not in repo_desc:
            continue
        created_at = ev.get("created_at") or ""
        payload = ev.get("payload") or {}
        ev_commits = payload.get("commits") or []
        if ev_commits:
            for c in reversed(ev_commits):
                sha = c.get("sha") or ""
                msg = (c.get("message") or "").splitlines()[0].strip()
                aname = ((c.get("author") or {}).get("name") or "")
                if sha in seen_shas or _is_skipped_commit(msg, aname):
                    continue
                seen_shas.add(sha)
                collected.append({
                    "sha": sha,
                    "repo": short_repo,
                    "repo_description": repo_desc[short_repo],
                    "message": msg,
                    "created_at": created_at,
                })
        elif payload.get("head"):
            head = payload["head"]
            if head not in seen_shas:
                try:
                    cd = _http_json(f"https://api.github.com/repos/{USER}/{urllib.parse.quote(short_repo)}/commits/{head}", token)
                    msg = (cd["commit"]["message"] or "").splitlines()[0].strip()
                    aname = (cd["commit"]["author"]["name"] or "") + " " + ((cd.get("author") or {}).get("login") or "")
                    if not _is_skipped_commit(msg, aname, len(cd.get("parents") or [])):
                        seen_shas.add(head)
                        collected.append({
                            "sha": head,
                            "repo": short_repo,
                            "repo_description": repo_desc[short_repo],
                            "message": msg,
                            "created_at": cd["commit"]["author"]["date"],
                        })
                except Exception:
                    pass

    # 2. Supplement from recent non-fork repo commit logs (handles >30d event retention & daily bots)
    recent_repos = sorted(non_fork_repos, key=lambda r: r.get("pushed_at") or "", reverse=True)[:7]
    for r in recent_repos:
        rname = r["name"]
        try:
            commits = _http_json(
                f"https://api.github.com/repos/{USER}/{urllib.parse.quote(rname)}/commits?per_page=100",
                token,
            )
        except Exception:
            continue
        for cd in commits:
            sha = cd.get("sha") or ""
            if sha in seen_shas:
                continue
            msg = (cd["commit"]["message"] or "").splitlines()[0].strip()
            aname = (cd["commit"]["author"]["name"] or "") + " " + ((cd.get("author") or {}).get("login") or "")
            if _is_skipped_commit(msg, aname, len(cd.get("parents") or [])):
                continue
            seen_shas.add(sha)
            collected.append({
                "sha": sha,
                "repo": rname,
                "repo_description": repo_desc[rname],
                "message": msg,
                "created_at": cd["commit"]["author"]["date"],
            })

    collected.sort(key=lambda item: item["created_at"], reverse=True)
    return collected[:12]


def fetch_letters(token: str) -> list[dict]:
    url = f"https://api.github.com/repos/{USER}/{USER}/issues?state=open&labels=letter&sort=created&direction=desc&per_page=20"
    try:
        issues = _http_json(url, token)
    except Exception:
        return []
    letters = []
    for iss in issues:
        if "pull_request" in iss:
            continue
        labels = {lb.get("name", "").lower() for lb in (iss.get("labels") or [])}
        if "spiked" in labels:
            continue
        quote = sanitize_letter(iss.get("title") or "", iss.get("body") or "")
        login = re.sub(r"[^A-Za-z0-9-]", "", ((iss.get("user") or {}).get("login") or "reader"))
        if quote:
            letters.append({"quote": quote, "login": login or "reader"})
        if len(letters) >= 3:
            break
    return letters


def fetch_weather() -> dict:
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={GOA_LAT}&longitude={GOA_LON}"
        "&current=temperature_2m,weather_code"
    )
    try:
        raw = _http_json(url, token=None, timeout=10)
        cur = raw.get("current") or {}
        temp = cur.get("temperature_2m")
        code = cur.get("weather_code")
        if temp is None:
            return {"ok": False, "temp_c": None, "condition": "Weather desk closed"}
        return {"ok": True, "temp_c": round(float(temp), 1), "condition": wmo_to_word(int(code) if code is not None else 0)}
    except Exception:
        return {"ok": False, "temp_c": None, "condition": "Weather desk closed"}


def fetch_all_live(token: str) -> dict:
    user, non_fork, langs = fetch_github_profile_and_repos(token)
    calendar = fetch_contribution_calendar(token)
    commits = fetch_recent_commits(token, non_fork)
    letters = fetch_letters(token)
    weather = fetch_weather()
    return {
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "user": {
            "login": user.get("login", USER),
            "name": user.get("name") or "Tuhin Bhattacharya",
            "bio": user.get("bio") or "",
            "public_repos": int(user.get("public_repos") or len(non_fork)),
            "followers": int(user.get("followers") or 0),
        },
        "langs": langs,
        "calendar": calendar,
        "commits": commits,
        "letters": letters,
        "weather": weather,
    }


# ---------------------------------------------------------------------------
# Derived metrics & history deltas
# ---------------------------------------------------------------------------

def _calendar_day_map(calendar: dict) -> dict[dt.date, int]:
    out: dict[dt.date, int] = {}
    for wk in calendar.get("weeks", []):
        for d in wk.get("contributionDays", []):
            out[dt.date.fromisoformat(d["date"])] = int(d["contributionCount"])
    return out


def _complete_12_weeks(calendar: dict, today_date: dt.date) -> list[tuple[dt.date, dt.date, int]]:
    """Returns the last 12 complete Mon-Sun weeks ending immediately before the current week."""
    day_map = _calendar_day_map(calendar)
    cur_monday = today_date - dt.timedelta(days=today_date.weekday())
    weeks_out: list[tuple[dt.date, dt.date, int]] = []
    for i in range(12, 0, -1):
        mon = cur_monday - dt.timedelta(days=7 * i)
        sun = mon + dt.timedelta(days=6)
        tot = sum(day_map.get(mon + dt.timedelta(days=k), 0) for k in range(7))
        weeks_out.append((mon, sun, tot))
    return weeks_out


def compute_streak(calendar: dict, today_iso: str) -> int:
    days = [
        (d["date"], int(d["contributionCount"]))
        for wk in calendar.get("weeks", [])
        for d in wk.get("contributionDays", [])
        if d["date"] <= today_iso
    ]
    days.sort(key=lambda x: x[0])
    if not days:
        return 0
    # If today is 0 so far, allow streak through yesterday if active
    if days[-1][0] == today_iso and days[-1][1] == 0:
        days = days[:-1]
    streak = 0
    for _, cnt in reversed(days):
        if cnt > 0:
            streak += 1
        else:
            break
    return streak


def compute_snapshot_and_deltas(data: dict, now_ist: dt.datetime, update_history: bool) -> dict:
    today_date = now_ist.date()
    today_iso = today_date.isoformat()
    edition_no = (today_date - ACCOUNT_START).days + 1

    total_lang_bytes = sum(data["langs"].values()) or 1
    lang_shares = [
        (lang, round(100.0 * val / total_lang_bytes, 1))
        for lang, val in sorted(data["langs"].items(), key=lambda kv: -kv[1])
    ]
    lang_map = dict(lang_shares)

    contribs_365 = int(data["calendar"]["totalContributions"])
    streak = compute_streak(data["calendar"], today_iso)
    public_repos = int(data["user"]["public_repos"])
    followers = int(data["user"]["followers"])

    hist_path = DATA_DIR / "history.json"
    history: dict[str, dict] = {}
    if hist_path.exists():
        try:
            history = json.loads(hist_path.read_text(encoding="utf-8"))
        except Exception:
            history = {}

    past_dates = sorted(k for k in history.keys() if k < today_iso)
    baseline = None
    if past_dates:
        target = today_date - dt.timedelta(days=7)
        best_key = min(past_dates, key=lambda d: abs((dt.date.fromisoformat(d) - target).days))
        baseline = history[best_key]

    krma_delta = None if baseline is None else contribs_365 - int(baseline.get("contributions_365d", contribs_365))
    lang_deltas: dict[str, float | None] = {}
    for lang, share in lang_shares:
        if baseline is None or "langs" not in baseline:
            lang_deltas[lang] = None
        else:
            prev_s = float(baseline["langs"].get(lang, 0.0))
            lang_deltas[lang] = round(share - prev_s, 1)

    if update_history:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        history[today_iso] = {
            "contributions_365d": contribs_365,
            "langs": lang_map,
            "repos": public_repos,
            "followers": followers,
            "streak": streak,
        }
        trimmed = {k: history[k] for k in sorted(history.keys())[-90:]}
        hist_path.write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")

    return {
        "today_date": today_date,
        "today_iso": today_iso,
        "now_ist": now_ist,
        "edition_no": edition_no,
        "contribs_365": contribs_365,
        "krma_delta": krma_delta,
        "lang_shares": lang_shares,
        "lang_deltas": lang_deltas,
        "public_repos": public_repos,
        "followers": followers,
        "streak": streak,
    }


# ---------------------------------------------------------------------------
# SVG Renderers (13 pieces)
# ---------------------------------------------------------------------------

def render_masthead(tc: TypeCase, data: dict, snap: dict, pal: dict) -> tuple[str, str]:
    w, h = 1000, 250
    dt_ist: dt.datetime = snap["now_ist"]
    date_human = f"{dt_ist.strftime('%A')}, {dt_ist.day} {dt_ist.strftime('%B %Y')}"
    wdata = data["weather"]
    weather_str = f"{wdata['temp_c']:.0f}°C · {wdata['condition']}" if wdata.get("ok") else "Weather desk closed"
    alt = f"The Karma Times, edition {snap['edition_no']}, {date_human}. Goa weather {weather_str}."

    doc = SvgDoc(tc, w, h, alt, pal)
    doc.css_extra.append(
        "@keyframes roll{from{width:0}to{width:1000px}}"
        "@keyframes roller{0%{transform:translateX(0);opacity:.85}88%{opacity:.85}100%{transform:translateX(1000px);opacity:0}}"
        "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.2}}"
    )
    doc.defs.append('<clipPath id="c"><rect width="1000" height="250" style="animation:roll 1.4s ease-out both"/></clipPath>')
    doc.body.append('<g clip-path="url(#c)">')

    # Top ear-left box (180x70, 1px rule)
    doc.box(24, 24, 180, 70, sw=1)
    doc.text("mono", 114, 42, "GOA WEATHER", 11, pal["muted"], anchor="middle", letter_spacing=1.2)
    doc.rule_h(40, 188, 49, sw=0.6)
    if wdata.get("ok"):
        doc.text("body700", 114, 69, weather_str, 15.5, pal["ink"], anchor="middle")
        doc.text("mono", 114, 85, "15.49°N · 73.83°E", 9.5, pal["muted"], anchor="middle", letter_spacing=0.5)
    else:
        doc.text("italic", 114, 72, "Weather desk closed", 13.5, pal["muted"], anchor="middle")

    # Top ear-right box (180x70, 1px rule)
    doc.box(796, 24, 180, 70, sw=1)
    doc.text("mono", 886, 45, f"EDITION No. {snap['edition_no']}", 12, pal["ink"], anchor="middle", letter_spacing=0.8)
    doc.rule_h(812, 960, 54, sw=0.6)
    doc.text("mono", 886, 74, "PRICE: ONE ★", 11.5, pal["red"], anchor="middle", letter_spacing=1.0)
    doc.text("italic", 886, 87, "Est. August 2025", 10, pal["muted"], anchor="middle")

    # Night edition red kicker
    if pal["is_night"]:
        doc.text("mono", 500, 31, "NIGHT EDITION", 10.5, pal["red"], anchor="middle", letter_spacing=2.6)

    # Masthead nameplate in UnifrakturMaguntia (~86px, fitted cleanly between ears)
    title = "The Karma Times"
    title_size = 86.0
    while tc.measure("masthead", title, title_size) > 560 and title_size > 68:
        title_size -= 1.0
    doc.text("masthead", 500, 108, title, title_size, pal["ink"], anchor="middle")

    # Classic double rule above dateline (3px + 1px)
    doc.rule_h(24, 976, 148, sw=3)
    doc.rule_h(24, 976, 154, sw=1)

    # Dateline row in Caslon small caps 13px with pulsing 6px red dot before PRINTED
    part_a = f"{date_human.upper()}  ·  GOA, INDIA  ·  “ALL THE DATA THAT’S FIT TO PRINT”  ·  "
    part_b = f"PRINTED {dt_ist.strftime('%H:%M')} IST"
    ls = 0.75
    wa = tc.measure("body", part_a, 12.5, letter_spacing=ls)
    wb = tc.measure("body", part_b, 12.5, letter_spacing=ls)
    dot_gap = 13.0
    total_w = wa + dot_gap + wb
    x0 = 500.0 - total_w / 2.0
    doc.text("body", x0, 177, part_a, 12.5, pal["ink"], letter_spacing=ls)
    dot_cx = x0 + wa + 4.0
    doc.body.append(
        f'<circle cx="{_num(dot_cx)}" cy="172.5" r="3" fill="{pal["red"]}" '
        f'style="animation:pulse 2s ease-in-out infinite"/>'
    )
    doc.text("body", x0 + wa + dot_gap, 177, part_b, 12.5, pal["ink"], letter_spacing=ls)

    # Closing double rule below dateline (1px + 3px)
    doc.rule_h(24, 976, 192, sw=1)
    doc.rule_h(24, 976, 198, sw=3)

    # Subtle edition sub-ledger strip under double rule
    doc.text(
        "italic",
        500,
        226,
        "Published daily from live GitHub telemetry · Public repositories, commits, market language shares & reader dispatches",
        12,
        pal["muted"],
        anchor="middle",
    )

    doc.body.append("</g>")
    # 2px ink-roller line riding the wipe edge and fading out
    doc.body.append(
        f'<rect x="0" y="0" width="2" height="250" fill="{pal["ink"]}" opacity="0" '
        f'style="animation:roller 1.4s ease-out both"/>'
    )
    return doc.render(), alt


def _fmt_delta_int(delta: int | None) -> tuple[str, str]:
    if delta is None:
        return "—", "flat"
    if delta > 0:
        return f"▲{delta}", "up"
    if delta < 0:
        return f"▼{abs(delta)}", "down"
    return "—", "flat"


def _fmt_delta_pp(delta: float | None) -> tuple[str, str]:
    if delta is None:
        return "—", "flat"
    if delta > 0.04:
        return f"▲{delta:.1f}pp", "up"
    if delta < -0.04:
        return f"▼{abs(delta):.1f}pp", "down"
    return "0.0pp", "flat"


def render_ticker(tc: TypeCase, snap: dict, pal: dict) -> tuple[str, str]:
    w, h = 1000, 40
    bg = pal["ink"]
    fg = pal["paper"]

    items: list[tuple[str, str, str]] = []
    kd_str, kd_dir = ("", "flat") if snap["krma_delta"] is None else _fmt_delta_int(snap["krma_delta"])
    items.append((f"KRMA {snap['contribs_365']}", kd_str, kd_dir))
    for lang, share in snap["lang_shares"]:
        raw_d = snap["lang_deltas"].get(lang)
        d_str, d_dir = ("", "flat") if raw_d is None else _fmt_delta_pp(raw_d)
        items.append((f"{lang.upper()} {share:.1f}%", d_str, d_dir))
    items.append((f"REPOS {snap['public_repos']}", "", "flat"))
    items.append((f"FOLLOWERS {snap['followers']}", "", "flat"))
    items.append((f"STREAK {snap['streak']} DAYS", "", "flat"))

    top_lang = snap["lang_shares"][0] if snap["lang_shares"] else ("PYTHON", 0.0)
    alt = (
        f"Live ticker: KRMA {snap['contribs_365']} contributions, {top_lang[0]} {top_lang[1]:.1f}%, "
        f"{snap['public_repos']} public repos, {snap['followers']} followers, {snap['streak']}-day streak."
    )
    doc = SvgDoc(tc, w, h, alt, pal)

    # Separator between items: 4px ink-colour square with 22px gaps on each side
    sp_w = tc.measure("mono", " ", 13)
    gap_px = 22.0
    sq_sz = 4.0
    sep_w = gap_px + sq_sz + gap_px

    pass_items = list(items)
    def pass_width(seq: list[tuple[str, str, str]]) -> float:
        tot = 0.0
        for main_t, d_t, _ in seq:
            tot += tc.measure("mono", main_t, 13) + ((sp_w + tc.measure("mono", d_t, 13)) if d_t else 0.0) + sep_w
        return tot

    while pass_width(pass_items) < 1080:
        pass_items.extend(items)
    single_w = pass_width(pass_items)

    doc.css_extra.append(
        f"@keyframes ticker{{from{{transform:translateX(0)}}to{{transform:translateX(-{single_w:.2f}px)}}}}"
        ".tk{animation:ticker 45s linear infinite}"
    )

    # Subtle top/bottom hairline inside the inverted band
    doc.body.append(f'<line x1="0" y1="3.5" x2="1000" y2="3.5" stroke="{fg}" stroke-opacity=".22" stroke-width=".8"/>')
    doc.body.append(f'<line x1="0" y1="36.5" x2="1000" y2="36.5" stroke="{fg}" stroke-opacity=".22" stroke-width=".8"/>')

    doc.body.append('<g class="tk">')
    for copy_idx in (0, 1):
        cx = copy_idx * single_w + 22.0
        for main_t, d_t, d_dir in pass_items:
            doc.text("mono", cx, 25, main_t, 13, fg)
            cx += tc.measure("mono", main_t, 13)
            if d_t:
                cx += sp_w
                d_col = pal["green"] if d_dir == "up" else (pal["red"] if d_dir == "down" else fg)
                d_op = "0.65" if d_dir == "flat" else ""
                doc.text("mono", cx, 25, d_t, 13, d_col, opacity=d_op)
                cx += tc.measure("mono", d_t, 13)
            sq_x = cx + gap_px
            doc.body.append(f'<rect x="{_num(sq_x)}" y="18.5" width="4" height="4" fill="{fg}"/>')
            cx = sq_x + sq_sz + gap_px
    doc.body.append("</g>")
    return doc.render(bg_fill=bg), alt


def render_lead(tc: TypeCase, data: dict, snap: dict, pal: dict) -> tuple[str, str]:
    w, h = 1000, 460
    commits = data.get("commits") or []
    now_utc = dt.datetime.fromisoformat(data["fetched_at"].replace("Z", "+00:00"))
    if commits:
        lead_c = commits[0]
    else:
        lead_c = {
            "repo": USER,
            "repo_description": "Daily broadsheet profile README generated from live GitHub data.",
            "message": "The Karma Times morning edition goes to press",
            "created_at": now_utc.isoformat(),
        }

    lead_repo = lead_c["repo"]
    headline_raw = clean_commit_headline(lead_c["message"])
    rel = relative_time_str(lead_c["created_at"], now_utc)
    deck_raw = (lead_c.get("repo_description") or "Public repository by Tuhin Bhattacharya.").strip()
    total_c = snap["contribs_365"]

    day_map = _calendar_day_map(data["calendar"])
    latest_cal = max((d for d in day_map.keys() if d <= snap["today_date"]), default=snap["today_date"])
    cur_mon = latest_cal - dt.timedelta(days=latest_cal.weekday())

    cols_26: list[list[tuple[int, dt.date, int]]] = []
    max_day = 0
    max_day_date = latest_cal
    wd_totals = [0] * 7
    for wi in range(26):
        wk_mon = cur_mon - dt.timedelta(days=7 * (25 - wi))
        col_days: list[tuple[int, dt.date, int]] = []
        for row in range(7):
            d_dt = wk_mon + dt.timedelta(days=row)
            if d_dt > latest_cal:
                continue
            cnt = day_map.get(d_dt, 0)
            col_days.append((row, d_dt, cnt))
            wd_totals[row] += cnt
            if cnt >= max_day:
                max_day = cnt
                max_day_date = d_dt
        cols_26.append(col_days)
    max_day_denom = max_day or 1
    max_date_human = f"{max_day_date.day} {max_day_date.strftime('%B %Y')}"

    alt = (
        f"Lead story from {lead_repo}: {headline_raw} (filed {rel}). "
        f"Fig. 1 halftone shows {total_c} contributions in the last 12 months; "
        f"Fig. 2 busiest day: {max_day} contributions on {max_date_human}."
    )
    doc = SvgDoc(tc, w, h, alt, pal)
    doc.css_extra.append("@keyframes dotin{from{opacity:0}to{opacity:1}}")

    # Top framing rule
    doc.rule_h(20, 980, 14, sw=1.5)

    # --- LEFT COLUMN (x=20..620, width 600px) ---
    kicker = f"LEAD STORY · {lead_repo.upper()}"
    doc.text("body700", 20, 38, kicker, 12.5, pal["red"], letter_spacing=1.3)
    doc.rule_h(20, 620, 47, sw=0.8)

    head_size = 46.0
    while head_size > 38.0:
        cand_lines = tc.wrap("head900", headline_raw, head_size, 600.0, max_lines=2)
        if not cand_lines[-1].endswith("…"):
            break
        head_size -= 2.0
    head_lines = tc.wrap("head900", headline_raw, head_size, 600.0, max_lines=2)
    hy = 94.0
    for ln in head_lines:
        doc.text("head900", 20, hy, ln, head_size, pal["ink"])
        hy += head_size * 1.13

    byline_y = hy - 14.0
    byline = f"By Tuhin Bhattacharya · filed {rel} in {lead_repo}"
    doc.text("italic", 20, byline_y, byline, 14.5, pal["muted"])

    deck_lines = tc.wrap("body", deck_raw, 17.0, 600.0, max_lines=3)
    dy = byline_y + 30.0
    for ln in deck_lines:
        doc.text("body", 20, dy, ln, 17.0, pal["ink"])
        dy += 24.0

    # Divider above "ALSO IN TODAY'S PAPER"
    div_y = max(dy + 10.0, 282.0)
    doc.rule_h(20, 620, div_y, sw=1)
    doc.rule_h(20, 620, div_y + 3, sw=0.5)
    doc.text("body700", 20, div_y + 24, "ALSO IN TODAY’S PAPER", 12, pal["red"], letter_spacing=1.4)

    also_commits = commits[1:4]
    ay = div_y + 50.0
    for idx in range(3):
        if idx < len(also_commits):
            ac = also_commits[idx]
            rtag = f"[{ac['repo']}]  "
            rtag_w = tc.measure("mono", rtag, 11.5)
            cleaned = clean_commit_headline(ac["message"])
            one_ln = tc.truncate("body", cleaned, 14.5, 600.0 - rtag_w - 14.0)
            doc.text("mono", 20, ay, "▪", 12, pal["red"])
            doc.text("mono", 34, ay, rtag, 11.5, pal["muted"])
            doc.text("body", 34 + rtag_w, ay, one_ln, 14.5, pal["ink"])
        else:
            doc.text("italic", 34, ay, "No further dispatches on the wire.", 14, pal["muted"])
        ay += 34.0

    # Vertical column rule
    doc.rule_v(632, 22, 444, sw=1)

    # --- RIGHT COLUMN (x=644..980, width 336px — inside 340px right zone) ---
    doc.box(644, 22, 336, 420, sw=1)
    doc.text("mono", 654, 41, "FIG. 1 · 26-WEEK HALFTONE SCREEN", 10.5, pal["muted"], letter_spacing=0.8)
    doc.rule_h(654, 970, 49, sw=0.7)

    # Plate viewport (316 x 330): top = 26x7 offset halftone screen, bottom = Fig. 2 Busiest Day & weekday bars
    px, py, pw, ph = 654, 56, 316, 330
    doc.defs.append(f'<clipPath id="hp"><rect x="{px}" y="{py}" width="{pw}" height="{ph}"/></clipPath>')
    doc.body.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="{pal["ink"]}" fill-opacity=".025"/>')
    doc.box(px, py, pw, ph, sw=0.6)

    pitch = 11.6
    odd_shift = 5.8
    grid_span_w = 25 * pitch + odd_shift  # 295.8 px
    grid_span_h = 6 * pitch               # 69.6 px
    gx0 = px + (pw - grid_span_w) / 2.0
    gy0 = py + (112.0 - grid_span_h) / 2.0  # centered in top 112px compartment (y=56..168)

    doc.body.append('<g clip-path="url(#hp)">')
    for wi, col_days in enumerate(cols_26):
        delay_ms = wi * 40
        doc.body.append(f'<g style="animation:dotin .5s ease-out {delay_ms}ms both">')
        for row, d_dt, cnt in col_days:
            cx_d = gx0 + wi * pitch + (odd_shift if (row % 2 == 1) else 0.0)
            cy_d = gy0 + row * pitch
            if cnt == 0:
                r = 0.9
                fill_c = pal["halftone"]
                op_attr = ' fill-opacity="0.25"'
            else:
                r = 0.9 + 4.6 * math.sqrt(cnt / max_day_denom)
                is_busiest = (cnt == max_day and cnt > 0 and d_dt == max_day_date)
                fill_c = pal["red"] if is_busiest else pal["halftone"]
                op_val = "1" if is_busiest else ("0.82" if cnt < max_day_denom * 0.2 else "0.95")
                op_attr = "" if op_val == "1" else f' fill-opacity="{op_val}"'
            doc.body.append(f'<circle cx="{cx_d:.1f}" cy="{cy_d:.1f}" r="{r:.2f}" fill="{fill_c}"{op_attr}/>')
        doc.body.append("</g>")
    doc.body.append("</g>")

    # Fig. 2 — BUSIEST DAY inside the same plate (y=168..386)
    doc.rule_h(px + 12, px + pw - 12, 168, sw=0.6)
    doc.text("mono", px + 14, 187, "Fig. 2 — BUSIEST DAY", 10.5, pal["muted"], letter_spacing=0.7)

    num_str = str(max_day)
    doc.text("head900", px + 14, 242, num_str, 56, pal["ink"])
    num_w = tc.measure("head900", num_str, 56)
    nx = px + 14 + num_w + 14
    contrib_word = "contribution on" if max_day == 1 else "contributions on"
    doc.text("italic", nx, 219, contrib_word, 14.2, pal["muted"])
    doc.text("italic", nx, 239, max_date_human, 14.8, pal["ink"])

    doc.rule_h(px + 14, px + pw - 14, 257, sw=0.5)
    doc.text("mono", px + 14, 273, "WEEKDAY TOTALS · 26 WEEKS", 9.5, pal["muted"], letter_spacing=0.6)

    bw, bp = 24.0, 40.0
    bars_total_w = 6 * bp + bw  # 264 px
    bx0 = px + (pw - bars_total_w) / 2.0
    bar_base = 354.0
    max_wd = max(wd_totals) or 1
    wd_labels = ["M", "T", "W", "T", "F", "S", "S"]
    for i, tot_w in enumerate(wd_totals):
        bh = 1.5 if tot_w == 0 else max(4.0, (tot_w / max_wd) * 52.0)
        bx = bx0 + i * bp
        by = bar_base - bh
        is_top_wd = tot_w == max_wd and tot_w > 0
        b_col = pal["red"] if is_top_wd else pal["ink"]
        b_op = "" if is_top_wd else ' fill-opacity="0.82"'
        doc.body.append(
            f'<rect x="{_num(bx)}" y="{_num(by)}" width="{_num(bw)}" height="{_num(bh)}" fill="{b_col}"{b_op}/>'
        )
        doc.text("mono", bx + bw / 2.0, by - 5.0, str(tot_w), 9.5, pal["red"] if is_top_wd else pal["muted"], anchor="middle")
        doc.text("mono", bx + bw / 2.0, 370.0, wd_labels[i], 10.0, pal["red"] if is_top_wd else pal["ink"], anchor="middle")
    doc.rule_h(px + 14, px + pw - 14, bar_base, sw=0.8)

    # Corner registration marks on plate
    for rx, ry in ((px + 6, py + 6), (px + pw - 6, py + 6), (px + 6, py + ph - 6), (px + pw - 6, py + ph - 6)):
        doc.rule_h(rx - 3.5, rx + 3.5, ry, sw=0.7)
        doc.rule_v(rx, ry - 3.5, ry + 3.5, sw=0.7)

    cap = f"Fig. 1 — Each dot is one day. {total_c} contributions in the last 12 months."
    cap_lines = tc.wrap("italic", cap, 12.0, 316.0, max_lines=2)
    cy = 404.0
    for ln in cap_lines:
        doc.text("italic", 654, cy, ln, 12.0, pal["muted"])
        cy += 16.0

    doc.rule_h(20, 980, 448, sw=1)
    return doc.render(), alt


def _draw_engraving_viz(doc: SvgDoc, kind: str, x: float, y: float, w: float, h: float, pal: dict) -> None:
    ink = pal["ink"]
    red = pal["red"]
    muted = pal["muted"]
    pat_id = f"xh_{kind}"
    doc.defs.append(
        f'<pattern id="{pat_id}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">'
        f'<line x1="0" y1="0" x2="0" y2="6" stroke="{ink}" stroke-opacity=".13" stroke-width=".8"/>'
        f"</pattern>"
    )
    doc.body.append(f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" fill="url(#{pat_id})"/>')
    doc.box(x, y, w, h, sw=0.9)

    if kind == "clv":
        doc.css_extra.append(
            "@keyframes barGrow{0%,100%{transform:scaleY(1)}50%{transform:scaleY(.82)}}"
            "@keyframes paretoDraw{from{stroke-dashoffset:380}to{stroke-dashoffset:0}}"
        )
        heights = [60, 44, 33, 24, 18, 13, 10, 7]
        base_y = y + h - 12
        for i, bh in enumerate(heights):
            bx = x + 28 + i * 38
            by = base_y - bh
            col = red if i == 0 else ink
            doc.body.append(
                f'<rect x="{_num(bx)}" y="{_num(by)}" width="22" height="{_num(bh)}" fill="{col}" fill-opacity="{0.88 - i*0.07:.2f}" '
                f'style="transform-origin:{_num(bx+11)}px {_num(base_y)}px;animation:barGrow 6s ease-in-out {i*0.2:.1f}s infinite"/>'
            )
        doc.rule_h(x + 18, x + w - 18, base_y, sw=1)
        doc.body.append(
            f'<path d="M {x+39} {base_y-54} Q {x+140} {base_y-64}, {x+310} {base_y-66}" fill="none" '
            f'stroke="{red}" stroke-width="1.8" stroke-dasharray="380" style="animation:paretoDraw 2.2s ease-out both"/>'
        )
        doc.text("mono", x + w - 14, y + 20, "PARETO CONCENTRATION", 9.5, muted, anchor="end", letter_spacing=0.6)

    elif kind == "quant":
        doc.css_extra.append(
            "@keyframes candleIn{from{opacity:.15;transform:translateY(4px)}to{opacity:1;transform:none}}"
        )
        candles = [
            (0, 26, 68, 54, 34, 1), (1, 22, 60, 48, 30, 1), (2, 28, 72, 40, 60, 0),
            (3, 32, 74, 44, 64, 0), (4, 24, 66, 56, 36, 1), (5, 22, 60, 34, 50, 0),
            (6, 26, 64, 52, 32, 1), (7, 22, 58, 44, 28, 1), (8, 28, 66, 36, 54, 0),
            (9, 22, 60, 50, 30, 1),
        ]
        for i, hi, lo, op_v, cl_v, up in candles:
            cx = x + 24 + i * 32
            top, bot = y + min(op_v, cl_v), y + max(op_v, cl_v)
            fill_c = pal["paper"] if up else ink
            stroke_c = ink if up else red
            doc.body.append(
                f'<g style="animation:candleIn .6s ease-out {i*0.12:.2f}s both">'
                f'<line x1="{_num(cx+5.5)}" y1="{_num(y+hi)}" x2="{_num(cx+5.5)}" y2="{_num(y+lo)}" stroke="{stroke_c}" stroke-width="1.3"/>'
                f'<rect x="{_num(cx)}" y="{_num(top)}" width="11" height="{_num(max(4, bot-top))}" fill="{fill_c}" stroke="{stroke_c}" stroke-width="1.3"/>'
                f"</g>"
            )
        split_x = x + 178
        doc.body.append(
            f'<line x1="{_num(split_x)}" y1="{_num(y+6)}" x2="{_num(split_x)}" y2="{_num(y+h-6)}" '
            f'stroke="{red}" stroke-width="1.2" stroke-dasharray="3 3"/>'
        )
        doc.text("mono", x + w - 12, y + 16, "DEMERGER · TMCV / TMPV", 9.5, red, anchor="end", letter_spacing=0.5)

    elif kind == "os":
        doc.css_extra.append("@keyframes nodePulse{0%,100%{opacity:1}50%{opacity:.35}}")
        hub_x, hub_y = x + 150, y + h / 2
        nodes = [
            (x + 48, y + 22, "FIT"), (x + 56, y + h - 18, "VAULT"),
            (x + 252, y + 20, "MUSIC"), (x + 262, y + h - 18, "AGENTS"),
            (x + 345, y + h / 2, "CORR"),
        ]
        for i, (nx, ny, lbl) in enumerate(nodes):
            doc.body.append(
                f'<line x1="{_num(hub_x)}" y1="{_num(hub_y)}" x2="{_num(nx)}" y2="{_num(ny)}" '
                f'stroke="{ink}" stroke-opacity=".55" stroke-width="1.1" stroke-dasharray="3 2"/>'
            )
            doc.body.append(
                f'<circle cx="{_num(nx)}" cy="{_num(ny)}" r="5" fill="{red if i%2==0 else ink}" '
                f'style="animation:nodePulse 6s ease-in-out {i*0.6:.1f}s infinite"/>'
            )
            doc.text("mono", nx + 9, ny + 3.5, lbl, 9.5, ink)
        for r in (28, 20):
            doc.body.append(f'<circle cx="{_num(hub_x)}" cy="{_num(hub_y)}" r="{r}" fill="{pal["paper"]}" stroke="{ink}" stroke-width="1.2"/>')
        doc.text("mono", hub_x, hub_y + 4, "10V", 11, red, anchor="middle")

    elif kind == "radio":
        doc.css_extra.append(
            "@keyframes eqWave{0%,100%{transform:scaleY(.35)}50%{transform:scaleY(1)}}"
            "@keyframes tallyPulse{0%,100%{opacity:1}50%{opacity:.22}}"
        )
        bars = [26, 52, 38, 62, 44, 58, 30, 50, 64, 36, 48, 28, 54, 40, 24]
        base_y = y + h - 10
        for i, bh in enumerate(bars):
            bx = x + 22 + i * 20
            by = base_y - bh
            col = red if i in (3, 8) else ink
            doc.body.append(
                f'<rect x="{_num(bx)}" y="{_num(by)}" width="11" height="{_num(bh)}" fill="{col}" '
                f'style="transform-origin:{_num(bx+5.5)}px {_num(base_y)}px;animation:eqWave {1.8 + (i%5)*0.35:.2f}s ease-in-out {i*0.1:.2f}s infinite"/>'
            )
        doc.rule_h(x + 16, x + 328, base_y, sw=1)
        doc.body.append(
            f'<circle cx="{_num(x+352)}" cy="{_num(y+22)}" r="3.5" fill="{red}" '
            f'style="animation:tallyPulse 2s ease-in-out infinite"/>'
        )
        doc.text("mono", x + 362, y + 25.5, "ON AIR · 2 AM", 9.5, ink, letter_spacing=0.5)
        doc.text("italic", x + 350, y + 48, "log jaag rahe hain", 11.5, muted)

    elif kind == "case":
        doc.css_extra.append("@keyframes gateSweep{0%,100%{opacity:.45}50%{opacity:1}}")
        for i in range(3):
            sx = x + 26 + i * 92
            sy = y + 16
            doc.body.append(f'<rect x="{_num(sx)}" y="{_num(sy)}" width="74" height="52" fill="{pal["paper"]}" stroke="{ink}" stroke-width="1.2"/>')
            doc.rule_h(sx + 8, sx + 48, sy + 12, sw=2, color=red if i == 2 else ink)
            doc.rule_h(sx + 8, sx + 64, sy + 24, sw=0.9)
            doc.rule_h(sx + 8, sx + 58, sy + 32, sw=0.9)
            doc.rule_h(sx + 8, sx + 52, sy + 40, sw=0.9)
            if i < 2:
                doc.rule_h(sx + 76, sx + 90, sy + 26, sw=1.2, color=red)
        doc.body.append(
            f'<g style="animation:gateSweep 6s ease-in-out infinite">'
            f'<circle cx="{_num(x+328)}" cy="{_num(y+42)}" r="15" fill="{pal["paper"]}" stroke="{ink}" stroke-width="1.4"/>'
            f'<path d="M {x+321} {y+42} l 5 5 l 10 -11" fill="none" stroke="{ink}" stroke-width="2"/>'
            f"</g>"
        )

    elif kind == "reel":
        doc.css_extra.append("@keyframes playhead{from{transform:translateX(0)}to{transform:translateX(260px)}}")
        tracks = [
            [(0, 58), (66, 44), (118, 76), (202, 52)],
            [(12, 82), (104, 66), (178, 72)],
            [(0, 34), (42, 34), (84, 34), (126, 34), (168, 34), (210, 44)],
        ]
        for r_idx, segs in enumerate(tracks):
            ry = y + 15 + r_idx * 20
            doc.rule_h(x + 22, x + 292, ry + 7, sw=0.5)
            for sx, sw_b in segs:
                doc.body.append(
                    f'<rect x="{_num(x+24+sx)}" y="{_num(ry)}" width="{_num(sw_b)}" height="13" '
                    f'fill="{pal["paper"] if r_idx==1 else ink}" fill-opacity="{0.82 if r_idx!=1 else 1}" stroke="{ink}" stroke-width="1"/>'
                )
        doc.body.append(
            f'<line x1="{_num(x+24)}" y1="{_num(y+8)}" x2="{_num(x+24)}" y2="{_num(y+h-8)}" '
            f'stroke="{red}" stroke-width="1.8" style="animation:playhead 6s linear infinite"/>'
        )


def render_article(tc: TypeCase, art: dict, pal: dict) -> tuple[str, str]:
    w, h = 490, 400
    chips_txt = ", ".join(f"{v} {l}" for v, l in art["chips"])
    priv_note = " (off the record, private repository)" if art["private"] else ""
    alt = f"{art['section']}: {art['headline']}{priv_note}. Key stats: {chips_txt}."

    doc = SvgDoc(tc, w, h, alt, pal)
    doc.box(0.5, 0.5, w - 1, h - 1, sw=1)

    # Section label + 1px rule
    doc.text("body700", 20, 24, art["section"], 11.5, pal["red"], letter_spacing=1.4)
    if not art["private"]:
        doc.text("mono", 470, 24, art["repo"], 10.5, pal["muted"], anchor="end")
    doc.rule_h(20, 470, 32, sw=1)

    # Headline: Playfair 700 28px, max 2 lines
    h_lines = tc.wrap("head700", art["headline"], 27.5, 450.0, max_lines=2)
    hy = 61.0
    for ln in h_lines:
        doc.text("head700", 20, hy, ln, 27.5, pal["ink"])
        hy += 31.0

    # Engraved illustration box (x=20..470, y=104..188)
    _draw_engraving_viz(doc, art["viz"], 20, 104, 450, 84, pal)

    # Two balanced columns with 3-line Playfair 900 drop cap
    body_text = art["body"]
    drop_ch = body_text[0]
    rest_text = body_text[1:].lstrip()

    col_w = 215.0
    col1_x = 20.0
    col2_x = 255.0
    line_h = 19.6
    body_size = 13.8
    y0 = 220.0

    drop_size = 62.0
    drop_indent = tc.measure("head900", drop_ch, drop_size) + 8.0
    col1_lines, col2_lines = tc.balance_two_columns("body", rest_text, body_size, col_w, drop_indent)

    # Draw 3-line drop cap aligned baseline to line 3 (index 2)
    doc.text("head900", col1_x, y0 + 2.0 * line_h, drop_ch, drop_size, pal["ink"])

    # Column divider rule matching balanced column height
    max_col_lines = max(len(col1_lines), len(col2_lines), 3)
    doc.rule_v(245, 204, y0 + (max_col_lines - 1) * line_h + 6.0, sw=0.6)

    for idx, (ln, ws) in enumerate(col1_lines):
        lx = col1_x + (drop_indent if idx < 3 else 0.0)
        ly = y0 + idx * line_h
        doc.text("body", lx, ly, ln, body_size, pal["ink"], word_spacing=ws)

    for idx, (ln, ws) in enumerate(col2_lines):
        lx = col2_x
        ly = y0 + idx * line_h
        doc.text("body", lx, ly, ln, body_size, pal["ink"], word_spacing=ws)

    # Private rubber stamp ("OFF THE RECORD", opacity .85, 2px border, rotate -12deg)
    if art["private"]:
        doc.body.append(
            f'<g transform="translate(382,148) rotate(-12)" opacity=".85">'
            f'<rect x="-74" y="-17" width="148" height="34" rx="2" fill="{pal["paper"]}" fill-opacity=".86" stroke="{pal["red"]}" stroke-width="2"/>'
            f'<rect x="-70" y="-13" width="140" height="26" rx="1" fill="none" stroke="{pal["red"]}" stroke-width=".7"/>'
        )
        doc.text("mono", 0, 5, "OFF THE RECORD", 12.5, pal["red"], anchor="middle", letter_spacing=1.4)
        doc.body.append("</g>")

    # Bottom stat row + link / private footer (auto-fitted within x=20..470)
    doc.rule_h(20, 470, 340, sw=1)
    sep_chip = " · "
    val_sz, lab_sz = 12.0, 10.8
    def _chips_w(vs: float, ls: float) -> float:
        tot = 0.0
        for idx, (val, lab) in enumerate(art["chips"]):
            tot += tc.measure("mono", f"{val} ", vs)
            tot += tc.measure("mono", lab.upper() + (sep_chip if idx < len(art["chips"]) - 1 else ""), ls)
        return tot
    while _chips_w(val_sz, lab_sz) > 450.0 and val_sz > 9.5:
        val_sz -= 0.5
        lab_sz -= 0.5
    cx = 20.0
    for idx, (val, lab) in enumerate(art["chips"]):
        chip_s = f"{val} "
        doc.text("mono", cx, 360, chip_s, val_sz, pal["ink"])
        cx += tc.measure("mono", chip_s, val_sz)
        lab_s = lab.upper() + (sep_chip if idx < len(art["chips"]) - 1 else "")
        doc.text("mono", cx, 360, lab_s, lab_sz, pal["muted"])
        cx += tc.measure("mono", lab_s, lab_sz)

    if art["private"]:
        doc.text("italic", 470, 385, "Private repo · ask me in interview", 12.5, pal["muted"], anchor="end")
    else:
        doc.text("body700", 470, 385, "Continued on GitHub →", 12.5, pal["red"], anchor="end")

    return doc.render(), alt


def render_markets(tc: TypeCase, data: dict, snap: dict, pal: dict) -> tuple[str, str]:
    w, h = 490, 260
    weeks_12_info = _complete_12_weeks(data["calendar"], snap["today_date"])
    totals_12 = [tot for _, _, tot in weeks_12_info]
    last_val = totals_12[-1]
    high_val = max(totals_12)
    peak_val = high_val or 1
    avg_val = round(sum(totals_12) / len(totals_12))
    top3 = snap["lang_shares"][:3]
    top3_alt = ", ".join(f"{n} {s:.1f}%" for n, s in top3)
    alt = (
        f"Markets: KRMA 12-week contribution index across 12 complete weeks "
        f"(latest complete week {last_val}, 12-week average {avg_val}, 12-week high {high_val}). "
        f"Top movers: {top3_alt}."
    )

    doc = SvgDoc(tc, w, h, alt, pal)
    doc.box(0.5, 0.5, w - 1, h - 1, sw=1)
    doc.css_extra.append("@keyframes krmaLine{from{stroke-dashoffset:700}to{stroke-dashoffset:0}}")
    doc.defs.append(
        f'<pattern id="mhd" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<circle cx="2.5" cy="2.5" r="1.05" fill="{pal["halftone"]}" fill-opacity=".22"/></pattern>'
    )

    doc.text("body700", 18, 23, "MARKETS", 12, pal["red"], letter_spacing=1.4)
    doc.text("mono", 472, 23, f"KRMA 12W INDEX · HIGH {high_val}", 10.5, pal["muted"], anchor="end")
    doc.rule_h(18, 472, 31, sw=1)

    # Chart box x=22..420, y=45..127 (room on right for avg {n} and last-point value)
    x0, x1 = 22.0, 420.0
    y_top, y_bot = 45.0, 127.0
    plot_span = y_bot - y_top - 6.0
    doc.rule_h(x0, x1, y_top, sw=0.4)
    doc.rule_h(x0, x1, (y_top + y_bot) / 2, sw=0.4)
    doc.rule_h(x0, x1, y_bot, sw=0.9)

    pts: list[tuple[float, float]] = []
    for i, val in enumerate(totals_12):
        px_i = x0 + i * ((x1 - x0) / 11.0)
        py_i = y_bot - (val / peak_val) * plot_span
        pts.append((px_i, py_i))

    line_d = "M " + " L ".join(f"{px_i:.1f} {py_i:.1f}" for px_i, py_i in pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y_bot:.1f} L {pts[0][0]:.1f} {y_bot:.1f} Z"
    doc.body.append(f'<path d="{area_d}" fill="url(#mhd)"/>')

    # Dashed red 12-week average line
    avg_y = y_bot - (avg_val / peak_val) * plot_span
    doc.body.append(
        f'<line x1="{_num(x0)}" y1="{avg_y:.1f}" x2="{_num(x1)}" y2="{avg_y:.1f}" '
        f'stroke="{pal["red"]}" stroke-width="1.2" stroke-dasharray="4 3"/>'
    )

    doc.body.append(
        f'<path d="{line_d}" fill="none" stroke="{pal["ink"]}" stroke-width="2" '
        f'stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="700" '
        f'style="animation:krmaLine 1.6s ease-out both"/>'
    )
    lx, ly = pts[-1]
    doc.body.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="{pal["red"]}"/>')

    last_lbl_y = max(y_top + 9.0, min(y_bot + 3.0, ly + 3.5))
    avg_lbl_y = max(y_top + 9.0, min(y_bot + 3.0, avg_y + 3.5))
    if abs(avg_lbl_y - last_lbl_y) < 13.0:
        if avg_y <= ly:
            avg_lbl_y = max(y_top + 8.0, last_lbl_y - 13.0)
        else:
            avg_lbl_y = min(y_bot + 4.0, last_lbl_y + 13.0)

    doc.text("mono", x1 + 7, avg_lbl_y, f"avg {avg_val}", 10, pal["red"])
    doc.text("mono", lx + 7, last_lbl_y, f"{last_val}", 11.5, pal["red"])

    w0_s = f"{weeks_12_info[0][0].day} {weeks_12_info[0][0].strftime('%b').upper()}"
    w11_e = f"{weeks_12_info[-1][1].day} {weeks_12_info[-1][1].strftime('%b').upper()}"
    doc.text("mono", x0, 140, w0_s, 9, pal["muted"])
    doc.text("mono", x1, 140, f"THROUGH {w11_e}", 9, pal["muted"], anchor="end")

    # TOP MOVERS table
    doc.rule_h(18, 472, 148, sw=0.8)
    doc.text("body700", 18, 165, "TOP MOVERS · PUBLIC CODE SHARE", 10.5, pal["muted"], letter_spacing=1.1)
    doc.rule_h(18, 472, 172, sw=0.6)

    ry = 191.0
    for idx, (lang, share) in enumerate(top3):
        d_str, d_dir = _fmt_delta_pp(snap["lang_deltas"].get(lang))
        d_col = pal["green"] if d_dir == "up" else (pal["red"] if d_dir == "down" else pal["muted"])
        doc.text("mono", 18, ry, f"{idx+1}.", 11.5, pal["muted"])
        doc.text("body700", 38, ry, lang, 13.5, pal["ink"])
        # Proportion bar
        bar_w = max(4.0, (share / 100.0) * 160.0)
        doc.body.append(
            f'<rect x="175" y="{_num(ry-8.5)}" width="{bar_w:.1f}" height="7" fill="{pal["ink"]}" fill-opacity=".28"/>'
        )
        doc.text("mono", 398, ry, f"{share:.1f}%", 12, pal["ink"], anchor="end")
        doc.text("mono", 472, ry, d_str, 11.5, d_col, anchor="end")
        ry += 24.0

    return doc.render(), alt


def render_letters(tc: TypeCase, data: dict, pal: dict) -> tuple[str, str]:
    w, h = 490, 260
    letters = data.get("letters") or []
    if letters:
        alt = f"Letters to the Editor: {len(letters)} open reader letter(s), newest from @{letters[0]['login']}."
    else:
        alt = "Letters to the Editor: No letters yet. Be the first to write in."

    doc = SvgDoc(tc, w, h, alt, pal)
    doc.box(0.5, 0.5, w - 1, h - 1, sw=1)
    doc.text("body700", 18, 23, "LETTERS TO THE EDITOR", 12, pal["red"], letter_spacing=1.4)
    doc.rule_h(18, 472, 31, sw=1)

    if not letters:
        doc.text("head900", 245, 96, "“ ”", 34, pal["muted"], anchor="middle", opacity="0.45")
        doc.text("italic", 245, 132, "No letters yet. Be the first to write in.", 16, pal["ink"], anchor="middle")
    else:
        ly = 54.0
        max_per = 1 if len(letters) == 3 else 2
        for idx, item in enumerate(letters[:3]):
            q_lines = tc.wrap("italic", f"“{item['quote']}”", 12.8, 448.0, max_lines=max_per)
            for ln in q_lines:
                doc.text("italic", 18, ly, ln, 12.8, pal["ink"])
                ly += 16.0
            doc.text("mono", 472, ly, f"— @{item['login']}", 11, pal["muted"], anchor="end")
            ly += 14.0
            if idx < len(letters[:3]) - 1 and ly < 206:
                doc.rule_h(18, 472, ly - 5, sw=0.4)
                ly += 8.0

    doc.rule_h(18, 472, 224, sw=0.8)
    doc.text("body700", 472, 245, "Write to the editor: open an issue →", 12.5, pal["red"], anchor="end")
    return doc.render(), alt


def render_classifieds(tc: TypeCase, pal: dict) -> tuple[str, str]:
    w, h = 490, 200
    alt = (
        "Classifieds: Situation Wanted — Data analyst & AI builder in Goa, India (" + CONTACT + "). "
        "Corrections — 55% accuracy reported as 55%; $3.4M projection labelled a projection."
    )
    doc = SvgDoc(tc, w, h, alt, pal)
    doc.box(0.5, 0.5, w - 1, h - 1, sw=1)
    doc.text("body700", 16, 22, "CLASSIFIEDS & NOTICES", 12, pal["red"], letter_spacing=1.4)
    doc.rule_h(16, 474, 30, sw=1)

    # Ad (a): SITUATION WANTED
    doc.box(16, 39, 223, 147, sw=0.9)
    doc.text("mono", 24, 55, "SITUATION WANTED", 10.5, pal["ink"], letter_spacing=0.8)
    doc.rule_h(24, 231, 61, sw=0.5)
    ad_a = (
        "Data analyst & AI builder. Market-research analytics, ML, agent tooling. "
        "Python · React · SQL. Based in Goa, India. Reply: " + CONTACT
    )
    for i, ln in enumerate(tc.wrap("body", ad_a, 11.8, 207.0, max_lines=6)):
        doc.text("body", 24, 78 + i * 16.2, ln, 11.8, pal["ink"])

    # Ad (b): CORRECTIONS (exact facts from "How I think" table)
    doc.box(251, 39, 223, 147, sw=0.9)
    doc.text("mono", 259, 55, "CORRECTIONS", 10.5, pal["red"], letter_spacing=0.8)
    doc.rule_h(259, 466, 61, sw=0.5)
    ad_b = (
        "Standing policy: 55% accuracy is reported as 55%. A $3.4M projection is "
        "labelled a projection. Columns that leak the answer are dropped first."
    )
    for i, ln in enumerate(tc.wrap("body", ad_b, 11.8, 207.0, max_lines=6)):
        doc.text("body", 259, 78 + i * 16.2, ln, 11.8, pal["ink"])

    return doc.render(), alt


def render_colophon(tc: TypeCase, snap: dict, pal: dict) -> tuple[str, str]:
    w, h = 1000, 120
    hhmm = snap["now_ist"].strftime("%H:%M")
    copy = (
        f"COLOPHON — This paper is set in UnifrakturMaguntia, Playfair Display, "
        f"Libre Caslon and IBM Plex Mono, printed daily at {hhmm} IST by a GitHub Action, "
        f"typeset by Python into SVG. No JavaScript was harmed."
    )
    alt = copy
    doc = SvgDoc(tc, w, h, alt, pal)

    # Double rule above
    doc.rule_h(24, 976, 16, sw=2.5)
    doc.rule_h(24, 976, 22, sw=0.9)

    lines = tc.wrap("italic", copy, 13.5, 860.0, max_lines=2)
    cy = 52.0
    for ln in lines:
        doc.text("italic", 500, cy, ln, 13.5, pal["ink"], anchor="middle")
        cy += 21.0

    doc.rule_h(340, 660, 88, sw=0.6)
    doc.text(
        "mono",
        500,
        105,
        f"THE KARMA TIMES · EDITION No. {snap['edition_no']} · GOA, INDIA · {CONTACT}",
        10.5,
        pal["muted"],
        anchor="middle",
        letter_spacing=0.8,
    )
    return doc.render(), alt


# ---------------------------------------------------------------------------
# Puzzle generator, Archive manager, README.md & preview.html builders
# ---------------------------------------------------------------------------

def build_daily_puzzle(data: dict, snap: dict) -> tuple[str, str]:
    weeks = data["calendar"]["weeks"]
    peak_day_date, peak_day_cnt = "2025-08-09", 0
    for wk in weeks:
        for d in wk.get("contributionDays", []):
            if int(d["contributionCount"]) >= peak_day_cnt:
                peak_day_cnt = int(d["contributionCount"])
                peak_day_date = d["date"]

    top_lang, top_share = snap["lang_shares"][0] if snap["lang_shares"] else ("Python", 100.0)
    second_lang, second_share = snap["lang_shares"][1] if len(snap["lang_shares"]) > 1 else ("Python", 0.0)

    # Check if real non-zero language deltas exist this week
    gainers = [(l, d) for l, d in snap["lang_deltas"].items() if d is not None and d > 0]
    gainers.sort(key=lambda kv: -kv[1])
    if gainers:
        q0 = "Which language gained the most byte share in public repositories this week?"
        a0 = f"**{gainers[0][0]}** (+{gainers[0][1]:.1f} percentage points vs last week)."
    else:
        q0 = "Which language holds the largest byte share across public non-fork repositories today, and by what margin over #2?"
        a0 = f"**{top_lang}** at **{top_share:.1f}%**, ahead of **{second_lang}** ({second_share:.1f}%) by **{top_share - second_share:.1f} percentage points**."

    puzzles = [
        (q0, a0),
        (
            "What was the busiest single day on the 12-month contribution calendar shown in Fig. 1?",
            f"**{peak_day_date}** with **{peak_day_cnt} contributions** in a single day (out of {snap['contribs_365']} across the year).",
        ),
        (
            "Across the public Quant Terminal and CLV articles, why is 55% directional accuracy printed alongside R² 0.68?",
            "Because equity return direction after the Tata Motors demerger is noisy (~**55%** best accuracy across 23 notebooks), whereas cross-sectional customer lifetime value across **9,134** customers reaches **R² 0.68** — both numbers are reported without cherry-picking.",
        ),
        (
            f"How many days has The Karma Times been counting editions since account creation on 9 August 2025?",
            f"Today is **Edition No. {snap['edition_no']}** ({snap['edition_no'] - 1} days elapsed since 2025-08-09).",
        ),
        (
            "How many weekly contributions were logged at the 12-week peak on the Markets index chart?",
            f"**{max(tot for _, _, tot in _complete_12_weeks(data['calendar'], snap['today_date']))} contributions** in a single Monday–Sunday week.",
        ),
    ]
    return puzzles[snap["edition_no"] % len(puzzles)]


def update_archive(out_times_dir: Path, today_iso: str) -> list[str]:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(out_times_dir / "lead-day.svg", ARCHIVE_DIR / f"{today_iso}.svg")
    svgs = sorted(ARCHIVE_DIR.glob("*.svg"), key=lambda p: p.stem, reverse=True)
    for old in svgs[60:]:
        old.unlink()
    kept = [p.stem for p in svgs[:60]]

    lines = [
        "# Back issues of The Karma Times",
        "",
        "Front-page lead dispatches archived daily at press time (newest 60 issues kept).",
        "",
    ]
    for d_str in kept:
        lines.append(f"- [{d_str}]({d_str}.svg)")
    lines.append("")
    (ARCHIVE_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return kept


def _pic(slug: str, alt: str, width: str = "100%") -> str:
    return (
        "<picture>\n"
        f'  <source media="(prefers-color-scheme: dark)" srcset="assets/times/{slug}-night.svg">\n'
        f'  <img src="assets/times/{slug}-day.svg" width="{width}" alt="{esc(alt)}">\n'
        "</picture>"
    )


def generate_readme(data: dict, snap: dict, alts: dict[str, str], archive_dates: list[str]) -> str:
    lead_repo = (data["commits"][0]["repo"] if data.get("commits") else USER)
    lead_url = f"https://github.com/{USER}/{lead_repo}"
    letter_url = f"https://github.com/{USER}/{USER}/issues/new?template=letter.yml"

    # Two-column grid of 6 articles inside <p align="center"> with width="49%"
    art_blocks = []
    for art in ARTICLES:
        slug = art["slug"]
        pic = _pic(slug, alts[slug], width="49%")
        if art["url"]:
            art_blocks.append(f'  <a href="{art["url"]}">{pic}</a>')
        else:
            art_blocks.append(f"  {pic}")

    puzzle_q, puzzle_a = build_daily_puzzle(data, snap)
    puzzle_a_html = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", puzzle_a)
    recent_7 = archive_dates[:7]
    back_links = " · ".join(f'<a href="archive/{d}.svg">{d}</a>' for d in recent_7) if recent_7 else "First issue printed today."

    return f"""{_pic("masthead", alts["masthead"], "100%")}

{_pic("ticker", alts["ticker"], "100%")}

<p align="center">
  <a href="{lead_url}">
{_pic("lead", alts["lead"], "100%")}
  </a>
</p>

<p align="center">
{chr(10).join(art_blocks[:2])}
</p>
<p align="center">
{chr(10).join(art_blocks[2:4])}
</p>
<p align="center">
{chr(10).join(art_blocks[4:6])}
</p>

<p align="center">
  {_pic("markets", alts["markets"], "49%")}
  <a href="{letter_url}">{_pic("letters", alts["letters"], "49%")}</a>
</p>

<table>
  <tr>
    <td width="52%" valign="top">
{_pic("classifieds", alts["classifieds"], "100%")}
    </td>
    <td width="48%" valign="top">
      <p align="center">{_pic("editor", "Halftone portrait of the editor, Tuhin Bhattacharya, printed in dots from a photo by scripts/portrait.py", "220")}</p>
      <b>📮 Newsroom Desk &amp; Inquiries</b><br><br>
      <b>Direct wire:</b> <a href="mailto:{CONTACT}"><code>{CONTACT}</code></a><br>
      <b>Letters column:</b> <a href="{letter_url}">Submit a 140-character letter →</a><br>
      <b>Looking for:</b> Data analyst, analytics engineering, or AI engineering roles where the analysis ends in a real decision.<br>
      <sub><b>Ask me about:</b> <code>avoiding data leakage</code> · <code>why 55% accuracy can still matter</code> · <code>LSTM uncertainty with MC-dropout</code> · <code>turning models into customer segments</code> · <code>wiring LLM agents into analysis workflows</code></sub>
    </td>
  </tr>
</table>

{_pic("colophon", alts["colophon"], "100%")}

<details>
  <summary><b>📰 How is this paper printed?</b></summary>
  <br>
  Every morning at <b>02:00 UTC (07:30 IST)</b> — and whenever a reader opens or edits a letter issue — <a href=".github/workflows/press.yml"><code>.github/workflows/press.yml</code></a> runs <a href="scripts/press.py"><code>scripts/press.py</code></a> on Python 3.12:
  <ol>
    <li><b>Live wire fetch:</b> Pulls GitHub GraphQL (<code>contributionCalendar</code>) + REST (repositories, byte-level language shares, commit dispatches, sanitized <code>letter</code> issues) + Open-Meteo live Goa weather via standard-library <code>urllib</code>.</li>
    <li><b>Hot-metal SVG typesetting:</b> Measures exact glyph advance widths via <code>fontTools</code>, wraps headlines, justifies two-column body copy with per-line <code>word-spacing</code>, subsets OFL fonts (UnifrakturMaguntia, Playfair Display, Libre Caslon, IBM Plex Mono) to used glyphs only as embedded base64 WOFF, and composites SVG <code>feTurbulence</code> paper grain.</li>
    <li><b>Day &amp; Night editions:</b> Prints 13 pieces × 2 palettes and binds them with HTML <code>&lt;picture&gt;</code> media queries so GitHub automatically serves newsprint paper in light mode and dark broadsheet ink in dark mode — zero JavaScript, zero external requests.</li>
  </ol>
</details>

<details>
  <summary><b>🧩 Today’s puzzle</b></summary>
  <br>
  {puzzle_q}
  <br><br>
  <details>
    <summary>Show answer</summary>
    <p>{puzzle_a_html}</p>
  </details>
</details>

<details>
  <summary><b>🗞️ Back issues</b></summary>
  <br>
  Full front-page lead archive (up to 60 editions): <a href="archive/README.md"><b>archive/README.md</b></a><br>
  Recent editions: {back_links}
</details>
"""


def generate_preview_html(data: dict, snap: dict, alts: dict[str, str], archive_dates: list[str], asset_rel: str = "assets/times") -> str:
    lead_repo = (data["commits"][0]["repo"] if data.get("commits") else USER)
    lead_url = f"https://github.com/{USER}/{lead_repo}"
    letter_url = f"https://github.com/{USER}/{USER}/issues/new?template=letter.yml"
    puzzle_q, puzzle_a = build_daily_puzzle(data, snap)
    puzzle_a_html = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", puzzle_a)
    back_links = " · ".join(f'<a href="archive/{d}.svg">{d}</a>' for d in archive_dates[:7])

    def edition_col(mode: str) -> str:
        bg = "#ffffff" if mode == "day" else "#0d1117"
        fg = "#1f2328" if mode == "day" else "#e6edf3"
        bdr = "#d0d7de" if mode == "day" else "#30363d"
        code_bg = "#f6f8fa" if mode == "day" else "#161b22"
        link_c = "#0969da" if mode == "day" else "#58a6ff"

        def img(slug: str, w_pct: str) -> str:
            return f'<img src="{asset_rel}/{slug}-{mode}.svg" style="width:{w_pct};height:auto;vertical-align:top" alt="{esc(alts[slug])}">'

        arts_html = []
        for row in (ARTICLES[0:2], ARTICLES[2:4], ARTICLES[4:6]):
            row_parts = []
            for art in row:
                im = img(art["slug"], "49%")
                row_parts.append(f'<a href="{art["url"]}">{im}</a>' if art["url"] else im)
            arts_html.append(f'<p style="text-align:center;margin:10px 0">{" ".join(row_parts)}</p>')

        return f"""
        <div class="col" style="background:{bg};color:{fg};border:1px solid {bdr};--link:{link_c};--bdr:{bdr};--cbg:{code_bg}">
          <div class="badge">{mode.upper()} EDITION ({bg} GitHub canvas · 1000px)</div>
          <p style="margin:0 0 8px 0">{img("masthead", "100%")}</p>
          <p style="margin:0 0 10px 0">{img("ticker", "100%")}</p>
          <p style="margin:0 0 12px 0"><a href="{lead_url}">{img("lead", "100%")}</a></p>
          {''.join(arts_html)}
          <p style="text-align:center;margin:12px 0">
            {img("markets", "49%")}
            <a href="{letter_url}">{img("letters", "49%")}</a>
          </p>
          <table style="width:100%;border-collapse:collapse;margin:12px 0;border:1px solid {bdr}">
            <tr>
              <td style="width:52%;vertical-align:top;padding:10px;border-right:1px solid {bdr}">
                {img("classifieds", "100%")}
              </td>
              <td style="width:48%;vertical-align:top;padding:12px;font-size:14px;line-height:1.5">
                <b>📮 Newsroom Desk &amp; Inquiries</b><br><br>
                <b>Direct wire:</b> <a href="mailto:{CONTACT}"><code>{CONTACT}</code></a><br>
                <b>Letters column:</b> <a href="{letter_url}">Submit a 140-character letter →</a><br>
                <b>Looking for:</b> Data analyst, analytics engineering, or AI engineering roles where the analysis ends in a real decision.<br>
                <small><b>Ask me about:</b> <code>avoiding data leakage</code> · <code>why 55% accuracy can still matter</code> · <code>LSTM uncertainty with MC-dropout</code> · <code>turning models into customer segments</code> · <code>wiring LLM agents into analysis workflows</code></small>
              </td>
            </tr>
          </table>
          <p style="margin:12px 0">{img("colophon", "100%")}</p>
          <details open style="border-top:1px solid {bdr};padding:8px 0">
            <summary><b>📰 How is this paper printed?</b></summary>
            <p style="font-size:13px;line-height:1.5">Daily 02:00 UTC (07:30 IST) GitHub Action runs <code>scripts/press.py</code>, typesets live GitHub + Open-Meteo data into subset-WOFF SVGs, and swaps Day/Night editions via <code>&lt;picture&gt;</code>.</p>
          </details>
          <details open style="border-top:1px solid {bdr};padding:8px 0">
            <summary><b>🧩 Today’s puzzle</b></summary>
            <p style="font-size:13px">{puzzle_q}</p>
            <details><summary style="font-size:13px">Show answer</summary><p style="font-size:13px">{puzzle_a_html}</p></details>
          </details>
          <details style="border-top:1px solid {bdr};padding:8px 0">
            <summary><b>🗞️ Back issues</b></summary>
            <p style="font-size:13px"><a href="archive/README.md"><b>archive/README.md</b></a> · {back_links}</p>
          </details>
        </div>"""

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>The Karma Times — Day &amp; Night Edition Proof Sheet</title>
  <style>
    body {{ margin: 0; padding: 24px; background: #1e222a; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .wrap {{ display: flex; gap: 28px; align-items: flex-start; justify-content: center; min-width: 2080px; }}
    .col {{ width: 1000px; box-sizing: border-box; padding: 24px; border-radius: 8px; }}
    .badge {{ font-family: monospace; font-size: 12px; letter-spacing: 1px; margin-bottom: 12px; opacity: 0.7; }}
    a {{ color: var(--link); text-decoration: none; }}
    code {{ background: var(--cbg); padding: 2px 5px; border-radius: 4px; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="wrap">
    {edition_col("day")}
    {edition_col("night")}
  </div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Print The Karma Times SVG editions and README.")
    parser.add_argument("--dry-run", action="store_true", help="Write outputs into out-preview/ without touching live files.")
    parser.add_argument("--offline", action="store_true", help="Use data/sample.json instead of live network calls.")
    args = parser.parse_args()

    sample_path = DATA_DIR / "sample.json"
    if args.offline:
        if not sample_path.exists():
            raise SystemExit(f"[ERROR] Offline mode requested, but {sample_path} does not exist.")
        data = json.loads(sample_path.read_text(encoding="utf-8"))
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
        if not token:
            raise SystemExit("[ERROR] GH_TOKEN environment variable is required for live mode (or pass --offline).")
        data = fetch_all_live(token)
        if not args.dry_run:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            sample_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    now_ist = dt.datetime.now(IST)
    snap = compute_snapshot_and_deltas(data, now_ist, update_history=not args.dry_run)
    tc = TypeCase(FONTS_DIR)

    if args.dry_run:
        out_root = ROOT / "out-preview"
        times_dir = out_root / "assets" / "times"
    else:
        out_root = ROOT
        times_dir = ROOT / "assets" / "times"
    times_dir.mkdir(parents=True, exist_ok=True)

    alts: dict[str, str] = {}
    pieces = [
        ("masthead", lambda pal: render_masthead(tc, data, snap, pal)),
        ("ticker", lambda pal: render_ticker(tc, snap, pal)),
        ("lead", lambda pal: render_lead(tc, data, snap, pal)),
        *[
            (art["slug"], (lambda a: lambda pal: render_article(tc, a, pal))(art))
            for art in ARTICLES
        ],
        ("markets", lambda pal: render_markets(tc, data, snap, pal)),
        ("letters", lambda pal: render_letters(tc, data, pal)),
        ("classifieds", lambda pal: render_classifieds(tc, pal)),
        ("colophon", lambda pal: render_colophon(tc, snap, pal)),
    ]

    for slug, fn in pieces:
        for mode in ("day", "night"):
            svg_str, alt_str = fn(PALETTES[mode])
            (times_dir / f"{slug}-{mode}.svg").write_text(svg_str, encoding="utf-8")
            if mode == "day":
                alts[slug] = alt_str

    if args.dry_run:
        archive_dates = [snap["today_iso"]]
        (out_root / "README.md").write_text(generate_readme(data, snap, alts, archive_dates), encoding="utf-8")
        (out_root / "preview.html").write_text(
            generate_preview_html(data, snap, alts, archive_dates, asset_rel="assets/times"),
            encoding="utf-8",
        )
    else:
        archive_dates = update_archive(times_dir, snap["today_iso"])
        (ROOT / "README.md").write_text(generate_readme(data, snap, alts, archive_dates), encoding="utf-8")
        (ROOT / "preview.html").write_text(
            generate_preview_html(data, snap, alts, archive_dates, asset_rel="assets/times"),
            encoding="utf-8",
        )

    print(
        f"[OK] Edition No. {snap['edition_no']} ({snap['today_iso']}) — "
        f"{len(pieces)*2} SVGs written to {times_dir.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
