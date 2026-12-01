#!/usr/bin/env python3
"""Chart an audience-retention curve, mark the steepest drops and spikes, and tie them to script beats.

Input is a CSV with a time column (seconds, mm:ss or a 0-1 share of the video) and a retention column
(percent of viewers still watching, or YouTube's audienceWatchRatio). Optional beats file: one
"mm:ss label" per line, such as chapters or script lines, so each drop is named by what was on screen.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

TIME = ("time", "seconds", "second", "timestamp", "elapsed", "elapsed video time ratio", "elapsedvideotimeratio",
        "video position", "position", "moment")
RET = ("retention", "audience retention", "audience retention %", "% audience", "viewers %", "% viewers",
       "audience watch ratio", "audiencewatchratio", "watching", "% still watching")


def seconds(value: str, duration: float | None, ratio_mode: bool) -> float:
    s = value.strip()
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}(\.\d+)?", s):
        total = 0.0
        for part in s.split(":"):
            total = total * 60 + float(part)
        return total
    v = k.num(s)
    if v is None:
        raise k.DataError("empty time")
    if ratio_mode:
        if duration is None:
            raise k.DataError("times are a share of the video; pass --duration in seconds or mm:ss")
        return v * duration
    return v


def parse_duration(text: str | None) -> float | None:
    if not text:
        return None
    return seconds(text, None, False)


def clock(t: float) -> str:
    t = max(0, round(t))
    return f"{t // 60}:{t % 60:02d}"


def load(args):
    header, rows = k.read_csv(args.csv)
    tcol = k.find_col(header, TIME, args.time_col, what="time")
    rcol = k.find_col(header, RET, args.retention_col, what="retention")
    duration = parse_duration(args.duration)
    raw_t = [r[tcol] for r in rows]
    ratio_mode = "ratio" in k.norm(tcol) or all(
        not re.search(r":", t) and (k.num(t) or 0) <= 1 for t in raw_t if t.strip())
    pts = []
    for n, r in enumerate(rows, 2):
        try:
            t, v = seconds(r[tcol], duration, ratio_mode), k.num(r[rcol])
        except k.DataError as e:
            raise k.DataError(f"{args.csv}: row {n}: {e}") from None
        if v is not None:
            pts.append((t, v))
    if len(pts) < 5:
        raise k.DataError("need at least five points on the curve")
    pts.sort()
    if "ratio" in k.norm(rcol) or ("%" not in rcol and max(v for _, v in pts) <= 1.5):
        pts = [(t, v * 100) for t, v in pts]
    return pts, duration or pts[-1][0]


def at(pts, t):
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return None


def beats(path):
    out = []
    if not path:
        return out
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        m = re.match(r"\s*(\d+(?::\d{1,2}){1,2}|\d+(?:\.\d+)?)\s*[-–|,]?\s*(.*)", line)
        if not m:
            raise k.DataError(f"{path}: line {n}: start with a time such as 0:42")
        out.append((seconds(m.group(1), None, False), m.group(2).strip() or f"beat {n}"))
    return sorted(out)


def events(pts, window, count):
    """Largest falls and rises over `window` seconds, at least one window apart, skipping the first seconds."""
    changes = []
    for t, v in pts:
        nxt = at(pts, t + window)
        if nxt is not None and t >= min(5, window):
            changes.append((nxt - v, t))
    picked = {"drops": [], "spikes": []}
    for kind, key in (("drops", lambda c: c[0]), ("spikes", lambda c: -c[0])):
        for delta, t in sorted(changes, key=key):
            if (kind == "drops" and delta >= 0) or (kind == "spikes" and delta <= 0):
                break
            if all(abs(t - u) >= window for _, u in picked[kind]):
                picked[kind].append((delta, t))
            if len(picked[kind]) == count:
                break
    return picked


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--beats", help='text file of "mm:ss label" lines (chapters, script lines, cuts)')
    p.add_argument("--duration", help="video length (seconds or mm:ss); needed when times are a 0-1 share")
    p.add_argument("--window", type=float, help="seconds over which a drop is measured (default: 5%% of the video, at least 3)")
    p.add_argument("--title")
    p.add_argument("--time-col")
    p.add_argument("--retention-col")
    k.add_output_args(p, "<name>-retention.html")
    args = p.parse_args(argv)
    try:
        pts, duration = load(args)
        marks = beats(args.beats)
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    window = args.window or max(3.0, duration * 0.05)
    found = events(pts, window, 3)
    intro = at(pts, 30) if duration > 30 else None
    beat_at = lambda t: next((label for bt, label in reversed(marks) if bt <= t + window / 2), None)
    rows = []
    for kind, label in (("drops", "Drop"), ("spikes", "Spike")):
        for delta, t in found[kind]:
            rows.append({"kind": label, "start": clock(t), "end": clock(t + window), "change_pts": round(delta, 1),
                         "beat": beat_at(t)})
    chart_marks = [(t, f"{'▼' if r['kind'] == 'Drop' else '▲'} {r['start']}") for r, (_, t) in
                   zip(rows, found["drops"] + found["spikes"])]
    charts = {"retention": k.line_chart(
        [{"name": "Still watching", "points": pts, "color": k.BLUE}], label="Audience retention",
        x_fmt=clock, y_fmt=lambda v: f"{v:.0f}%", marks=chart_marks)}
    summary = {"file": args.csv, "duration": clock(duration), "window_seconds": round(window, 1),
               "start_pct": round(pts[0][1], 1), "at_30s_pct": None if intro is None else round(intro, 1),
               "end_pct": round(pts[-1][1], 1), "events": rows}
    cards = [("Start", f"{pts[0][1]:.0f}%", "of viewers at the first point"),
             ("At 0:30", "n/a" if intro is None else f"{intro:.0f}%", "YouTube calls this the intro"),
             ("End", f"{pts[-1][1]:.0f}%", f"at {clock(pts[-1][0])}"),
             ("Biggest drop", f"{rows[0]['change_pts']:+.1f} pts" if found["drops"] else "none",
              f"from {rows[0]['start']}" if found["drops"] else "")]
    table = k.table(["", "From", "To", "Change", "On screen"],
                    [[r["kind"], r["start"], r["end"], f"{r['change_pts']:+.1f} pts", r["beat"] or "add --beats to name it"]
                     for r in rows])
    notes = ["Every video loses viewers over time, so compare a drop with the slope around it, not with zero.",
             "A drop shows where people left, not why. Watch that moment before changing it."]
    if any(v > 100 for _, v in pts):
        notes.append("Values above 100% mean parts were rewatched.")
    parts = [k.cards(cards), k.section("Curve", charts["retention"]),
             k.section("Moments to look at", table, note=f"Change over {window:.0f}-second windows, at least that far apart."),
             k.section("Read this first", k.bullets(notes))]
    html_text = k.page(args.title or "Audience retention", f"{Path(args.csv).name} · {clock(duration)} long",
                       parts, source=Path(args.csv).name)
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-retention.html")
    summary["written"] = [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"{clock(duration)} video: {summary['start_pct']}% at start, "
              f"{'n/a' if intro is None else str(summary['at_30s_pct']) + '%'} at 0:30, {summary['end_pct']}% at end")
        for r in rows:
            print(f"{r['kind']:5} {r['start']}-{r['end']} {r['change_pts']:+.1f} pts" + (f"  [{r['beat']}]" if r["beat"] else ""))
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
