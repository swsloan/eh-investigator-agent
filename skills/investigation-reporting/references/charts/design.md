# Chart design, in the ExtraHop design language

**`../brand.md` is the authority on the ExtraHop brand** — colors, typography, the Sapphire→Plum gradient, and the status palette. Read it before building anything visual, and treat its values as canonical. This file does not restate the brand; it adds the layer the brand system doesn't cover: how those elements behave in a *chart*, where marks are small, adjacent, and have to stay separable in print and for colorblind readers.

Contents:
- [Brand, applied to charts](#brand-applied-to-charts)
- [Verified chart palettes](#verified-chart-palettes)
- [Typography in a figure](#typography-in-a-figure)
- [Pick the form from the data's job](#pick-the-form-from-the-datas-job)
- [Marks](#marks)
- [Labels, legends and accessibility](#labels-legends-and-accessibility)
- [Axes and scales](#axes-and-scales)
- [Anti-patterns](#anti-patterns)

---

## Brand, applied to charts

Charts follow `../brand.md`'s diagram rule and its chart refinements (*Applying it*).

Role mapping:

| Chart role | Brand element |
|---|---|
| Axis labels, titles, annotations | Sapphire `#261F63` for headings; Medium Gray `#898A8D` for secondary text |
| The single series a figure is about | One accent, chosen per artifact and used consistently |
| Baseline, control, "before", unaffected peers | Medium Gray `#898A8D` — it is meant to recede |
| Two or three peer series | Accents, in the fixed order below |
| Gridlines, rules | A light gray, well below the data in weight |

## Verified chart palettes

These were checked against a light surface for lightness band, chroma, colorblind separation (protanopia/deuteranopia), normal-vision separation, and contrast. Use them as given rather than picking new values by eye.

**Baseline versus subject — the common case in an incident report.** Medium Gray for the thing that didn't change, one accent for the thing that did:

| Role | Hex | Source |
|---|---|---|
| Baseline / control / unaffected | `#898A8D` | Brand Medium Gray |
| The subject series | `#F05918` | Brand Tangerine (or another accent, used consistently) |

Verified: colorblind separation ΔE 14.0 (protan), normal-vision 20.2, contrast ≥3:1. The gray is deliberately near-zero chroma — a checker calling it "gray" is describing the intent.

**Two or three peer series**, when the figure compares equals rather than a baseline against a subject:

| Slot | Hex | Source |
|---|---|---|
| 1 | `#EC0889` | Brand Magenta |
| 2 | `#0089C2` | Brand Cyan, one step darker |
| 3 | `#F05918` | Brand Tangerine |

Verified: all checks pass — worst adjacent colorblind separation ΔE 13.1, normal-vision 33.0, contrast ≥3:1.

Use brand Cyan `#00AAEF` only for large filled marks and `#0089C2` for lines, dots and thin bars; Lime `#DAED43` only on dark backgrounds and fills (contrast figures in `../brand.md`).

**Stop at three series.** A fourth hue that stays on-brand *and* survives every check on a white canvas doesn't really exist. A figure needing four categorical series is almost always two figures or a small-multiples grid — and splitting it is also the more restrained, more ExtraHop-looking answer.

Inside any investigation-reporting template, use the template's `:root` tokens (`embedding.md`) — they also flip correctly when the viewer shows the report in dark theme; the palettes above are for standalone figures.

## Typography in a figure

Font per `../brand.md`. Labels and tick values at Regular; the one or two numbers the caption turns on at Bold. Chart text is in ink colors — Sapphire for a title, Medium Gray for secondary — never the series color; the mark beside it already carries identity.

## Pick the form from the data's job

Ask what the reader is meant to *do* with the numbers, not what type the data is.

| The job | Form |
|---|---|
| Follow a value over time | Line. One panel per measure |
| Compare magnitudes across named things | Horizontal bars, sorted |
| Show a spread, not just a middle | Range plot (dots at p50/p90/p99), or a histogram |
| Compare two states of the same things | Paired dots (dumbbell), or ratio bars against a 1x line |
| Show one number | A stat tile. Not a chart |
| Show three numbers | A sentence or a small table. Still not a chart |

Bars encode length from a zero baseline, so they work only when zero is meaningful and present. Dots encode position, which is what you want on a log axis or when comparing two states.

## Marks

Print and downscaling eat thin strokes, so screen defaults are slightly too delicate:

- Lines **2px**. Markers **≥8px** across, with a 2px surface-colored ring so overlapping points stay separable.
- Bars: **4px rounded** on the data end only, flat against the baseline. Leave a 2px gap of surface color between adjacent bars and between stacked segments.
- Grid: one hairline per gridline, no box around the plot, no gridlines on a category axis.
- The lozenge is a brand shape, not a data mark. Use it for a callout or a label holder if a figure needs one — never as the bar itself.

## Labels, legends and accessibility

- **Direct-label the marks the caption names**, and leave the rest bare. A number on every point is noise; a number on the two points the argument turns on *is* the argument.
- **A legend whenever there are two or more series.** One series needs no legend — the title names it.
- Axis labels carry units — "ms", "Mbps", "requests". A bare number axis makes the reader guess.
- State the window and the sample count somewhere visible. A percentile over six samples should not look as confident as one over six thousand.
- **Never encode identity by color alone.** A printed figure has no tooltip, and roughly 1 in 12 men cannot separate some hue pairs. Direct labels and a legend are the relief.

## Axes and scales

**Log scale when the values span orders of magnitude**, which ExtraHop timings routinely do. On a linear axis everything but the largest value collapses onto the floor. Say so in the caption, and clamp zeros to the axis minimum rather than dropping them silently.

On a log axis use dots or lines, never bars — a bar means "distance from zero", and a log axis has no zero.

**Start a linear bar axis at zero.** Truncating it exaggerates differences.

**Never a dual axis.** Two measures on two y-scales invites the reader to see a correlation you chose by picking the scales. To show two measures moving together, stack two panels sharing one aligned time axis, or index both to a common baseline.

**Annotate the threshold that gives a number meaning** — 100 ms for disk latency, line rate for an interface, an SLO. A number without its threshold is not yet a finding.

## Anti-patterns

Check the finished figure against these:

- A dual axis — the single most common serious chart error
- The Sapphire→Plum gradient used as a data fill
- Sapphire dropped into a categorical set beside mid-tone accents
- Brand Cyan or Lime as a thin line or small marker on white
- More than one accent doing subject duty in a single figure
- A pie chart with more than three slices
- A rainbow sequential ramp; sequential means one hue, light to dark
- Bars on a log axis, or a truncated bar baseline
- Color as the only channel distinguishing series
- A number printed on every mark
- 3D anything, drop shadows, or a background image behind the plot
- A chart carrying a single value that a sentence would carry better
