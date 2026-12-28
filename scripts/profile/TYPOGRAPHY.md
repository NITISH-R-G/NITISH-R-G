# Typography

The profile's text is set in the supplied Montserrat Italic faces in `fonts/montserrat/`
(SIL Open Font License 1.1, see `fonts/montserrat/OFL.txt`). Four kinds of text appear in the README.

| Text | Produced by | How the text is set | Checked by |
| --- | --- | --- | --- |
| Drawings: headings, cards, timelines, labels | readme-ui (`scripts/profile/readme_ui/`, vendored from the library) | glyph outlines from the font files, positioned with HarfBuzz | library `tests/test_typography.py` |
| Header and chart | shieldcn render, then `outline_shieldcn.py` | each `<text>` is replaced by outlines from the matching face (`lib/svgkit.py`), kerning applied | `check_typography.py`, header and chart |
| Badges and groups | vendored shieldcn renderer (`shieldcn/`) | satori draws the glyphs from the four Montserrat faces it registers in place of shieldcn's typefaces | `check_typography.py`, badges |
| Profile-views badge | shieldcn.dev, hosted | shieldcn's own typeface; it cannot be set to Montserrat | not verifiable locally; see limit 2 |

## Verification

Run the check from the repository root:

```powershell
python scripts/profile/check_typography.py
```

It measures the output against the font files, not against the renderers' own claims:

- the five faces are present and carry the OFL-1.1 licence;
- header and chart outlines match the font's glyph outlines, glyph by glyph, for all five weights, with pen positions from HarfBuzz;
- badge text matches the font's ink extents and baseline at each weight the renderer uses. Each run is reported as kerned or unkerned.

Badge checks need `node` and the shieldcn dependencies installed in `shieldcn/node_modules`.

## Known limits

1. **Badge kerning.** The font stores some letter-pair adjustments in a GPOS extension lookup. Measured: AV is
   -36/1000 em and To is -55/1000 em. The badge renderer leaves those pairs out, so `AV`, `To` and `commits` are
   spaced unkerned. At the 12 px label size the difference is about 0.7 px per pair. Digit pairs in `2026` are applied.
   The header and chart apply every pair. Closing this gap means changing the renderer's text engine. The font files
   are not modified.
2. **Profile-views badge.** It is served by shieldcn.dev. Its font options are `inter`, `geist`, `geist-mono`,
   `jetbrains-mono`, `fira-code`, `roboto` and `space-grotesk`. None is Montserrat, so this badge keeps shieldcn's
   typeface. Its counter increases on every request, so checks never fetch it. The README describes it as badge loads,
   not unique visitors.
3. **Hosted shieldcn images in general.** Any image served from shieldcn.dev has the same restriction. The local
   renderer (`shieldcn/render.mjs`) is the only route to Montserrat in badges, and it is the route this profile uses
   for every badge except the views badge.
