# Building and verifying the profile

Use the [daily refresh and coverage guide](AUTOMATION.md) for scheduled, manual and offline builds. Run `python scripts/profile/refresh.py --offline` to rebuild from saved data. The older experimental `build_readme.py` is a separate template and would overwrite this README.

## Sources

- `profile.json` defines the page, sources, links, alt descriptions and privacy rules. Use an image row for a linked card, then a separate disclosure for the expandable content.
- `plates.json` supplies the artwork text and diagram choices. Keys match filenames under `assets/readme-ui`. When changing a fact, change both the graphic and its alt description.
- `scripts/profile/plates.py` supplies profile assets to the vendored `readme_ui.editorial` module. Develop the module in the library repository and copy it across. The cover uses `readme_ui.showcase.PortraitHero` with the transparent portrait in `assets/evidence/manifest.json`. The old avatar and silhouette are retained for earlier designs.
- Run `python scripts/profile/build_models.py` after refreshing activity to update the downloadable STL. The calendar uses weekly sums from the same daily counts used by the native STL. The number above the chart comes from GitHub's calendar total. Bar height is linear. The 3D view uses square-root scaling for legibility. The first and last weeks may be partial.
- The locally built [shieldcn](https://github.com/jal-co/shieldcn) header, recognition badges, statistics and cumulative chart use the existing Montserrat outlines. The eight live badges use the provider's own glyphs. Image caching can delay changes. Rendering the views badge can increment its counter.

## Rendering observations

| Surface | Observed behavior |
| --- | --- |
| GitHub Markdown REST API, 24 December 2026 | Small synthetic examples kept nested details, summary, relative images, source media for dark mode and reduced motion, and fragment hrefs. GitHub prefixed the destination ID with user-content-. A bare image in a summary acquired a link, so summaries stay text-only. With mode=gfm and the profile repository as context, the API kept the linked picture intact and returned a viewscreen container for an STL fence inside a disclosure. The default Markdown mode instead produced highlighted STL source and could separate the image from the link. No profile draft was submitted. |
| Local Chromium, 28 December 2026 | Light and dark at 390 and 1100 CSS pixels, all 46 disclosures closed and expanded, with early and settled full-page captures. All seven fragment links landed on their targets. There was no horizontal overflow. All 40 pictures with reduced-motion alternatives selected their still source after emulating reduced motion. |
| Live profile | No push or deployment. The profile host's image proxy, theme switching, media choices, GitHub mobile apps and native STL interaction remain unverified for this revision. |

The local preview uses CommonMark, approximate spacing and saved badge responses. It substitutes a link to the generated mesh for the native viewer. The actual README contains an ASCII STL fence. See GitHub's [diagram documentation](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams), [disclosure documentation](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/organizing-information-with-collapsed-sections) and [picture example](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/quickstart-for-writing-on-github).

## Motion decisions

The marquee composition keeps a single line of type legible at phone width. The split study gives the portrait a separate column and the poster study stacks the lettering. The chosen version staggers the letters behind the portrait, sweeps light across the background and brings in the two captions last. Project diagrams trace the steps of each system. The benchmark shows measured percentages. Straight columns preserve the height of quiet weeks better than angled caps.

Editorial CSS keyframes run once, with all content present when motion is off. The explicit still source covers clients where the page preference does not propagate inside an SVG image. The editorial still design has its own charcoal background on both themes. The two expanded architecture diagrams repeat the step sequence and use separate light and dark stills. Font paths and embedded image data avoid external requests inside the image. See [MDN's SVG image restrictions](https://developer.mozilla.org/en-US/docs/Web/SVG/Guides/SVG_as_an_image).

The design uses native links and disclosures for input. An image cannot reliably observe the profile pointer or control another image. Independent timelines can pause while offscreen. The certificate uses the original 48-frame GIF with a separate still for reduced motion. No script or shared clock is required. No chart simulates a live feed.
