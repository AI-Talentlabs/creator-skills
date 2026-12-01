#!/usr/bin/env python3
"""Show when your posts did best: median views by weekday and hour, with the number of posts behind each cell.

Reads a per-post CSV with a publish time and views (or any --metric). Cells with fewer than --min-posts
posts are greyed out instead of ranked. Without times of day it falls back to weekdays only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
BLOCKS = ("00-03", "04-07", "08-11", "12-15", "16-19", "20-23")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--metric", help="column to compare (default: views)")
    p.add_argument("--utc-offset", type=float, help="your time zone, such as 8 or -5; converts times that carry a zone")
    p.add_argument("--min-posts", type=int, default=3, help="posts a cell needs before it is ranked (default 3)")
    p.add_argument("--hours", action="store_true", help="one column per hour instead of four-hour blocks")
    p.add_argument("--title")
    p.add_argument("--title-col")
    p.add_argument("--date-col")
    k.add_output_args(p, "<name>-heatmap.html")
    args = p.parse_args(argv)
    try:
        posts, mcol = k.load_posts(args.csv, metric=args.metric, title_col=args.title_col, date_col=args.date_col,
                                   utc_offset=args.utc_offset)
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    posts = [x for x in posts if x["value"] is not None]
    timed = [x for x in posts if x["hour"] is not None]
    cols = [f"{h:02d}" for h in range(24)] if args.hours else list(BLOCKS)
    size = 1 if args.hours else 4
    charts, cells = {}, []
    if timed:
        grid = [[[] for _ in cols] for _ in DAYS]
        for x in timed:
            grid[x["day"].weekday()][x["hour"] // size].append(x["value"])
        med = [[k.median(c) for c in r] for r in grid]
        cnt = [[len(c) for c in r] for r in grid]
        charts["heatmap"] = k.heatmap(med, cnt, list(DAYS), cols, label=f"Median {mcol} by weekday and time posted",
                                      min_n=args.min_posts)
        cells = sorted(({"day": DAYS[i], "time": cols[j], "posts": cnt[i][j], "median": med[i][j]}
                        for i in range(7) for j in range(len(cols)) if cnt[i][j] >= args.min_posts),
                       key=lambda c: -c["median"])
    by_day = [[x["value"] for x in posts if x["day"].weekday() == i] for i in range(7)]
    overall = k.median([x["value"] for x in posts])
    charts["weekday"] = k.bar_list([(f"{d} (n={len(v)})", k.median(v) if len(v) >= args.min_posts else None,
                                     None) for d, v in zip(DAYS, by_day)],
                                   label=f"Median {mcol} by weekday posted",
                                   reference=(overall, "all posts") if overall else None)
    ranked = len(cells)
    notes = [f"{len(posts)} posts. A cell is ranked only with {args.min_posts} or more posts in it."]
    if not timed:
        notes.append("The file has dates but no times, so only weekdays are shown.")
    elif len(timed) < len(posts):
        notes.append(f"{len(posts) - len(timed)} posts have no time of day and are left out of the heatmap.")
    if args.utc_offset is None and timed:
        notes.append("Times are shown as written in the file. Pass --utc-offset if they are in UTC.")
    notes.append("Older posts have had longer to collect views. Use one export date and similar post ages.")
    notes.append("This shows when your past posts did well, not when your audience is online. "
                 "YouTube's 'When your viewers are on YouTube' card shows that.")
    if ranked < 2 and timed:
        notes.append("Fewer than two slots have enough posts to compare. Post in two slots on purpose for a few weeks.")
    summary = {"file": args.csv, "metric": mcol, "posts": len(posts), "overall_median": overall,
               "top_slots": cells[:3], "ranked_slots": ranked}
    parts = [k.cards([("Posts", str(len(posts)), f"{len(timed)} with a time"),
                      ("Median " + mcol, k.fmt(overall), "across all posts"),
                      ("Best ranked slot", f"{cells[0]['day']} {cells[0]['time']}" if cells else "n/a",
                       f"median {k.fmt(cells[0]['median'])} from {cells[0]['posts']} posts" if cells else "not enough posts"),
                      ("Ranked slots", str(ranked), f"of {7 * len(cols)}")])]
    if "heatmap" in charts:
        parts.append(k.section("When you posted", charts["heatmap"]))
    parts.append(k.section("By weekday", charts["weekday"]))
    if cells:
        parts.append(k.section("Ranked slots", k.table(["Day", "Time", "Posts", f"Median {mcol}"],
                                                         [[c["day"], c["time"], c["posts"], k.fmt(c["median"])] for c in cells])))
    parts.append(k.section("Read this first", k.bullets(notes)))
    html_text = k.page(args.title or "Best time to post", f"{Path(args.csv).name} · median {mcol} by when it went out",
                       parts, source=Path(args.csv).name)
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-heatmap.html")
    summary["written"] = [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"{len(posts)} posts, median {mcol} {k.fmt(overall)}; {ranked} slots with {args.min_posts}+ posts")
        for c in cells[:3]:
            print(f"  {c['day']} {c['time']}: median {k.fmt(c['median'])} from {c['posts']} posts")
        for n in notes[1:]:
            print("note:", n)
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
