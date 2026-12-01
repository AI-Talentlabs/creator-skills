"""Shared, standard-library helpers for the CreatorSkills analytics reports.

Reads CSV exports, does the arithmetic and draws self-contained SVG charts in one HTML page.
Nothing is uploaded and no package is installed. Every analytics skill ships an identical copy
of this file next to its own script; keep all copies byte-for-byte the same.
"""
from __future__ import annotations

import csv
import html
import io
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

INK, MUTED, GRID, BG = "#1f2328", "#59636e", "#d8dee4", "#ffffff"
BLUE, ORANGE, GREEN, PINK, SKY, YELLOW = "#0072b2", "#d55e00", "#009e73", "#cc79a7", "#56b4e9", "#e69f00"
PALETTE = (BLUE, ORANGE, GREEN, PINK, SKY, YELLOW)
MISSING = {"", "-", "—", "–", "n/a", "na", "null", "none"}
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


class DataError(ValueError):
    """Input the report cannot use; the message says what to fix."""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", name.lower()).strip()


def read_csv(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    raw = Path(path).read_bytes()
    if len(raw) > 20_000_000:
        raise DataError(f"{path}: file is over 20 MB; export a shorter date range")
    text = raw.decode("utf-8-sig", errors="replace")
    first = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=first.count) if any(d in first for d in ",;\t") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    rows = [r for r in rows if any(cell.strip() for cell in r)]
    if len(rows) < 2:
        raise DataError(f"{path}: needs a header row and at least one data row")
    header = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if r and norm(r[0]) in {"total", "totals", "grand total"}:
            continue
        out.append({h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(header)})
    if not out:
        raise DataError(f"{path}: no data rows after removing totals")
    return header, out


def find_col(header: list[str], aliases: tuple[str, ...], override: str | None = None,
             required: bool = True, what: str = "column") -> str | None:
    if override:
        for h in header:
            if h == override or norm(h) == norm(override):
                return h
        raise DataError(f"no column named {override!r}; columns are: {', '.join(header)}")
    by_norm = {norm(h): h for h in header}
    for alias in aliases:
        if alias in by_norm:
            return by_norm[alias]
    loose = {norm(h).replace("%", "").strip(): h for h in header}
    for alias in aliases:
        if norm(alias).replace("%", "").strip() in loose:
            return loose[norm(alias).replace("%", "").strip()]
    if required:
        raise DataError(f"could not find the {what} column (tried {', '.join(aliases)}); "
                        f"columns are: {', '.join(header)}. Name it with the matching --*-col option")
    return None


def num(value: str | None) -> float | None:
    if value is None:
        return None
    s = value.strip().replace("\u00a0", "").replace(" ", "")
    if s.lower() in MISSING:
        return None
    mult = 1.0
    if s[-1:].lower() in "km" and len(s) > 1 and re.fullmatch(r"[\d.,]+[kKmM]", s):
        mult = 1_000.0 if s[-1].lower() == "k" else 1_000_000.0
        s = s[:-1]
    s = s.rstrip("%").replace(",", "")
    try:
        v = float(s) * mult
    except ValueError:
        raise DataError(f"{value!r} is not a number") from None
    if not math.isfinite(v):
        raise DataError(f"{value!r} is not a finite number")
    return v


def moment_minute(value: str) -> int | None:
    """Minute past the hour of an ISO time, for ordering posts published in the same hour."""
    m = re.match(r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:(\d{2})", value.strip())
    return int(m.group(1)) if m else None


def parse_when(value: str, utc_offset: float | None = None) -> tuple[date, int | None]:
    """Return (day, hour or None). ISO dates/times and month-name dates such as 'Nov 3, 2026'."""
    s = value.strip()
    if not s:
        raise DataError("empty date")
    iso = re.sub(r"([T ])(\d):", r"\g<1>0\2:", s.replace("Z", "+00:00"), count=1)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return date.fromisoformat(s), None
    if re.match(r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}", s):
        try:
            dt = datetime.fromisoformat(iso if "T" in iso else iso.replace(" ", "T", 1))
        except ValueError:
            raise DataError(f"{value!r} is not a valid date and time") from None
        if dt.tzinfo is not None and utc_offset is not None:
            dt = dt.astimezone(timezone(timedelta(hours=utc_offset)))
        return dt.date(), dt.hour
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s) or None
    if m:
        mon, day, year = MONTHS.get(m.group(1).lower()), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3})[a-z]*\.?,? (\d{4})", s)
        mon, day, year = (MONTHS.get(m.group(2).lower()), int(m.group(1)), int(m.group(3))) if m else (None, 0, 0)
    if mon:
        try:
            return date(year, mon, day), None
        except ValueError:
            pass
    raise DataError(f"{value!r} is not a date this report reads; use YYYY-MM-DD, "
                    f"YYYY-MM-DD HH:MM or 'Nov 3, 2026'")


