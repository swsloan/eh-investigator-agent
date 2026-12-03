# Brand tokens

The ExtraHop visual constants used by reports and figures, plus the status palette those artifacts depend on.

> This file carries only what reports and figures need. Logos, brand voice, and the
> application guidance for decks and customer-facing documents are **out of scope here**.

---

## Color

**Primary** — Sapphire `#261F63`, Plum `#7F2854`

**Accents** — pick one per artifact and use it consistently: Magenta `#EC0889`, Cyan `#00AAEF`, Tangerine `#F05918`, Lime `#DAED43`

**Support** — White `#FFFFFF`, Black `#000000`, Medium Gray `#898A8D`

**Signature gradient** — Sapphire → Plum, never reversed:

```css
background: linear-gradient(135deg, #261F63, #7F2854);
```

It is a hero device — a masthead, a title block. Quarantine it there. Never fill data marks with it: a gradient inside a bar encodes nothing and makes equal values look different.

**Color is punctuation, not paint.** One accent carries the subject; everything else recedes to gray. The printed canvas is white; the templates also carry a dark on-screen theme, which is why figures inside them use the template's tokens rather than these literals.

## Typography

**Source Sans 3**, weights Light / Regular / Italic / Bold / Black. Fallback Arial, only where Source Sans 3 cannot render.

**In this app the font is served locally.** Every report template links `/vendor/source-sans-3/source-sans-3.css`, which the app serves from its own origin (the viewer's Content-Security-Policy allows fonts only from the app itself) and which the PDF export resolves. Keep that link; never swap in Google Fonts or inline a font. JetBrains Mono is not vendored — monospace falls back to the system stack (`ui-monospace, Menlo, Consolas, monospace`), which is expected.

Display and H1 in Black or Bold with tight tracking; H2 and H3 Bold; body Regular; inline emphasis Bold, not italic. Monospace is `"JetBrains Mono", ui-monospace, Menlo, Consolas, monospace`.

## Document tokens

The report templates in `../assets/` carry these in their `:root` (light values shown; each template redefines them for its dark theme). Use the template's own custom properties when working inside it; use the literals when building something standalone.

```css
--sapphire:#261F63;  --plum:#7F2854;  --accent:#00AAEF;
--gradient:linear-gradient(135deg,#261F63,#7F2854);
--ink:#1A1A22;       --ink-soft:#54555F;  --ink-faint:#85868F;
--rule:#D9D8E0;      --rule-soft:#ECEBF1;
--paper:#FFFFFF;     --panel:#FAFAFC;     --sapphire-chip:#ECEBF6;
--maxw:7.5in;
```

## Status palette

Severity and status colors, with their background pairs. **These are not part of the general brand system** — they exist only here and in the report templates, so use these values rather than inventing new ones. A report and a figure that disagree about what "high" looks like undermine both.

| Status | Foreground | Background |
|---|---|---|
| Critical | `#9E1B1B` | `#FBEDED` |
| High | `#C0531C` | `#FCF0E8` |
| Medium | `#A36F0B` | `#FBF4E2` |
| Low | `#3F7A4F` | `#ECF5EE` |
| Info | `#586173` | `#EEF0F3` |

## Applying it

**Diagrams** — Sapphire for primary nodes, accents for categorical distinction, Medium Gray for secondary or inactive.

**Charts** — Sapphire is too dark for a categorical slot; Lime and brand Cyan fail `3:1` as thin marks on white (use `#0089C2` for lines and small marks). The verified palettes, mark specifications and axis rules are in `charts/design.md`. Read it before writing chart code.

**Inside a report template, prefer the template's tokens** over these literals — the template is the brand already applied to a document, and matching it exactly is the point.
