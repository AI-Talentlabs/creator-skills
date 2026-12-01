---
name: campaign-recap
description: Build the post-campaign recap a sponsor or brand partner asks for, with totals, per-deliverable view and link-click charts, engagement rate and what was delivered against the agreement, from a CSV of deliverables using a bundled offline script. Use when a sponsored campaign has finished and someone needs a sponsor report, campaign results or a brand recap. Not for pricing the next deal (rate-card), a pitch deck of the channel (creator-media-kit) or planning the sponsored shoot (campaign-brief).
license: Apache-2.0
---

# Campaign recap

Ask for one row per deliverable with its platform, posted date and the figures the platform reports: views, likes, comments, shares, saves, link clicks and reach where available. Ask for the brand, campaign name, the date the numbers were read and how many deliverables the agreement lists.

```sh
python3 "/path/to/campaign-recap/scripts/campaign_recap.py" campaign.csv --brand "Northwind Glazes" --campaign "Autumn glaze kit" --as-of 2026-11-30 --promised 4
```

The page shows total views, engagement rate, link clicks and click rate, a chart per deliverable and a full table, with the read date on top. It is a standalone file the creator can send or print to PDF.

Keep figures exactly as reported. Missing numbers stay blank with a note; never estimate them. Total views are plays and can count one person many times, so never present them as unique reach, and never add per-post reach together. If fewer deliverables went out than agreed, say so plainly. Add one or two lines of qualitative results the creator can support, such as notable comments, and remind them to attach dated platform screenshots. Do not include viewers' personal details.

## Try it

> The glaze kit campaign is done. Here are the numbers for each post. Make the recap for the brand.

## Worked example

`examples/analytics/campaign.csv` is a fictional four-deliverable campaign; `examples/analytics/campaign-recap.html` shows 54.4K views and 626 link clicks, and notes that one Reel has no click figure.

## Source

The FTC's Disclosures 101 for Social Media Influencers covers what a sponsored post must disclose, read 1 December 2026; confirm each post carried the agreed disclosure before reporting. [Read the source](https://www.ftc.gov/business-guidance/resources/disclosures-101-social-media-influencers).