def median(values: list[float]) -> float | None:
    v = sorted(values)
    if not v:
        return None
    mid = len(v) // 2
    return v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2


def quantile(values: list[float], q: float) -> float | None:
    v = sorted(values)
    if not v:
        return None
    pos = (len(v) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def ratio(top: float | None, bottom: float | None) -> float | None:
    return None if top is None or not bottom else top / bottom


def fmt(v: float | None, digits: int = 1) -> str:
    if v is None:
        return "n/a"
    a = abs(v)
    for size, unit, suffix in ((1e9, 1e9, "B"), (1e6, 1e6, "M"), (1e4, 1e3, "K")):
        if a >= size:
            return f"{v / unit:.{digits}f}".rstrip("0").rstrip(".") + suffix
    return f"{v:,.0f}" if a >= 100 or float(v).is_integer() else f"{v:,.{digits}f}"


def pct(v: float | None, digits: int = 1) -> str:
    return "n/a" if v is None else f"{v * 100:.{digits}f}%"


def signed(v: float | None, unit: str = "") -> str:
    if v is None:
        return "n/a"
    return ("+" if v > 0 else "") + (fmt(v) if not unit else f"{v:.1f}") + unit


def nice_ticks(lo: float, hi: float, count: int = 5) -> list[float]:
    if hi <= lo:
        hi = lo + 1
    step = 10 ** math.floor(math.log10((hi - lo) / count))
    for m in (1, 2, 2.5, 5, 10):
        if (hi - lo) / (step * m) <= count:
            step *= m
            break
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while t <= hi + step * 1e-9:
        ticks.append(round(t, 10))
        t += step
    if ticks[-1] < hi:
        ticks.append(round(t, 10))
    return ticks


def _svg(width: int, height: int, label: str, body: list[str]) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="100%" '
            f'role="img" aria-label="{esc(label)}" font-family="system-ui, -apple-system, Segoe UI, sans-serif" '
            f'font-size="12"><title>{esc(label)}</title><rect width="{width}" height="{height}" fill="{BG}"/>'
            + "".join(body) + "</svg>")


