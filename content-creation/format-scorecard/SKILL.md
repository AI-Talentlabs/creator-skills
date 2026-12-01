---
name: format-scorecard
description: Compare how formats, topics, pillars or series perform with a bundled offline script that plots every post as a dot beside its group's median and post count, ranks only groups with enough posts and flags overlaps that could be noise. Use when someone asks which format, topic, content type or series works best or what to make more of. Not for one-off outlier posts (outlier-posts) or picking a single thumbnail or title from a controlled test (test-readout).
license: Apache-2.0
---

# Format scorecard

Ask for a per-post export with a column that labels each post's format, topic, pillar or series. If the export has none, help the user add one column by hand before running anything; do not guess labels from titles silently.

```sh
python3 "/path/to/format-scorecard/scripts/format_scorecard.py" posts.csv --by format
```

Each group gets a row of dots, one per post, with its median as a bar, so a single viral post cannot carry a format. Groups below `--min-posts` (default 5) show in grey and are not ranked. Use `--metric` for another column, and `--per impressions` to compare rates instead of counts.

Give the ranked groups with their post counts and medians, and quote the overlap note when the middle halves overlap. Formats differ in topic, length and post age, so present the result as "Glaze tests have done best so far", not "glaze tests cause more views". Never recommend dropping a format on fewer than five posts. Suggest one test that keeps the topic fixed and changes only the format.

## Try it

> Here's my post export with a format column. Which kind of video should I make more of?

## Worked example

On the 64 fictional posts in `examples/analytics/posts.csv`, glaze tests lead with a median of 5,078 views from 10 posts; see `examples/analytics/posts-scorecard.html`.

## Source

Using medians and interquartile ranges for skewed counts follows the NIST/SEMATECH e-Handbook of Statistical Methods, read 1 December 2026. [Read the source](https://www.itl.nist.gov/div898/handbook/eda/section3/boxplot.htm).
