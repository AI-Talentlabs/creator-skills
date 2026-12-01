#!/usr/bin/env python3
"""Turn a daily analytics CSV into a one-page channel report with charts, offline.

Reads the AI Talent Labs dashboard template (date,followers,views,likes,comments,shares), daily
exports from YouTube Studio and similar files. An optional platform column gives one line per platform.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

DATE = ("date", "day")
TOTAL = ("followers", "follower count", "total followers", "subscribers total", "total subscribers")
CHANGE = ("followers gained", "net followers", "subscribers", "subscribers gained", "net subscribers",
          "new followers")
VIEWS = ("views", "plays", "video views")
INTERACTIONS = {"likes": ("likes",), "comments": ("comments",), "shares": ("shares",)}
PLATFORM = ("platform", "channel", "network")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def load(path, args):
    header, rows = k.read_csv(path)
    dcol = k.find_col(header, DATE, args.date_col, what="date")
    tcol = k.find_col(header, TOTAL, args.followers_col, required=False)
    ccol = k.find_col(header, CHANGE, args.gained_col, required=False)
    vcol = k.find_col(header, VIEWS, args.views_col, required=False)
    icols = {key: k.find_col(header, names, required=False) for key, names in INTERACTIONS.items()}
    pcol = k.find_col(header, PLATFORM, args.platform_col, required=False)
    if not (tcol or ccol or vcol):
        raise k.DataError("found no followers, subscribers or views column")
    data, seen = [], set()
    for n, r in enumerate(rows, 2):
        try:
            day, _ = k.parse_when(r[dcol])
            rec = {"date": day, "platform": (r[pcol] or "All") if pcol else "All",
                   "followers": k.num(r[tcol]) if tcol else None, "gained": k.num(r[ccol]) if ccol else None,
                   "views": k.num(r[vcol]) if vcol else None}
            for key, col in icols.items():
                rec[key] = k.num(r[col]) if col else None
        except k.DataError as e:
            raise k.DataError(f"{path}: row {n}: {e}") from None
        if (rec["platform"], day) in seen:
            raise k.DataError(f"{path}: row {n}: {day} appears twice for {rec['platform']}")
        seen.add((rec["platform"], day))
        data.append(rec)
    return sorted(data, key=lambda r: (r["date"], r["platform"])), {"followers": tcol, "gained": ccol, "views": vcol}


def window_stats(data, start, end):
    rows = [r for r in data if start <= r["date"] <= end]
    views = [r["views"] for r in rows if r["views"] is not None]
    present = [x for x in INTERACTIONS if any(r[x] is not None for r in data)]
    eng_rows = [r for r in rows if r["views"] is not None and present and all(r[x] is not None for x in present)]
    acts = sum(sum(r[x] or 0 for x in INTERACTIONS) for r in eng_rows)
    seen_views = sum(r["views"] for r in eng_rows)
    change, measured = 0.0, 0
    for p in {r["platform"] for r in data}:
        mine = [r for r in data if r["platform"] == p]
        snaps = [r for r in mine if r["followers"] is not None]
        before = [r for r in snaps if r["date"] < start]
        inside = [r for r in snaps if start <= r["date"] <= end]
        if inside and (before or len(inside) > 1):
            change += inside[-1]["followers"] - (before[-1] if before else inside[0])["followers"]
            measured += 1
        gains = [r["gained"] for r in mine if start <= r["date"] <= end and r["gained"] is not None]
        if gains and not snaps:
            change += sum(gains)
            measured += 1
    return {"days": len({r["date"] for r in rows}), "views": sum(views) if views else None,
            "follower_change": change if measured else None,
            "engagement_rate": k.ratio(acts, seen_views) if eng_rows else None}


def change(cur, prev):
    return None if cur is None or not prev else (cur - prev) / prev


def build(path, args):
    data, cols = load(path, args)
    end = data[-1]["date"]
    start = end - timedelta(days=args.days - 1)
    pstart, pend = start - timedelta(days=args.days), start - timedelta(days=1)
    cur, prev = window_stats(data, start, end), window_stats(data, pstart, pend)
    origin = data[0]["date"]
    x = lambda d: (d - origin).days
    axis = k.date_axis(origin)
    platforms = sorted({r["platform"] for r in data})
    daily = defaultdict(lambda: None)
    for r in data:
        if r["views"] is not None:
            daily[r["date"]] = (daily[r["date"]] or 0) + r["views"]
    days = sorted(daily)
    avg = []
    for d in days:
        week = [daily[d - timedelta(days=i)] for i in range(7) if daily.get(d - timedelta(days=i)) is not None]
        avg.append((x(d), sum(week) / len(week) if len(week) >= 4 else None))
    charts = {}
    if days:
        charts["views"] = k.line_chart(
            [{"name": "Daily views", "points": [(x(d), daily[d]) for d in days], "kind": "bar", "color": k.SKY},
             {"name": "7-day average", "points": avg, "color": k.BLUE}],
            label="Daily views with a 7-day average", x_fmt=axis)
    follow_series = []
    for i, p in enumerate(platforms):
        snaps = [(x(r["date"]), r["followers"]) for r in data if r["platform"] == p and r["followers"] is not None]
        if not snaps and cols["gained"]:
            run, snaps = 0.0, []
            for r in data:
                if r["platform"] == p and r["gained"] is not None:
                    run += r["gained"]
                    snaps.append((x(r["date"]), run))
        if snaps:
            follow_series.append({"name": p, "points": snaps, "color": k.PALETTE[i % 6]})
    if follow_series:
        charts["followers"] = k.line_chart(follow_series, y_min=None, x_fmt=axis, label=(
            "Followers by platform" if cols["followers"] else "Followers gained since the first day in the file"))
    weekly = []
    wk = origin
    while wk <= end:
        s = window_stats(data, wk, wk + timedelta(days=6))
        weekly.append((x(wk), s["engagement_rate"]))
        wk += timedelta(days=7)
    if any(v is not None for _, v in weekly):
        charts["engagement"] = k.line_chart([{"name": "Engagement rate", "points": weekly, "color": k.GREEN}],
                                            label="Weekly engagement rate (likes, comments and shares per view)",
                                            x_fmt=axis, y_fmt=lambda v: k.pct(v, 1))
    by_wd = defaultdict(list)
    for d in days:
        by_wd[d.weekday()].append(daily[d])
    weekday = [(WEEKDAYS[i], k.median(by_wd[i]), None) for i in range(7)]
    enough = all(len(by_wd[i]) >= 2 for i in range(7))
    if days and enough:
        charts["weekday"] = k.bar_list(weekday, label="Median daily views by weekday")
    best = max((w for w in weekday if w[1] is not None), key=lambda w: w[1], default=None) if enough else None
    summary = {
        "file": str(path), "current_dates": [str(start), str(end)], "previous_dates": [str(pstart), str(pend)],
        "platforms": platforms, "current": cur, "previous": prev,
        "views_change": change(cur["views"], prev["views"]) if prev["days"] >= 0.8 * cur["days"] else None,
        "engagement_change_pp": (None if cur["engagement_rate"] is None or prev["engagement_rate"] is None
                                 else (cur["engagement_rate"] - prev["engagement_rate"]) * 100),
        "best_weekday": best[0] if best else None,
    }
    notes = []
    if cur["days"] < args.days:
        notes.append(f"Only {cur['days']} of the last {args.days} days have data, so totals cover those days only.")
    if prev["days"] == 0:
        notes.append("There is no earlier period in the file, so nothing is compared.")
    elif prev["days"] < 0.8 * cur["days"]:
        notes.append(f"The previous {args.days} days have data on only {prev['days']} days, so views are not compared.")
    if len(platforms) > 1:
        notes.append("Followers are not added up across platforms: the same person can follow you in several places.")
    if not enough:
        notes.append("Fewer than two weeks of each weekday, so no best day is named.")
    if cols["gained"] and not cols["followers"]:
        notes.append("The file has net followers gained per day, not totals, so the follower line starts at 0.")
    kpis = [("Views", k.fmt(cur["views"]), f"{k.signed(None if summary['views_change'] is None else summary['views_change'] * 100, '%')} vs previous {args.days} days"),
            ("Follower change", k.signed(cur["follower_change"]), f"previous {args.days} days: {k.signed(prev['follower_change'])}"),
            ("Engagement rate", k.pct(cur["engagement_rate"], 2), f"{k.signed(summary['engagement_change_pp'], ' pts')} vs previous"),
            ("Days with data", str(cur["days"]), f"of {args.days}")]
    parts = [k.cards(kpis)]
    if notes:
        parts.append(k.section("Read this first", k.bullets(notes)))
    titles = {"views": "Views", "followers": "Followers", "engagement": "Engagement", "weekday": "Best day"}
    for name, svg in charts.items():
        parts.append(k.section(titles[name], svg))
    rows = [[str(r["date"]), r["platform"], *(k.fmt(r[c]) for c in ("followers", "gained", "views", "likes", "comments", "shares"))]
            for r in data[-60:]]
    parts.append(k.section("Latest rows", k.table(["Date", "Platform", "Followers", "Gained", "Views", "Likes", "Comments", "Shares"], rows),
                           note="The last 60 rows of the file, as read."))
    title = args.title or "Channel report"
    html_text = k.page(title, f"Last {args.days} days: {start} to {end}, compared with {pstart} to {pend}",
                       parts, source=Path(path).name)
    return summary, html_text, charts, notes


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--days", type=int, default=28, help="length of the period to report (default 28)")
    p.add_argument("--title")
    for name in ("date", "followers", "gained", "views", "platform"):
        p.add_argument(f"--{name}-col")
    k.add_output_args(p, "<name>-report.html")
    args = p.parse_args(argv)
    if not 7 <= args.days <= 366:
        p.error("--days must be between 7 and 366")
    try:
        summary, html_text, charts, notes = build(args.csv, args)
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-report.html")
    written = k.save(out, html_text, charts, args.svg_dir)
    summary["written"] = [str(w) for w in written]
    if args.json:
        print(json.dumps(summary, default=str, indent=2))
    else:
        c = summary["current"]
        print(f"{summary['current_dates'][0]} to {summary['current_dates'][1]}: views {k.fmt(c['views'])}, "
              f"follower change {k.signed(c['follower_change'])}, engagement {k.pct(c['engagement_rate'], 2)}")
        for n in notes:
            print("note:", n)
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
