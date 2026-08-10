# Power BI

## Making it look right, three steps

The layout, the visuals and the measures are already in the file. Two things
cannot be set from outside Power BI, so they are two imports and one setting.

**1. The theme.** View > Themes > Browse for themes >
`assets/zomato_retention_theme.json`. White text, transparent visual
backgrounds, red as the first data colour, gridlines dialled down.

**2. The canvas size.** Format pane (with nothing selected) > Canvas settings >
Type: Custom, Width 1600, Height 1000. This has to match the background image or
the panels will not line up with the charts.

**3. The background.** Format pane > Canvas background > Browse >
`assets/dashboard_background.png`, Image fit: **Fit**, Transparency **0%**.

That last one is what does the work. The frosted panels, the header and the
section labels are all painted into the image, and the visuals are positioned to
sit inside them with transparent backgrounds. It is how most polished Power BI
reports are built, because Power BI has no rounded corners or blur of its own.

## A note on branding

The palette uses Zomato's red, #E23744, and the header says "Portfolio project.
Synthetic data. Not Zomato data."

No Zomato logo, and nothing claiming this is Zomato's dashboard. The data is
invented, and a recruiter who thinks otherwise is a worse outcome than a slightly
plainer header. The red is a colour, and saying a project is inspired by a
company is different from implying you worked there.

## Which file to open

**`zomato_dashboard.pbip`.** That is the complete one: the data model, the
measures, and all 19 visuals across three pages.

It uses PBIR, the enhanced report format, where every visual is its own JSON file
under `definition/pages/`. That is what makes a report readable on GitHub, and
what makes it possible to build one outside Desktop. It needs
**File > Options > Preview features > Enhanced report format** switched on, which
it already is on this machine.

`zomato_retention.pbip` is the earlier version with the same model and no
visuals. Both point at the same semantic model, so nothing is duplicated. Once
the full one opens cleanly, delete `zomato_retention.pbip` and
`zomato_retention.Report/`.

## Opening it

Double click the `.pbip`. Power BI Desktop opens it as a project.

Everything except the visuals is already built: the data connection, all 33
columns with their types, four helper columns so the bands sort in a sensible
order instead of alphabetically, and 20 measures with descriptions attached.

If Desktop says the project format is not enabled, turn it on in
**File > Options and settings > Options > Preview features > Power BI Project
(.pbip) save option**, then restart.

If the data will not load, the folder path is wrong. It is set in one place, a
parameter called `DataFolder`. Change it in **Transform data > Manage
parameters** to wherever `data/processed/` sits on your machine.

## One thing that caught me out

The band columns are set to sort by a helper column, so that "11-20 late" comes
after "1-10 late" instead of before it, which is what alphabetical order would
give.

The first version of those helper columns worked the band text out and then
turned it back into a number:

```
rating_band_order = SWITCH(mart[first_order_rating_band], "1-2", 1, "3", 2, ...)
```

Power BI refused to load it: *A circular dependency was detected*. Sorting column
A by column B, where B reads column A, is a loop. The engine cannot decide which
one to calculate first.

The fix is to work the sort order out from the underlying number instead, so it
never touches the band:

```
rating_band_order =
IF(ISBLANK(mart[first_order_rating]), 5,
    SWITCH(TRUE(),
        mart[first_order_rating] <= 2, 1,
        mart[first_order_rating] = 3, 2,
        mart[first_order_rating] = 4, 3,
        4))
```

Same for delivery, which reads `first_order_minutes_late`, and discount, which
reads `first_order_discount_pct`. Worth knowing, because custom sort order is
something almost every Power BI report needs and this is the usual way it breaks.

When you have built the pages, **File > Save as > .pbix** and commit that
alongside the project.

## Why a project rather than a .pbix

A `.pbix` is a binary file with a compiled model inside it. Nothing outside Power
BI Desktop can write one. A `.pbip` is the same thing in plain text, which means
it can be built here, and it also means a reviewer can read the DAX on GitHub
without downloading anything and opening Desktop.

## The measures

Grouped into three folders in the field list, matching the three pages. Every one
has a description, so hovering over it in Desktop explains what it does and why.

