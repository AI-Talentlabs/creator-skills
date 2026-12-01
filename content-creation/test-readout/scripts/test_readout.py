#!/usr/bin/env python3
"""Read out an A/B test of two or more variants: rates with 95% ranges, the difference, and whether to call it.

Pass each variant as NAME=SUCCESSES/TRIALS, such as clicks/impressions or link taps/views:
    test_readout.py "Thumbnail A=412/9800" "Thumbnail B=511/9650"
or a CSV with variant, successes and trials columns. Ranges use the Agresti-Coull method; the call
uses a two-sided two-proportion z-test against the first variant.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_kit as k  # noqa: E402

Z95 = 1.959964
VARIANT = ("variant", "version", "arm", "name", "option", "test")
SUCCESS = ("successes", "clicks", "conversions", "events", "taps", "link clicks", "signups")
TRIALS = ("trials", "impressions", "views", "visitors", "sends", "reach", "exposures")


def agresti_coull(x: float, n: float) -> tuple[float, float, float]:
    nt = n + Z95 ** 2
    pt = (x + Z95 ** 2 / 2) / nt
    half = Z95 * math.sqrt(pt * (1 - pt) / nt)
    return x / n, max(0.0, pt - half), min(1.0, pt + half)


def z_test(x1, n1, x2, n2) -> tuple[float, float]:
    pooled = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 0.0, 1.0
    z = (x2 / n2 - x1 / n1) / se
    return z, math.erfc(abs(z) / math.sqrt(2))


def needed_per_variant(p1: float, p2: float) -> int | None:
    """Rough sample per variant to detect p1 vs p2 with 95% confidence and 80% power."""
    if p1 == p2 or not 0 < p1 < 1 or not 0 < p2 < 1:
        return None
    pbar = (p1 + p2) / 2
    num = (Z95 * math.sqrt(2 * pbar * (1 - pbar)) + 0.841621 * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return math.ceil(num / (p1 - p2) ** 2)


def pval_text(p: float) -> str:
    return "p<0.001" if p < 0.001 else f"p={p:.3f}"


def parse_args_variants(items):
    out = []
    for item in items:
        m = re.fullmatch(r"\s*(.+?)\s*=\s*([\d,._]+)\s*/\s*([\d,._]+)\s*", item)
        if not m:
            raise k.DataError(f"{item!r}: write NAME=SUCCESSES/TRIALS, such as 'A=412/9800'")
        out.append((m.group(1), k.num(m.group(2)), k.num(m.group(3))))
    return out


def parse_csv(path, args):
    header, rows = k.read_csv(path)
    vc = k.find_col(header, VARIANT, args.variant_col, what="variant")
    sc = k.find_col(header, SUCCESS, args.successes_col, what="successes")
    tc = k.find_col(header, TRIALS, args.trials_col, what="trials")
    return [(r[vc], k.num(r[sc]), k.num(r[tc])) for r in rows]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog=__doc__.split("\n\n", 1)[1])
    p.add_argument("variants", nargs="*", help="NAME=SUCCESSES/TRIALS, the control first")
    p.add_argument("--csv", help="CSV with variant, successes and trials columns")
    p.add_argument("--what", default="click-through rate", help="what the rate is, for labels")
    p.add_argument("--title")
    for name in ("variant", "successes", "trials"):
        p.add_argument(f"--{name}-col")
    k.add_output_args(p, "ab-readout.html")
    args = p.parse_args(argv)
    try:
        if bool(args.csv) == bool(args.variants):
            raise k.DataError("give variants on the command line or --csv, not both or neither")
        variants = parse_csv(args.csv, args) if args.csv else parse_args_variants(args.variants)
        if len(variants) < 2:
            raise k.DataError("need at least two variants")
        for name, x, n in variants:
            if x is None or n is None or n <= 0 or x < 0 or x > n or x != int(x) or n != int(n):
                raise k.DataError(f"{name}: successes and trials must be whole numbers with 0 <= successes <= trials > 0")
    except (k.DataError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    (cname, cx, cn) = variants[0]
    results = []
    for i, (name, x, n) in enumerate(variants):
        rate, lo, hi = agresti_coull(x, n)
        r = {"variant": name, "successes": int(x), "trials": int(n), "rate": rate, "low": lo, "high": hi}
        if i:
            z, pval = z_test(cx, cn, x, n)
            r.update({"diff_pts": (rate - cx / cn) * 100, "relative": k.ratio(rate - cx / cn, cx / cn), "z": z, "p": pval,
                      "needed_per_variant": needed_per_variant(cx / cn, rate)})
            small = min(cx, x) < 10 or min(cn - cx, n - x) < 10
            alpha = 0.05 / (len(variants) - 1)
            if small:
                verdict = "too early: fewer than 10 successes (or failures) in a variant"
            elif pval < alpha:
                verdict = f"{'higher' if rate > cx / cn else 'lower'} than {cname}, unlikely to be chance ({pval_text(pval)})"
            else:
                need = r["needed_per_variant"]
                verdict = ("no clear difference yet" + (f"; about {need:,} per variant would be needed to detect a gap this size"
                                                         if need else ""))
            r["verdict"] = verdict
        results.append(r)
    charts = {"rates": k.interval_chart([(r["variant"], r["low"], r["rate"], r["high"], None) for r in results],
                                        label=f"{args.what} with 95% ranges", v_fmt=lambda v: k.pct(v, 2))}
    headline = results[1]["verdict"] if len(results) == 2 else "; ".join(f"{r['variant']}: {r['verdict']}" for r in results[1:])
    notes = ["Decide the sample size before starting and read the result once; checking daily and stopping on a good day "
             "makes false wins likely.",
             "Each variant should get the same audience, placement and dates. A test run on different weeks is not a test.",
             "If the platform ran the test for you (YouTube's Test & compare reports watch time share), use its result "
             "instead of recalculating; it measures something different from clicks."]
    if len(variants) > 2:
        notes.insert(0, f"{len(variants) - 1} comparisons against {cname}, so each needs p below {0.05 / (len(variants) - 1):.3f} (Bonferroni).")
    parts = [k.cards([(r["variant"], k.pct(r["rate"], 2), f"{r['successes']:,} of {r['trials']:,}") for r in results]),
             k.section("Verdict", f"<p><strong>{k.esc(headline[:1].upper() + headline[1:])}</strong></p>"),
             k.section("Rates with 95% ranges", charts["rates"], note="If the ranges overlap a lot, the gap may be noise."),
             k.section("Numbers", k.table(["Variant", "Successes", "Trials", "Rate", "95% range", f"vs {cname}", "p"],
                       [[r["variant"], f"{r['successes']:,}", f"{r['trials']:,}", k.pct(r["rate"], 2),
                         f"{k.pct(r['low'], 2)} to {k.pct(r['high'], 2)}",
                         "control" if "diff_pts" not in r else f"{r['diff_pts']:+.2f} pts", pval_text(r["p"])[1:].lstrip("=") if "p" in r else ""]
                        for r in results])),
             k.section("Read this first", k.bullets(notes))]
    html_text = k.page(args.title or "A/B test readout", f"{args.what}, {cname} as the control", parts,
                       source=Path(args.csv).name if args.csv else "command-line counts")
    out = args.out or (Path(args.csv).with_name(Path(args.csv).stem + "-readout.html") if args.csv else Path("ab-readout.html"))
    summary = {"what": args.what, "control": cname, "results": results, "verdict": headline,
               "written": [str(w) for w in k.save(out, html_text, charts, args.svg_dir)]}
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for r in results:
            print(f"{r['variant']}: {k.pct(r['rate'], 2)} ({k.pct(r['low'], 2)} to {k.pct(r['high'], 2)})"
                  + (f"  {r['diff_pts']:+.2f} pts, {pval_text(r['p'])}" if "p" in r else "  control"))
        print("verdict:", headline)
        print("wrote", ", ".join(summary["written"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
