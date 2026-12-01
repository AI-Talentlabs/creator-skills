---
name: retention-curve
description: Chart a video's audience retention curve from a YouTube Studio or API export with a bundled offline script, mark the steepest drops and rewatch spikes against the script's beats or chapters, and turn them into specific edit notes for the next video. Use when someone shares retention data, an audience retention graph export or asks where viewers leave a video. Not for writing new openings (hook-lab) or general post metrics (creator-analytics).
license: Apache-2.0
---

# Retention curve

Ask for the retention export and, if they have it, the video's beats or chapters with timestamps. The script accepts seconds, `m:ss` or YouTube's `elapsedVideoTimeRatio` for time, and a percentage or `audienceWatchRatio` for retention. A beats file is plain lines such as `1:34 Sponsor read`.

```sh
python3 "/path/to/retention-curve/scripts/retention_chart.py" retention.csv --beats beats.txt
```

It writes an HTML page with the curve, shaded drops and spikes labelled with the beat they fall in, the share still watching at 0:30 and at the end, and a ranked table. Pass `--duration` when time is a ratio, `--window` to change the drop window, and `--json` or `--svg-dir` as for the other analytics skills.

Turn each top drop into one edit note tied to its beat, such as "cut the 12-second bumper at 0:28" or "move the sponsor read after the reveal". A spike usually means a rewatch or a skip landing; say which is more likely and why. Above 100% at the start means rewatches, not an error. Do not claim a reason for a drop as fact: the curve shows where people left, not why. Never compare raw curves of videos with very different lengths; compare the share at the same moment or the same beat instead.

## Try it

> Here's the retention export for my last video and my chapter list. Show me where people leave and what I should cut next time.

## Worked example

`examples/analytics/retention.csv` and `beats.txt` are a fictional 4-minute tutorial. The report in `examples/analytics/retention-report.html` marks a 12.6-point drop during the sponsor read.

## Source

YouTube's audience retention help explains relative and absolute retention, spikes and dips, and that values above 100% mean rewatching; `audienceWatchRatio` and `elapsedVideoTimeRatio` are documented in the YouTube Analytics API, read 1 December 2026. [Read the source](https://support.google.com/youtube/answer/9314415?hl=en).