def line_chart(series: list[dict], *, label: str, x_fmt=lambda x: fmt(x), y_fmt=lambda y: fmt(y),
               y_min: float | None = 0, marks: list[tuple[float, str]] = (), width: int = 720,
               height: int = 280) -> str:
    """series: dicts with name, points [(x, y or None)], optional color, kind ('line'|'bar'), dashed."""
    pts = [(x, y) for s in series for x, y in s["points"] if y is not None]
    if not pts:
        raise DataError(f"nothing to plot for {label}")
    left, right, top, bottom = 58, 16, 18 + (18 if len(series) > 1 else 0), 34
    xs = [x for x, _ in pts]
    x0, x1 = min(xs), max(xs)
    bars = any(s.get("kind") == "bar" for s in series)
    if bars or x0 == x1:
        x0, x1 = x0 - 0.5, x1 + 0.5
    lo = min(y for _, y in pts) if y_min is None else min(y_min, min(y for _, y in pts))
    ticks = nice_ticks(lo, max(y for _, y in pts))
    y0, y1 = ticks[0], ticks[-1]
    pw, ph = width - left - right, height - top - bottom
    sx = lambda x: left + (x - x0) / (x1 - x0) * pw
    sy = lambda y: top + ph - (y - y0) / (y1 - y0) * ph
    body = []
    for t in ticks:
        body.append(f'<line x1="{left}" x2="{width - right}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" stroke="{GRID}"/>'
                    f'<text x="{left - 6}" y="{sy(t) + 4:.1f}" text-anchor="end" fill="{MUTED}">{esc(y_fmt(t))}</text>')
    for xt in nice_ticks(min(xs), max(xs), 6) if not callable(getattr(x_fmt, "ticks", None)) else x_fmt.ticks(min(xs), max(xs)):
        if min(xs) - 1e-9 <= xt <= max(xs) + 1e-9:
            body.append(f'<text x="{sx(xt):.1f}" y="{height - 12}" text-anchor="middle" fill="{MUTED}">{esc(x_fmt(xt))}</text>')
    nbar = max(1, sum(1 for s in series if s.get("kind") == "bar"))
    bw = max(1.0, pw / max(1, len({x for x, _ in pts})) * 0.8 / nbar)
    bi = 0
    for i, s in enumerate(series):
        color = s.get("color") or PALETTE[i % len(PALETTE)]
        if s.get("kind") == "bar":
            for x, y in s["points"]:
                if y is None:
                    continue
                h = abs(sy(y) - sy(max(y0, 0)))
                yy = min(sy(y), sy(max(y0, 0)))
                body.append(f'<rect x="{sx(x) - bw * nbar / 2 + bw * bi:.1f}" y="{yy:.1f}" width="{bw:.1f}" '
                            f'height="{h:.1f}" fill="{color}" opacity="0.75"><title>{esc(x_fmt(x))}: '
                            f'{esc(y_fmt(y))}</title></rect>')
            bi += 1
            continue
        path, pen = [], "M"
        for x, y in s["points"]:
            if y is None:
                pen = "M"
                continue
            path.append(f"{pen}{sx(x):.1f},{sy(y):.1f}")
            pen = "L"
        dash = ' stroke-dasharray="6 4"' if s.get("dashed") else ""
        body.append(f'<path d="{" ".join(path)}" fill="none" stroke="{color}" stroke-width="2.5" '
                    f'stroke-linejoin="round"{dash}/>')
        if len([1 for _, y in s["points"] if y is not None]) <= 40:
            for x, y in s["points"]:
                if y is not None:
                    body.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3" fill="{color}">'
                                f'<title>{esc(x_fmt(x))}: {esc(y_fmt(y))}</title></circle>')
    for n, (x, text) in enumerate(marks):
        if x0 <= x <= x1:
            ty = top + 12 + (n % 3) * 14
            body.append(f'<line x1="{sx(x):.1f}" x2="{sx(x):.1f}" y1="{top}" y2="{top + ph}" stroke="{ORANGE}" '
                        f'stroke-dasharray="3 3"/><text x="{sx(x) + 4:.1f}" y="{ty}" fill="{ORANGE}" '
                        f'font-weight="600">{esc(text)}</text>')
    if len(series) > 1:
        lx = left
        for i, s in enumerate(series):
            color = s.get("color") or PALETTE[i % len(PALETTE)]
            body.append(f'<rect x="{lx}" y="6" width="12" height="12" rx="2" fill="{color}"/>'
                        f'<text x="{lx + 17}" y="16" fill="{INK}">{esc(s["name"])}</text>')
            lx += 30 + 7 * len(s["name"])
    return _svg(width, height, label, body)


def bar_list(items: list[tuple[str, float | None, str | None]], *, label: str, v_fmt=lambda v: fmt(v),
             reference: tuple[float, str] | None = None, width: int = 720) -> str:
    """Horizontal bars, one row per (label, value, color or None). Missing values show as 'n/a'."""
    row, left, right = 26, 230, 70
    height = 20 + row * len(items)
    vals = [v for _, v, _ in items if v is not None] + ([reference[0]] if reference else [])
    hi = max(vals) if vals else 1
    hi = hi if hi > 0 else 1
    pw = width - left - right
    body = []
    for i, (name, v, color) in enumerate(items):
        y = 10 + i * row
        short = name if len(name) <= 34 else name[:33] + "…"
        body.append(f'<text x="{left - 8}" y="{y + 16}" text-anchor="end" fill="{INK}"><title>{esc(name)}</title>'
                    f'{esc(short)}</text>')
        if v is None:
            body.append(f'<text x="{left + 4}" y="{y + 16}" fill="{MUTED}">n/a</text>')
            continue
        w = max(0.0, v) / hi * pw
        body.append(f'<rect x="{left}" y="{y + 4}" width="{w:.1f}" height="{row - 8}" rx="3" '
                    f'fill="{color or BLUE}"/><text x="{left + w + 6:.1f}" y="{y + 16}" fill="{INK}">'
                    f'{esc(v_fmt(v))}</text>')
    if reference:
        x = left + reference[0] / hi * pw
        body.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="4" y2="{height - 4}" stroke="{ORANGE}" '
                    f'stroke-dasharray="4 3"/><text x="{x + 4:.1f}" y="{height - 6}" fill="{ORANGE}">'
                    f'{esc(reference[1])}</text>')
    return _svg(width, height, label, body)


