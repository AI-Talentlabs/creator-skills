#!/usr/bin/env python3
"""Build the post-campaign recap a brand asks for: totals, per-deliverable charts and what was delivered.

Reads one CSV row per deliverable (deliverable, platform, posted date, views, likes, comments, shares,
saves, link clicks). Views are added up as views, never as unique reach. Missing figures stay missing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

COLS = {"deliverable": ("deliverable", "post", "title", "content", "asset", "name"),
        "platform": ("platform", "network", "channel"),
        "posted": ("posted", "date", "published", "post date", "live date"),
        "views": ("views", "plays", "video views"),
        "likes": ("likes", "reactions"), "comments": ("comments",), "shares": ("shares", "reposts"),
        "saves": ("saves", "bookmarks"), "clicks": ("link clicks", "clicks", "link taps", "sticker taps"),
        "reach": ("reach", "accounts reached", "unique viewers")}
NUMERIC = ("views", "likes", "comments", "shares", "saves", "clicks", "reach")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("csv")
    p.add_argument("--brand", required=True)
    p.add_argument("--campaign", required=True)
    p.add_argument("--creator", default="")
    p.add_argument("--as-of", help="date the figures were read, YYYY-MM-DD (shown on the recap)")
    p.add_argument("--promised", type=int, help="number of deliverables in the agreement")
    k.add_output_args(p, "<name>-recap.html")
    args = p.parse_args(argv)
    try:
        header, rows = k.read_csv(args.csv)
        cols = {key: k.find_col(header, names, required=key in ("deliverable", "views")) for key, names in COLS.items()}
        items = []
        for n, r in enumerate(rows, 2):
            item = {"deliverable": r[cols["deliverable"]], "platform": r[cols["platform"]] if cols["platform"] else "",
                    "posted": str(k.parse_when(r[cols["posted"]])[0]) if cols["posted"] and r[cols["posted"]] else ""}
            for key in NUMERIC:
                item[key] = k.num(r[cols[key]]) if cols[key] else None
            items.append(item)
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    total = {key: (sum(i[key] for i in items if i[key] is not None) if any(i[key] is not None for i in items) else None)
             for key in NUMERIC}
    acts = ("likes", "comments", "shares", "saves")
    reported = {p: [x for x in acts if any(i[x] is not None for i in items if i["platform"] == p)]
                for p in {i["platform"] for i in items}}
    eng_items = [i for i in items if i["views"] and reported[i["platform"]]
                 and all(i[x] is not None for x in reported[i["platform"]])]
    eng = k.ratio(sum(sum(i[x] or 0 for x in ("likes", "comments", "shares", "saves")) for i in eng_items),
                  sum(i["views"] for i in eng_items)) if eng_items else None
    click_items = [i for i in items if i["views"] and i["clicks"] is not None]
    cpv = k.ratio(sum(i["clicks"] for i in click_items), sum(i["views"] for i in click_items)) if click_items else None
    charts = {"views": k.bar_list([(f"{i['deliverable']} ({i['platform']})" if i["platform"] else i["deliverable"],
                                    i["views"], None) for i in items], label="Views by deliverable")}
    if click_items:
        charts["clicks"] = k.bar_list([(i["deliverable"], i["clicks"], k.GREEN) for i in items],
                                      label="Link clicks by deliverable")
    missing = [f"{i['deliverable']}: {', '.join(x for x in ('views', 'likes', 'comments', 'shares', 'clicks') if i[x] is None)}"
               for i in items if any(i[x] is None for x in ("views", "clicks"))]
    notes = ["Total views add up every play on every deliverable; one person can be counted more than once. "
             "Reach is shown only where the platform reported it, per deliverable, and is never summed into unique people."]
    left_out = [i["deliverable"] for i in items if i["views"] and i not in eng_items]
    if left_out and eng is not None:
        notes.append("Engagement rate leaves out deliverables missing interaction counts their platform reports elsewhere: " + ", ".join(left_out) + ".")
    if missing:
        notes.append("Missing figures (left blank, not estimated): " + "; ".join(missing) + ".")
    if args.promised is not None and args.promised != len(items):
        notes.append(f"The agreement lists {args.promised} deliverables and the file has {len(items)}. Explain the difference.")
    notes.append("Attach the platform screenshots or exports these numbers came from, dated, so the brand can check them.")
    kpis = [("Deliverables", str(len(items)), f"of {args.promised} agreed" if args.promised else "posted"),
            ("Total views", k.fmt(total["views"]), "plays, not unique people"),
            ("Engagement rate", k.pct(eng, 2), "likes, comments, shares and saves per view"),
            ("Link clicks", k.fmt(total["clicks"]), f"{k.pct(cpv, 2)} of views" if cpv is not None else "not reported")]
    rows_out = [[i["deliverable"], i["platform"], i["posted"], *(k.fmt(i[x]) for x in NUMERIC)] for i in items]
    parts = [k.cards(kpis), k.section("Views", charts["views"])]
    if "clicks" in charts:
        parts.append(k.section("Link clicks", charts["clicks"]))
    parts += [k.section("Every deliverable", k.table(["Deliverable", "Platform", "Posted", "Views", "Likes", "Comments",
                                                       "Shares", "Saves", "Clicks", "Reach"], rows_out)),
              k.section("How to read these numbers", k.bullets(notes))]
    by = f" by {args.creator}" if args.creator else ""
    asof = f" · figures read {args.as_of}" if args.as_of else ""
    html_text = k.page(f"{args.campaign}: campaign recap", f"For {args.brand}{by}{asof}", parts, source=Path(args.csv).name)
    out = args.out or Path(args.csv).with_name(Path(args.csv).stem + "-recap.html")
    summary = {"brand": args.brand, "campaign": args.campaign, "deliverables": len(items), "totals": total,
               "engagement_rate": eng, "clicks_per_view": cpv, "notes": notes,
               "written": [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]}
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"{len(items)} deliverables: {k.fmt(total['views'])} views, engagement {k.pct(eng, 2)}, "
              f"{k.fmt(total['clicks'])} link clicks")
        for n in notes[1:-1]:
            print("note:", n)
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
