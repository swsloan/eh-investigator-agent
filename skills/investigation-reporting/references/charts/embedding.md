# Getting the figure onto the report page

The investigation-reporting templates are a finished design system. A figure has to look like it belongs there, survive the light/dark theme switch, and survive the app's PDF export. This file covers the generator shape, the markup, the color contract, and what to verify.

Contents:
- [The generator](#the-generator)
- [Markup](#markup)
- [Color: borrow, don't invent](#color-borrow-dont-invent)
- [What the printed medium changes](#what-the-printed-medium-changes)
- [Captions and the evidence chain](#captions-and-the-evidence-chain)
- [Verification](#verification)
- [The PDF path](#the-pdf-path)

---

## The generator

Write a script under `scratch/` that reads the extraction JSON and emits SVG, then injects it at a marker in the report HTML. Keeping it a script — rather than typing SVG by hand — is what makes the figure reproducible when the data changes. `python3` and `node` are both available in the workspace shell.

```python
# geometry is derived, never hand-placed
def sx(v):  return LEFT + (v - lo) / (hi - lo) * (W - LEFT - RIGHT)
def sy(v):  return TOP + PH - (v / vmax) * PH

pts = " ".join("%.1f,%.1f" % (sx(t), sy(v)) for t, v in series if v is not None)
out.append('<polyline class="s-subject" points="%s" fill="none" stroke-width="2" '
           'stroke-linejoin="round"/>' % pts)
```

Inject at an HTML comment marker so the same script can re-run:

```python
html = html.replace("<!--FIG_LATENCY-->", figure_html)
```

Size the SVG with a `viewBox` and `width="100%"`, plus `style="max-width:100%;height:auto;display:block"`. The report's content column is about 7.5 in; a `viewBox` width of ~700 with a height suited to the content maps onto it cleanly and stays crisp at print resolution because it's vector.

**Static SVG only — no `<script>`.** The app serves workspace files under a Content-Security-Policy that blocks inline and third-party scripts, and the PDF export does not execute scripts. A chart that needs JavaScript to draw renders as an empty box in both.

## Markup

Wrap in a `<figure>` so the caption is bound to the image, and add a small style block of your own **after** the template's `<style>` — **never edit the template's stylesheet**, which `../../SKILL.md` requires to stay byte-identical:

```html
<figure class="fig">
  <svg viewBox="0 0 700 300" width="100%" role="img" …>
    <title>Round-trip time by observation window</title>
    …
  </svg>
  <figcaption><b>Figure 1.</b> Median RTT rose from 10.6 ms to 47.3 ms. Source: E1.</figcaption>
</figure>
```

```css
.fig{margin:14px 0 4px;padding:12px 14px 10px;border:1px solid var(--rule-soft);
     border-radius:8px;background:var(--panel);break-inside:avoid;page-break-inside:avoid}
.fig figcaption{margin-top:8px;font-size:10.5px;line-height:1.45;color:var(--ink-faint)}
.fig .s-base{stroke:var(--info)}   .fig .s-subject{stroke:var(--high)}
.fig .grid{stroke:var(--rule-soft)} .fig text{fill:var(--ink-soft)}
```

Drive mark colors through classes like these rather than hard-coded `stroke="#…"` attributes: the template tokens are redefined for the dark theme, so a token-driven figure follows the page while a hard-coded one stays light-on-light.

`break-inside:avoid` is what stops a figure being sliced across a page boundary. The `<title>` element inside the SVG is the accessible name — screen readers announce it, and it costs one line.

Place the figure **inside the finding it supports**, not in a gallery at the end. The reader meets the evidence where the argument is made.

## Color: borrow, don't invent

`design.md` holds the verified palettes and the brand rules. Inside a report template there is one extra constraint: **the template's `:root` tokens win.** Those documents reserve color for meaning — severity, status, observed-versus-assessed, system role — and a figure arriving with its own palette breaks that contract and reads as foreign on the page.

| Token | Use in a figure |
|---|---|
| `--info` (desaturated slate) | Baseline, control, or unaffected series |
| `--high` / `--critical` | The degraded series — the subject of the figure |
| `--medium` + its `-bg` | An annotation band and its label |
| `--ink`, `--ink-soft`, `--ink-faint` | All text, always |
| `--rule-soft` | Gridlines |

**Status colors mean status.** Using `--critical` for a series that isn't in a critical state breaks the document's color contract just as surely as inventing a new hue.

## What the printed medium changes

Mark sizes and stroke weights are in `design.md`. One thing is specific to a figure that will be printed rather than viewed:

- **There is no hover layer.** Direct labels are doing the job a tooltip would do on a dashboard, which is why the caption should also quote the two or three numbers the argument turns on. A reader with the page on paper has nothing else to interrogate.

## Captions and the evidence chain

`../../SKILL.md` requires every finding to trace to an evidence item. Figures are evidence, so caption them accordingly:

> **Figure 2.** Latency is flat through the house and the ISP edge, then rises sharply
> across two hops inside the ISP. Both destinations show the same profile, confirming
> the increment is not specific to one service. Source: E3.

Three jobs in three sentences: what it shows, what it proves, where the data came from. If a limitation affects how the figure should be read — a thin window, a capped sample, a mixed aggregate — put it in the caption rather than leaving the mark to overstate.

## Verification

You cannot rasterize or screenshot the page from the workspace shell, so the byte-level checks are what you can run. Run all of them, on **every** figure:

1. **Parse the SVG as XML** — e.g. `xml.etree.ElementTree.fromstring(svg)` in `python3`. Two things it catches:
   - An unescaped `&` in a device or host name, which renders as a blank box.
   - **Named HTML entities inside inline SVG.** `&mdash;`, `&nbsp;`, `&middot;` and friends are HTML, not XML; SVG knows only `&amp; &lt; &gt; &quot; &apos;`. A browser parsing the page as HTML renders them fine, so this survives a visual check and fails the moment anything treats the SVG as XML. Use numeric references instead — `&#8212;` for an em dash, `&#183;` for a middle dot.
2. **Validate the embedded data** — parse the extraction JSON (`jq . file.json` or `json.loads`).
3. **Check cross-references** — every `href="#E<n>"` resolves to a real evidence row.
4. **Check the geometry arithmetically** — every computed coordinate lies inside the `viewBox`, and no two direct labels share a baseline within a font-height of each other.

What these cannot see — clipping, overlap, collided labels, an orphaned heading at a page foot — is the class a visual check would catch. **Say in your answer that the figure was not visually verified** and suggest the user open the report in the viewer (and its PDF export, if they need print) to confirm.

## The PDF path

**Do not produce PDFs yourself.** The app exports any workspace HTML file to PDF on request from the file viewer (server-side WeasyPrint), resolving the template's app-local Source Sans 3 stylesheet as it does. Keep the HTML as the deliverable and the source; if the user asks for a PDF, point them at the viewer's PDF download.

What that means for a figure:

- **Vector SVG with a `viewBox` prints crisply**; the export caps images and SVGs at the printable width and about 9.2 in tall, so a figure taller than a page is scaled down rather than split — design it to fit a page.
- **`break-inside:avoid` on the `<figure>` is respected**, which is why the markup above carries it.
- **Nothing scripted survives** — see *The generator*.
