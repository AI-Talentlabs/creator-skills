---
name: test-readout
description: Read out a finished A/B test such as two thumbnails, titles, hooks, link placements or email subject lines from counts of successes and trials, with a bundled offline script that charts each rate with its 95% range, tests the difference and says whether to call it or how many more views are needed. Use when someone has numbers from a split test and asks which version won or whether a difference is real. Not for designing a test or reading uncontrolled before-and-after posts (creator-analytics).
license: Apache-2.0
---

# Test readout

Get counts, not just rates: clicks and impressions, taps and views, sign-ups and visitors. Confirm the variants ran at the same time to comparable audiences. If only percentages exist, ask for the counts; a rate without a denominator cannot be tested.

```sh
python3 "/path/to/test-readout/scripts/test_readout.py" "Thumbnail A=412/9800" "Thumbnail B=511/9650" --what "click-through rate"
```

Put the control first. A CSV with variant, successes and trials columns works with `--csv`. The page shows each rate with its 95% range (Agresti-Coull), the difference in percentage points, a two-proportion z-test against the control and a verdict. With three or more variants it applies a Bonferroni correction. Under 10 successes or failures in a variant it says "too early"; with no clear difference it estimates the sample per variant needed for 80% power.

State the verdict and the percentage-point gap, then one practical line on what to do. Do not call a winner from a p-value alone if the variants ran on different days or audiences. Never encourage stopping a test early because it looks good. If YouTube's Test & compare picked a winner by watch time share, report that result instead; it measures something different from clicks.

## Try it

> Thumbnail A got 412 clicks from 9,800 impressions and B got 511 from 9,650. Did B actually win?

## Worked example

That fictional test gives 4.20% against 5.30%, +1.09 points, p < 0.001; see `examples/analytics/thumbnail-test-readout.html`.

## Source

Comparing two proportions and Agresti-Coull intervals follow the NIST/SEMATECH e-Handbook of Statistical Methods, read 1 December 2026. [Read the source](https://www.itl.nist.gov/div898/handbook/prc/section3/prc33.htm).