| Folder | Measure | What it is |
|---|---|---|
| 1 Retention | Eligible Customers | Customers who have had a full 30 days to come back |
| | Repeat Customers | Of those, the ones who did |
| | 30 Day Repeat Rate | The headline KPI |
| | Customers With A First Order | Everyone, including those excluded from the KPI |
| | Excluded, Not Enough Time | The gap between the two, shown rather than hidden |
| | Repeat Rate CI Low / High | 95% confidence interval, Wilson method |
| | Repeat Rate With Interval | Both as one line of text, for a card |
| 2 Delivery | Avg Minutes Late | Average minutes past the promised time |
| | Late First Orders | First orders more than ten minutes late |
| | Late First Orders % | The same as a share |
| | On Time Repeat Rate | Repeat rate counting only on time deliveries |
| | Delivery Gap | How much higher the rate is when delivery goes right |
| 3 Opportunity | Median Second Order Value | What a recovered customer is worth |
| | Fixable Share | ASSUMPTION, 33% |
| | Adjusted Uplift | ASSUMPTION, 9.8 points from the model |
| | Customers Addressed | SCENARIO |
| | Extra Repeat Customers | SCENARIO |
| | Incremental Order Value | SCENARIO |
| | Repeat Rate After | SCENARIO |

The two assumptions are measures rather than numbers typed into a formula, so
changing one updates every figure on the opportunity page.

## Building the three pages

Restrained formatting. No 3D, no gauges, no gradients. Titles that say what the
chart shows rather than what it plots.

### Page 1, Retention overview. What is happening?

| Position | Visual | Fields |
|---|---|---|
| Top left | Card | `Repeat Rate With Interval`. Title: "30 day repeat rate" |
| Top middle | Card | `Eligible Customers` |
| Top right | Card | `Excluded, Not Enough Time`. Subtitle: "first order too recent to judge" |
| Middle, full width | Line chart | Axis `cohort_month`, value `30 Day Repeat Rate`. Title: "Retention has held flat for 13 months" |
| Bottom left | Bar chart | Axis `city`, value `30 Day Repeat Rate`, sorted descending |
| Bottom right | Bar chart | Axis `acquisition_channel`, value `30 Day Repeat Rate`, sorted descending |

On the line chart, add a constant line at the overall rate under Analytics. The
point of the page is that the line is flat, and a reader needs something to
judge flatness against.

### Page 2, Why they leave. Why?

| Position | Visual | Fields |
|---|---|---|
| Top left | Bar chart | Axis `first_order_late_band`, value `30 Day Repeat Rate`. Title: "Every ten minutes late costs repeat customers" |
| Top right | Bar chart | Axis `first_order_rating_band`, value `30 Day Repeat Rate` |
| Bottom left | Line chart | Axis `discount_band`, value `30 Day Repeat Rate`, legend `acquisition_channel`. Title: "Discounting looks worse than it is until you split by channel" |
| Bottom right | Table | Rows `city`, columns `30 Day Repeat Rate`, `On Time Repeat Rate`, `Delivery Gap`, `Avg Minutes Late` |
| Left edge | Slicer | `city` |

The city slicer is the point of the page. Filter to Bengaluru and the delivery
bars stay steep while the city looks mid table, which is the whole argument in
one interaction.

Sort the table by `Delivery Gap` descending. Bengaluru goes to the top.

### Page 3, What to do. Who and how much?

| Position | Visual | Fields |
|---|---|---|
| Top left | Card | `Late First Orders` |
| Top middle | Card | `Extra Repeat Customers` |
| Top right | Card | `Incremental Order Value` |
| Middle left | Bar chart | Axis `city`, value `Late First Orders %`, sorted descending. Title: "Where the late first orders are" |
| Middle right | Two cards | `30 Day Repeat Rate` and `Repeat Rate After`, side by side |
| Bottom | Text box | The recommendation and its limits, copied from `docs/business_recommendations.md` |

Put the limits on the same page as the number. A scenario shown without its
assumptions gets quoted back as a forecast.

Label the three cards at the top OBSERVED, SCENARIO, SCENARIO. It looks blunt and
it stops the conversation going wrong.

## What the dashboard has to answer

1. What is happening? 28.9% of new customers come back within 30 days, and that has not moved in 13 months.
2. Why? Delivery time, more than anything else the business controls.
3. Who should we focus on? New customers in Bengaluru and Mumbai, where 45% and 36% of first orders arrive late.
4. What should we do? Guarantee delivery time on first orders in those two cities, and test it rather than roll it out.

## Screenshot

One page, so one image: `screenshots/dashboard.png`. The README at the repo root
shows it, because almost nobody browsing a GitHub repository will download a
project file and open Power BI to see what was built.

Collapse the side panes, set zoom to Fit to page, and capture the canvas only.
