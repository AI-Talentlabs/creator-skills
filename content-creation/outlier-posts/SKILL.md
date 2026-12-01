---
name: outlier-posts
description: Find a creator's breakout and underperforming posts by scoring each post against the median of the posts before it, with a bundled offline script that charts the multiples, skips posts too new to judge and lists what to study. Use when someone asks which posts went viral or overperformed, what their best videos were or which posts flopped. Not for comparing whole formats or series (format-scorecard) or another creator's channel (creator-benchmark).
license: Apache-2.0
---

# Outlier posts

Ask for a per-post export with publish dates and views or another metric, and the date it was exported.

```sh
python3 "/path/to/outlier-posts/scripts/outlier_posts.py" posts.csv --as-of 2026-11-30
```

A post's normal is the median of the 10 posts before it (`--baseline`), so the bar rises as the channel grows and early posts aren't judged against today's numbers. Posts under 7 days old (`--min-age`) are listed as too new. Outliers are 2× or more (`--threshold`). The page has a bar chart of the top multiples, every post against the rolling normal and a full table.

List the top outliers with their multiples, then ask the user what they share: topic, title pattern, hook, thumbnail, length, collaboration or outside traffic such as a share from a bigger account. Treat one outlier as a lead to test, not a rule. Do not call a post a flop without checking its age and whether it was meant for a smaller audience. Never invent why a post broke out; ask, or name it as a guess.

## Try it

> Here's my video list with views. Which ones overperformed and what should I learn from them?

## Worked example

In `examples/analytics/posts.csv`, a fictional ash-glaze test scored 5.4× the posts before it; see `examples/analytics/posts-outliers.html`.

## Source

YouTube Studio's Content tab and the YouTube Analytics API `video` dimension, read 1 December 2026. [Read the source](https://developers.google.com/youtube/analytics/channel_reports).
