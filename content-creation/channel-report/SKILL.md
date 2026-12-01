---
name: channel-report
description: Turn a daily channel analytics CSV (views, followers, likes, comments, shares, one or more platforms) into a one-page visual HTML report with this period against the last, view and follower trends, weekly engagement rate and best weekday, using a bundled offline script. Use when someone shares a daily or dashboard export and asks for a channel report, monthly recap, growth chart or how the channel is trending. Not for explaining one post's numbers or designing a test (creator-analytics) or comparing against another creator (creator-benchmark).
license: Apache-2.0
---

# Channel report

Ask for the export, the period to report on (default 28 days) and the platform if the file mixes several. Daily rows with `date` and any of `followers`, `views`, `likes`, `comments` and `shares` work; the AI Talent Labs dashboard CSV template matches. YouTube Studio, TikTok and Instagram exports usually work as-is, because the script matches common header names and reads `1.2K`, `3,400` and `4.5%`.

Run the bundled script beside this SKILL.md, never a copy from elsewhere:

```sh
python3 "/path/to/channel-report/scripts/channel_report.py" daily.csv --days 28
```

It writes `daily-report.html`, a self-contained page with inline charts that opens offline, prints cleanly and fits a phone. Add `--svg-dir charts/` for slide-ready SVG files and `--json` for numbers you can quote. Name an unrecognised column with `--views-col`, `--date-col` and so on.

Give the user the file and three or four plain sentences from the JSON: views against the previous period, follower change, engagement rate change in percentage points, and the best weekday if one is named. Quote the script's notes when they apply. Never add follower counts across platforms as if they were unique people, and do not fill missing days or invent a previous period the file doesn't cover. A trend line says what changed, not why; send cause questions and next tests to creator-analytics.

## Try it

> Here's my last 90 days from the dashboard. Make me a channel report for the last 28 days and tell me the three things that matter.

## Worked example

`examples/analytics/daily.csv` is a fictional pottery channel with 120 days on YouTube and Instagram. `examples/analytics/daily-report.html` is the report the script produced from it.

## Source

Metric names follow the YouTube Analytics API channel reports (views, likes, comments, shares, subscribersGained), read 1 December 2026. [Read the source](https://developers.google.com/youtube/analytics/metrics).