def heatmap(grid: list[list[float | None]], counts: list[list[int]], rows: list[str], cols: list[str], *,
            label: str, v_fmt=lambda v: fmt(v), min_n: int = 1, width: int = 720) -> str:
    left, top, cell_h = 46, 26, 30
    cw = (width - left - 10) / len(cols)
    height = top + cell_h * len(rows) + 40
    vals = [v for r, cr in zip(grid, counts) for v, n in zip(r, cr) if v is not None and n >= min_n]
    lo, hi = (min(vals), max(vals)) if vals else (0, 1)
    body = []
    for j, c in enumerate(cols):
        if len(cols) <= 12 or j % 3 == 0:
            body.append(f'<text x="{left + cw * j + cw / 2:.1f}" y="{top - 8}" text-anchor="middle" '
                        f'fill="{MUTED}">{esc(c)}</text>')
    for i, r in enumerate(rows):
        y = top + i * cell_h
        body.append(f'<text x="{left - 6}" y="{y + cell_h / 2 + 4:.1f}" text-anchor="end" fill="{INK}">{esc(r)}</text>')
        for j in range(len(cols)):
            v, n = grid[i][j], counts[i][j]
            x = left + j * cw
            if v is None or n < min_n:
                fill, text = "#f2f4f6", ("" if n == 0 else str(n))
            else:
                t = 0.15 + 0.85 * ((v - lo) / (hi - lo) if hi > lo else 1)
                fill = "#%02x%02x%02x" % tuple(round(255 + (c - 255) * t) for c in (0, 0x72, 0xb2))
                text = str(n)
            tip = f"{r} {cols[j]}: " + (f"median {v_fmt(v)} from {n} post{'s' if n != 1 else ''}" if n else "no posts")
            ink = BG if v is not None and n >= min_n and (v - lo) / ((hi - lo) or 1) > 0.55 else MUTED
            body.append(f'<rect x="{x + 1:.1f}" y="{y + 1}" width="{cw - 2:.1f}" height="{cell_h - 2}" rx="3" '
                        f'fill="{fill}"><title>{esc(tip)}</title></rect>')
            if text and cw >= 18:
                body.append(f'<text x="{x + cw / 2:.1f}" y="{y + cell_h / 2 + 4}" text-anchor="middle" '
                            f'font-size="10" fill="{ink}">{esc(text)}</text>')
    ly = top + cell_h * len(rows) + 22
    body.append(f'<text x="{left}" y="{ly}" fill="{MUTED}">Darker = higher median. Number = posts in the slot. '
                f'Grey = fewer than {min_n} posts, too few to read.</text>')
    return _svg(width, height, label, body)


