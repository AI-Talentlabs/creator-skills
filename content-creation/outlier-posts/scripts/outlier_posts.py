#!/usr/bin/env python3
"""Find posts that beat your own normal: each post's views as a multiple of the median of the posts before it.

Reads a per-post CSV with publish dates and views (or any --metric). Posts younger than --min-age days
on the export date are listed as too new, since they have had less time to collect views.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--metric", help="column to compare (default: views)")
    p.add_argument("--baseline", type=int, default=10, help="how many earlier posts set the normal (default 10)")
    p.add_argument("--min-age", type=int, default=7, help="days a post needs before it is scored (default 7)")
    p.add_argument("--as-of", help="export date, YYYY-MM-DD (default: the newest post's date)")
    p.add_argument("--threshold", type=float, default=2.0, help="multiple that counts as an outlier (default 2)")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--title")
    p.add_argument("--title-col")
    p.add_argument("--date-col")
    k.add_output_args(p, "<name>-outliers.html")
    args = p.parse_args(argv)
    try:
        posts, mcol = k.load_posts(args.csv, metric=args.metric, title_col=args.title_col, date_col=args.date_col)
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
    except (k.DataError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    posts = sorted((x for x in posts if x["value"] is not None),
                   key=lambda x: (x["day"], x["hour"] or 0, x["minute"] or 0, x["row"]))
    if not posts:
        print(f"error: no post has a {mcol} value", file=sys.stderr)
        return 2
    as_of = as_of or posts[-1]["day"]
    need = max(3, args.baseline // 2)
    for i, x in enumerate(posts):
        prior = [y["value"] for y in posts[max(0, i - args.baseline):i]]
        x["normal"] = k.median(prior) if len(prior) >= need else None
        x["age"] = (as_of - x["day"]).days
        x["multiple"] = k.ratio(x["value"], x["normal"])
        x["status"] = ("too new" if x["age"] < args.min_age else "no baseline" if x["multiple"] is None
                       else "outlier" if x["multiple"] >= args.threshold
                       else "underperformer" if x["multiple"] <= 1 / args.threshold else "normal")
    scored = [x for x in posts if x["status"] in ("outlier", "normal", "underperformer")]
    top = sorted(scored, key=lambda x: -x["multiple"])[:args.top]
    low = sorted(scored, key=lambda x: x["multiple"])[:3]
    origin = posts[0]["day"]
    charts = {"multiples": k.bar_list([(x["title"], x["multiple"], k.ORANGE if x["status"] == "outlier" else k.BLUE)
                                       for x in top], label="Top posts as a multiple of the posts before them",
                                      v_fmt=lambda v: f"{v:.1f}×", reference=(1.0, "your normal"))}
    if scored:
        charts["timeline"] = k.line_chart(
            [{"name": mcol, "points": [((x["day"] - origin).days, x["value"]) for x in posts], "kind": "bar", "color": k.SKY},
             {"name": f"Normal (median of previous {args.baseline})",
              "points": [((x["day"] - origin).days, x["normal"]) for x in posts], "color": k.BLUE}],
            label=f"{mcol} per post against your rolling normal", x_fmt=k.date_axis(origin))
    count = sum(1 for x in scored if x["status"] == "outlier")
    notes = [f"A post's normal is the median {mcol} of the {args.baseline} posts before it, so the bar moves as you grow.",
             f"{sum(1 for x in posts if x['status'] == 'too new')} posts are under {args.min_age} days old on {as_of} and are not scored.",
             "Study what the outliers share (topic, hook, title, format) before copying one. One outlier is a lead, not a rule."]
    if len(posts) < args.baseline + 5:
        notes.append("Few posts in the file; the first ones have no baseline.")
    summary = {"file": args.csv, "metric": mcol, "as_of": str(as_of), "posts": len(posts), "scored": len(scored),
               "outliers": count, "top": [{k2: (str(v) if k2 == "day" else v) for k2, v in x.items() if k2 != "hour"}
                                          for x in top]}
    parts = [k.cards([("Posts", str(len(posts)), f"{len(scored)} scored"),
                      (f"Outliers ({args.threshold:g}× or more)", str(count), f"of {len(scored)} scored posts"),
                      ("Best multiple", f"{top[0]['multiple']:.1f}×" if top else "n/a", top[0]["title"][:40] if top else ""),
                      ("Weakest", f"{low[0]['multiple']:.2f}×" if low else "n/a", low[0]["title"][:40] if low else "")])]
    if top:
        parts.append(k.section("Biggest outliers", charts["multiples"]))
    if "timeline" in charts:
        parts.append(k.section("Every post against your normal", charts["timeline"]))
    parts.append(k.section("Scored posts", k.table(["Published", "Post", mcol, "Normal", "Multiple", "Status"],
                           [[str(x["day"]), x["title"], k.fmt(x["value"]), k.fmt(x["normal"]),
                             "n/a" if x["multiple"] is None else f"{x['multiple']:.2f}×", x["status"]]
                            for x in sorted(posts, key=lambda x: -(x["multiple"] or 0))])))
    parts.append(k.section("Read this first", k.bullets(notes)))
    html_text = k.page(args.title or "Outlier posts", f"{Path(args.csv).name} · {mcol} against your own rolling normal",
                       parts, source=Path(args.csv).name)
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-outliers.html")
    summary["written"] = [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]
    if args.json:
        print(json.dumps(summary, indent=2, default=str))
    else:
        print(f"{len(scored)} of {len(posts)} posts scored; {count} at {args.threshold:g}x or more")
        for x in top[:5]:
            print(f"  {x['multiple']:.1f}x  {x['day']}  {x['title']}")
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
