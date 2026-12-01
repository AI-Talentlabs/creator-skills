#!/usr/bin/env python3
"""Compare formats, topics or series: every post as a dot, the median as a bar, and the post count beside it.

Reads a per-post CSV with a grouping column (--by, such as format, topic or pillar) and views (or any
--metric). Groups with fewer than --min-posts posts are shown but not ranked.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

GROUP = ("format", "type", "content type", "post type", "topic", "pillar", "series", "category", "tag")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--by", help="column to group by (default: format, type, topic, pillar, series...)")
    p.add_argument("--metric", help="column to compare (default: views)")
    p.add_argument("--per", help="divide the metric by this column first, such as impressions or views")
    p.add_argument("--min-posts", type=int, default=5, help="posts a group needs before it is ranked (default 5)")
    p.add_argument("--title")
    p.add_argument("--title-col")
    k.add_output_args(p, "<name>-scorecard.html")
    args = p.parse_args(argv)
    try:
        extra = {"group": (GROUP, args.by)}
        if args.per:
            extra["per"] = ((), args.per)
        posts, mcol = k.load_posts(args.csv, metric=args.metric, title_col=args.title_col, extra=extra,
                                   need_date=False)
        if all(x["group"] is None for x in posts):
            raise k.DataError("found no format, topic or series column; name it with --by")
        if args.per:
            for x in posts:
                x["value"] = k.ratio(x["value"], k.num(x["per"]))
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    label = f"{mcol} per {args.per}" if args.per else mcol
    vfmt = (lambda v: k.pct(v, 1)) if args.per else (lambda v: k.fmt(v))
    groups = {}
    for x in posts:
        if x["value"] is not None:
            groups.setdefault((x["group"] or "(blank)").strip() or "(blank)", []).append(x["value"])
    overall = k.median([v for vals in groups.values() for v in vals])
    stats = []
    for name, vals in groups.items():
        stats.append({"group": name, "posts": len(vals), "median": k.median(vals), "low": k.quantile(vals, .25),
                      "high": k.quantile(vals, .75), "ranked": len(vals) >= args.min_posts,
                      "vs_overall": k.ratio(k.median(vals), overall)})
    stats.sort(key=lambda s: (not s["ranked"], -(s["median"] or 0)))
    charts = {"scorecard": k.strip_chart([(s["group"], groups[s["group"]], s["ranked"]) for s in stats],
                                         label=f"{label} by group", v_fmt=vfmt)}
    ranked = [s for s in stats if s["ranked"]]
    notes = [f"Medians, not averages, so one viral post can't carry a group. Groups need {args.min_posts}+ posts to be ranked; grey ones don't have enough yet."]
    if len(ranked) >= 2:
        a, b = ranked[0], ranked[-1]
        if a["low"] is not None and b["high"] is not None and a["low"] <= b["high"]:
            notes.append(f"The middle halves of {a['group']} and {b['group']} overlap, so the gap could be noise. "
                         "Run both formats on similar topics before dropping one.")
    notes.append("Formats differ in topic, length and post age too. This shows what happened, not what caused it.")
    summary = {"file": args.csv, "metric": label, "overall_median": overall, "groups": stats}
    parts = [k.cards([("Posts", str(sum(s["posts"] for s in stats)), f"{len(stats)} groups"),
                      ("Median " + label, vfmt(overall) if overall is not None else "n/a", "all posts"),
                      ("Top ranked", ranked[0]["group"] if ranked else "n/a",
                       f"{ranked[0]['vs_overall']:.1f}× the overall median" if ranked and ranked[0]["vs_overall"] else "not enough posts")]),
             k.section("Every post, by group", charts["scorecard"], note="Dots are posts; the dark bar is the median."),
             k.section("Scorecard", k.table(["Group", "Posts", "Median", "Middle half", "vs all posts", "Ranked"],
                       [[s["group"], s["posts"], vfmt(s["median"]), f"{vfmt(s['low'])} to {vfmt(s['high'])}",
                         f"{s['vs_overall']:.2f}×" if s["vs_overall"] else "n/a", "yes" if s["ranked"] else "too few"]
                        for s in stats])),
             k.section("Read this first", k.bullets(notes))]
    html_text = k.page(args.title or "Format scorecard", f"{Path(args.csv).name} · {label} by group", parts,
                       source=Path(args.csv).name)
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-scorecard.html")
    summary["written"] = [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for s in stats:
            print(f"{s['group']}: median {vfmt(s['median'])} from {s['posts']} posts" + ("" if s["ranked"] else " (too few to rank)"))
        for n in notes[1:]:
            print("note:", n)
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