def interval_chart(items: list[tuple[str, float, float, float, str | None]], *, label: str,
                   v_fmt=lambda v: pct(v), width: int = 720) -> str:
    """One row per (label, low, estimate, high, color): a dot with its interval."""
    row, left, right = 44, 160, 40
    height = 34 + row * len(items)
    ticks = nice_ticks(min(lo for _, lo, _, _, _ in items) * 0.9, max(hi for _, _, _, hi, _ in items) * 1.05)
    x0, x1 = ticks[0], ticks[-1]
    pw = width - left - right
    sx = lambda v: left + (v - x0) / ((x1 - x0) or 1) * pw
    body = []
    for t in ticks:
        body.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="8" y2="{height - 24}" stroke="{GRID}"/>'
                    f'<text x="{sx(t):.1f}" y="{height - 8}" text-anchor="middle" fill="{MUTED}">{esc(v_fmt(t))}</text>')
    for i, (name, lo, mid, hi, color) in enumerate(items):
        y = 26 + i * row
        c = color or PALETTE[i % len(PALETTE)]
        body.append(f'<text x="{left - 10}" y="{y + 4}" text-anchor="end" fill="{INK}" font-weight="600">{esc(name)}</text>'
                    f'<line x1="{sx(lo):.1f}" x2="{sx(hi):.1f}" y1="{y}" y2="{y}" stroke="{c}" stroke-width="6" '
                    f'stroke-linecap="round" opacity="0.35"/><circle cx="{sx(mid):.1f}" cy="{y}" r="7" fill="{c}">'
                    f'<title>{esc(name)}: {esc(v_fmt(mid))} (95% range {esc(v_fmt(lo))} to {esc(v_fmt(hi))})</title>'
                    f'</circle><text x="{sx(mid):.1f}" y="{y - 12}" text-anchor="middle" fill="{INK}">{esc(v_fmt(mid))}</text>')
    return _svg(width, height, label, body)


def strip_chart(groups: list[tuple[str, list[float], bool]], *, label: str, v_fmt=lambda v: fmt(v),
                width: int = 720) -> str:
    """One row per (label, values, readable): every post as a dot, the median as a bar."""
    row, left, right = 36, 170, 70
    height = 30 + row * len(groups)
    allv = [v for _, vals, _ in groups for v in vals]
    ticks = nice_ticks(0, max(allv) if allv else 1)
    pw = width - left - right
    sx = lambda v: left + v / (ticks[-1] or 1) * pw
    body = []
    for t in ticks:
        body.append(f'<line x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="6" y2="{height - 22}" stroke="{GRID}"/>'
                    f'<text x="{sx(t):.1f}" y="{height - 6}" text-anchor="middle" fill="{MUTED}">{esc(v_fmt(t))}</text>')
    for i, (name, vals, readable) in enumerate(groups):
        y = 22 + i * row
        c = PALETTE[i % len(PALETTE)] if readable else MUTED
        body.append(f'<text x="{left - 10}" y="{y + 4}" text-anchor="end" fill="{INK if readable else MUTED}">'
                    f'{esc(name)} (n={len(vals)})</text>')
        for k, v in enumerate(vals):
            jitter = ((k * 37) % 11 - 5) * 1.4
            body.append(f'<circle cx="{sx(v):.1f}" cy="{y + jitter:.1f}" r="4" fill="{c}" opacity="0.55">'
                        f'<title>{esc(v_fmt(v))}</title></circle>')
        m = median(vals)
        if m is not None:
            body.append(f'<line x1="{sx(m):.1f}" x2="{sx(m):.1f}" y1="{y - 12}" y2="{y + 12}" stroke="{INK}" '
                        f'stroke-width="3"/><text x="{width - right + 8}" y="{y + 4}" fill="{INK}" '
                        f'font-weight="600">{esc(v_fmt(m))}</text>')
    return _svg(width, height, label, body)


def table(header: list[str], rows: list[list], *, caption: str = "") -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    cap = f"<caption>{esc(caption)}</caption>" if caption else ""
    return f'<div class="scroll"><table>{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def cards(items: list[tuple[str, str, str]]) -> str:
    """KPI cards: (label, value, note)."""
    return '<div class="cards">' + "".join(
        f'<div class="card"><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div>'
        f'<div class="n">{esc(n)}</div></div>' for k, v, n in items) + "</div>"


def section(title: str, *parts: str, note: str = "") -> str:
    n = f'<p class="note">{esc(note)}</p>' if note else ""
    body = "".join(f'<div class="chart">{x}</div>' if x.startswith("<svg") else x for x in parts)
    return f"<section><h2>{esc(title)}</h2>{n}{body}</section>"


