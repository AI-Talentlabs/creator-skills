import csv
import filecmp
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "content-creation"
EXAMPLES = ROOT / "examples/analytics"
SCRIPTS = {"channel-report": "channel_report.py", "retention-curve": "retention_chart.py",
           "posting-heatmap": "posting_heatmap.py", "format-scorecard": "format_scorecard.py",
           "outlier-posts": "outlier_posts.py", "test-readout": "test_readout.py",
           "campaign-recap": "campaign_recap.py"}
sys.path.insert(0, str(SKILLS / "channel-report/scripts"))
import report_kit as k  # noqa: E402


def run(skill, *args):
    out = subprocess.run([sys.executable, str(SKILLS / skill / "scripts" / SCRIPTS[skill]), *map(str, args)],
                         text=True, capture_output=True)
    return out


class Analytics(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def write(self, name, header, rows):
        path = self.tmp / name
        with path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return path

    def report(self, skill, *args):
        out = run(skill, *args, "--json", "--out", self.tmp / f"{skill}.html", "--svg-dir", self.tmp / skill)
        self.assertEqual(out.returncode, 0, out.stderr)
        html = (self.tmp / f"{skill}.html").read_text()
        self.assertIn('<meta name="viewport"', html)
        self.assertIn("<svg", html)
        self.assertNotIn("<script", html)
        self.assertTrue(list((self.tmp / skill).glob("*.svg")))
        return json.loads(out.stdout)

    def test_every_skill_ships_the_same_chart_kit(self):
        kit = SKILLS / "channel-report/scripts/report_kit.py"
        for skill in SCRIPTS:
            with self.subTest(skill=skill):
                self.assertTrue(filecmp.cmp(kit, SKILLS / skill / "scripts/report_kit.py", shallow=False))

    def test_numbers_dates_and_headers(self):
        self.assertEqual(k.num("1.2K"), 1200)
        self.assertEqual(k.num("3,400"), 3400)
        self.assertEqual(k.num("4.5%"), 4.5)
        self.assertEqual(k.num("2M"), 2_000_000)
        for blank in ("", "-", "n/a", "—", None):
            self.assertIsNone(k.num(blank))
        self.assertEqual(str(k.parse_when("Nov 3, 2026")[0]), "2026-11-03")
        self.assertEqual(k.parse_when("2026-11-03T23:30:00Z", utc_offset=8), (k.parse_when("2026-11-04")[0], 7))
        self.assertEqual(k.fmt(120_740), "120.7K")
        self.assertEqual(k.find_col(["Date", "Retention %"], ("retention",)), "Retention %")

    def test_channel_report_compares_matched_periods_without_adding_followers(self):
        rows = []
        for d in range(56):
            day = f"2026-10-{d + 1:02d}" if d < 31 else f"2026-11-{d - 30:02d}"
            rows.append([day, "YouTube", 1000 + d, 100 if d < 28 else 150, 5, 1, 0])
            rows.append([day, "Instagram", 5000, 0, 0, 0, 0])
        s = self.report("channel-report", self.write("d.csv", ["date", "platform", "followers", "views", "likes",
                                                               "comments", "shares"], rows), "--days", "28")
        self.assertAlmostEqual(s["current"]["views"] / s["previous"]["views"], 1.5)
        self.assertLess(s["current"]["follower_change"], 30)

    def test_zero_views_leave_engagement_undefined(self):
        s = self.report("channel-report", self.write("z.csv", ["date", "views", "likes"],
                                                     [[f"2026-11-{d:02d}", 0, 0] for d in range(1, 15)]), "--days", "7")
        self.assertIsNone(s["current"]["engagement_rate"])

    def test_retention_finds_the_drop_and_its_beat(self):
        rows = [[t, 90 - (30 if t >= 60 else 0) - t / 10] for t in range(0, 181, 5)]
        beats = self.tmp / "beats.txt"
        beats.write_text("0:00 Open\n0:55 Sponsor read\n1:30 Demo\n")
        s = self.report("retention-curve", self.write("r.csv", ["seconds", "Retention %"], rows), "--beats", beats)
        top = s["events"][0]
        self.assertEqual(top["kind"].lower(), "drop")
        self.assertEqual(top["beat"], "Sponsor read")

    def test_heatmap_and_scorecard_refuse_to_rank_thin_groups(self):
        rows = [[f"Post {i}", f"2026-11-{i % 28 + 1:02d} {18 if i % 2 else 8}:00", "Tutorial" if i < 12 else "Vlog",
                 1000 + i * 10] for i in range(14)]
        posts = self.write("p.csv", ["title", "published", "format", "views"], rows)
        heat = self.report("posting-heatmap", posts)
        self.assertTrue(all(c["posts"] >= 3 for c in heat["top_slots"]))
        card = self.report("format-scorecard", posts)
        ranked = {g["group"]: g["ranked"] for g in card["groups"]}
        self.assertEqual(ranked, {"Tutorial": True, "Vlog": False})

    def test_outliers_use_prior_posts_and_skip_new_ones(self):
        rows = [[f"P{i}", f"2026-10-{i + 1:02d}", 5000 if i == 15 else 1000] for i in range(28)]
        s = self.report("outlier-posts", self.write("o.csv", ["title", "published", "views"], rows),
                        "--as-of", "2026-10-30")
        self.assertEqual(s["top"][0]["title"], "P15")
        self.assertAlmostEqual(s["top"][0]["multiple"], 5.0)
        self.assertEqual(s["outliers"], 1)

    def test_readout_calls_clear_wins_and_holds_small_ones(self):
        out = self.report("test-readout", "A=412/9800", "B=511/9650")
        self.assertLess(out["results"][1]["p"], 0.01)
        self.assertTrue(out["verdict"].startswith("higher"))
        small = self.report("test-readout", "A=4/100", "B=9/100")
        self.assertTrue(small["verdict"].startswith("too early"))
        bad = run("test-readout", "A=12/10", "B=1/10")
        self.assertNotEqual(bad.returncode, 0)

    def test_recap_keeps_missing_figures_missing(self):
        s = self.report("campaign-recap", self.write("c.csv", ["deliverable", "views", "link clicks"],
                                                     [["Reel", 1000, ""], ["Video", 3000, 30]]),
                        "--brand", "B", "--campaign", "C", "--promised", "3")
        self.assertEqual(s["totals"]["views"], 4000)
        self.assertEqual(s["totals"]["clicks"], 30)
        self.assertAlmostEqual(s["clicks_per_view"], 0.01)
        self.assertTrue(any("agreement lists 3" in n for n in s["notes"]))

    def test_examples_regenerate_in_text_and_json(self):
        self.assertEqual(run("channel-report", EXAMPLES / "daily.csv", "--out", self.tmp / "t.html").returncode, 0)
        for skill, args in (("channel-report", [EXAMPLES / "daily.csv"]),
                            ("posting-heatmap", [EXAMPLES / "posts.csv"]),
                            ("retention-curve", [EXAMPLES / "retention.csv", "--beats", EXAMPLES / "beats.txt"])):
            with self.subTest(skill=skill):
                self.report(skill, *args)

    def test_review_regressions(self):
        rows = [[f"2026-10-{d:02d}", 100] for d in range(1, 31)]
        s = self.report("channel-report", self.write("p.csv", ["date", "views"], rows), "--days", "28")
        self.assertIsNone(s["views_change"])
        path = self.tmp / "semi.csv"
        path.write_text("date;views;likes\n" + "".join(f'"Nov {d}, 2026";"1,000";"5"\n' for d in range(1, 15)))
        self.assertEqual(self.report("channel-report", path, "--days", "7")["current"]["views"], 7000)
        mixed = [[f"2026-11-{d:02d}", "YouTube", 100 + d, "", 50] for d in range(1, 15)]
        mixed += [[f"2026-11-{d:02d}", "TikTok", "", 3, 50] for d in range(1, 15)]
        s = self.report("channel-report", self.write("m.csv", ["date", "platform", "followers", "followers gained",
                                                               "views"], mixed), "--days", "7")
        self.assertEqual(s["current"]["follower_change"], 7 + 21)
        gaps = [[f"2026-11-{d:02d}", 100, 5, 5 if d > 7 else ""] for d in range(1, 15)]
        s = self.report("channel-report", self.write("g.csv", ["date", "views", "likes", "comments"], gaps), "--days", "7")
        self.assertAlmostEqual(s["current"]["engagement_rate"], 0.10)
        self.assertIsNone(s["previous"]["engagement_rate"])
        ratio = [[i / 20, 1.8 - i * 0.05] for i in range(21)]
        s = self.report("retention-curve", self.write("w.csv", ["elapsedVideoTimeRatio", "audienceWatchRatio"], ratio),
                        "--duration", "200")
        self.assertAlmostEqual(s["start_pct"], 180)
        card = self.report("format-scorecard", self.write("f.csv", ["title", "published", "format", "views"],
                                                          [[f"P{i}", "" if i == 0 else "2026-11-01", "Vlog", 10] for i in range(6)]))
        self.assertEqual(card["groups"][0]["posts"], 6)
        same_hour = [["Late", "2026-10-30 08:45", 9000]] + [[f"P{i}", f"2026-10-{i + 1:02d} 08:10", 1000] for i in range(29)]
        s = self.report("outlier-posts", self.write("h.csv", ["title", "published", "views"], same_hour), "--as-of", "2026-11-30")
        self.assertEqual(s["top"][0]["normal"], 1000)
        empty = run("outlier-posts", self.write("e.csv", ["title", "published", "views"], [["A", "2026-11-01", ""]]),
                    "--as-of", "2026-11-30")
        self.assertEqual(empty.returncode, 2)
        recap = self.report("campaign-recap", self.write("r.csv", ["deliverable", "views", "likes", "comments"],
                                                         [["A", 1000, 100, 10], ["B", 1000, 100, ""]]),
                            "--brand", "B", "--campaign", "C")
        self.assertAlmostEqual(recap["engagement_rate"], 0.11)

    def test_bad_input_is_a_clear_error(self):
        out = run("channel-report", self.write("bad.csv", ["foo", "bar"], [[1, 2]]))
        self.assertEqual(out.returncode, 2)
        self.assertIn("error:", out.stderr)


if __name__ == "__main__":
    unittest.main()
