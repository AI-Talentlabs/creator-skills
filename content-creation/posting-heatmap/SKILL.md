---
name: posting-heatmap
description: Build a weekday-by-hour heatmap of how a creator's past posts performed by when they went out, with post counts in every cell and thin cells greyed out, from a per-post CSV using a bundled offline script. Use when someone asks for the best time or day to post, wants a posting-time heatmap or asks whether their upload times matter. Not for planning a content calendar (content-planner) or one post's results (creator-analytics).
license: Apache-2.0
---

# Posting heatmap

Ask for a per-post export with publish date and time and views, or the metric they care about. Ask what time zone the times are in; most exports use the account's zone, but API data is often UTC.

```sh
python3 "/path/to/posting-heatmap/scripts/posting_heatmap.py" posts.csv --utc-offset 8
```

The page shows median views in each weekday and four-hour block, with the number of posts printed in each cell, a weekday bar chart against the all-posts median and a ranked slot table. `--hours` gives one column per hour; `--min-posts` (default 3) sets how many posts a cell needs before it is ranked.

Report the top slots with their post counts, never as "the best time" when they rest on three posts. Separate what this shows (when the user's past posts did well) from when their audience is online, which YouTube Studio shows in its "When your viewers are on YouTube" card. Do not recommend a schedule change from a heatmap alone: suggest posting in the top two slots on purpose for four weeks, then rerunning the chart. If posts in the newest weeks have had less time to collect views, say so.

## Try it

> Here's every post from the last six months. When should I be posting?

## Worked example

`examples/analytics/posts.csv` is 64 fictional posts. `examples/analytics/posts-heatmap.html` ranks 12 slots with at least three posts each.

## Source

YouTube Studio's audience tab and its "When your viewers are on YouTube" report, read 1 December 2026. [Read the source](https://support.google.com/youtube/answer/9314416?hl=en).