def bullets(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


CSS = """
*{box-sizing:border-box}body{margin:0;background:#f6f8fa;color:#1f2328;font:15px/1.5 system-ui,-apple-system,
"Segoe UI",sans-serif}main{max-width:820px;margin:0 auto;padding:28px 18px 40px}header h1{margin:0;font-size:26px}
header p{margin:4px 0 0;color:#59636e}section{background:#fff;border:1px solid #d8dee4;border-radius:12px;
padding:18px;margin-top:18px}h2{margin:0 0 6px;font-size:17px}.note{margin:0 0 12px;color:#59636e;font-size:13px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:18px}
.card{background:#fff;border:1px solid #d8dee4;border-radius:12px;padding:14px}.k{color:#59636e;font-size:13px}
.v{font-size:24px;font-weight:700;margin-top:2px}.n{color:#59636e;font-size:12px}.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:6px 8px;
border-bottom:1px solid #eaeef2;white-space:nowrap}th{color:#59636e;font-weight:600}caption{text-align:left;
color:#59636e;padding-bottom:6px}ul{margin:0;padding-left:20px}li{margin:4px 0}footer{margin-top:22px;
color:#59636e;font-size:12px}svg{display:block;max-width:100%;height:auto}.chart{overflow-x:auto}@media(max-width:600px){.chart svg{min-width:560px}}
@media print{body{background:#fff}section,.card{break-inside:avoid}}
"""


def page(title: str, subtitle: str, parts: list[str], *, source: str) -> str:
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head>'
            f'<body><main><header><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></header>{"".join(parts)}'
            f'<footer>Made on your computer with CreatorSkills from {esc(source)}. No data left this machine. '
            f'Figures are what the export reports; check anything surprising in the platform itself.</footer>'
            f'</main></body></html>')


def date_axis(origin: date):
    """x formatter for day offsets from origin, with ticks spread across the range."""
    def f(x: float) -> str:
        d = origin + timedelta(days=round(x))
        return f"{d.day} {d.strftime('%b')}"

    def ticks(lo: float, hi: float) -> list[float]:
        span = max(1, round(hi - lo))
        step = max(1, math.ceil(span / 6))
        return [lo + k * step for k in range(span // step + 1)]

    f.ticks = ticks
    return f


def write(path: str | Path, content: str) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    return out


def save(out: str | Path, html_text: str, charts: dict[str, str], svg_dir: str | Path | None) -> list[Path]:
    """Write the HTML report and, if asked, each chart as its own SVG for posting or slides."""
    written = [write(out, html_text)]
    if svg_dir:
        for name, svg in charts.items():
            written.append(write(Path(svg_dir) / f"{name}.svg", svg))
    return written


def add_output_args(parser, default_name: str) -> None:
    parser.add_argument("--out", help=f"HTML report path (default: {default_name} beside the CSV)")
    parser.add_argument("--svg-dir", help="also save every chart as a separate SVG in this folder")
    parser.add_argument("--json", action="store_true", help="print the numbers as JSON instead of text")


TITLE = ("title", "video title", "post title", "post", "caption", "name", "content")
PUBLISHED = ("published", "publish time", "video publish time", "published at", "publish date", "posted",
             "post time", "posted at", "date", "created")
VIEWS = ("views", "plays", "video views")


def load_posts(path, *, metric: str | None = None, title_col: str | None = None, date_col: str | None = None,
               extra: dict[str, tuple[tuple[str, ...], str | None]] | None = None, utc_offset: float | None = None,
               need_date: bool = True) -> tuple[list[dict], str]:
    """One dict per post: title, day, hour (or None), value and any extra text columns."""
    header, rows = read_csv(path)
    tcol = find_col(header, TITLE, title_col, required=False)
    dcol = find_col(header, PUBLISHED, date_col, what="publish date") if need_date or date_col else None
    mcol = find_col(header, VIEWS, metric, what="views (or pass --metric)")
    xcols = {key: find_col(header, names, override, required=bool(override)) for key, (names, override)
             in (extra or {}).items()}
    posts = []
    for n, r in enumerate(rows, 2):
        try:
            day, hour = parse_when(r[dcol], utc_offset) if dcol else (None, None)
            minute = moment_minute(r[dcol]) if dcol else None
            value = num(r[mcol])
        except DataError as e:
            raise DataError(f"{path}: row {n}: {e}") from None
        post = {"row": n, "title": (r[tcol] if tcol else "") or f"Row {n}", "day": day, "hour": hour, "minute": minute,
                "value": value}
        for key, col in xcols.items():
            post[key] = r[col] if col else None
        posts.append(post)
    return posts, mcol
