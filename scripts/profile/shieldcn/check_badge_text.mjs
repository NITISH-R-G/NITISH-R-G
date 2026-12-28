// Renders the badge text runs through the vendored shieldcn renderer's satori engine, with the same four Montserrat
// Italic faces that src/montserrat-fonts.ts registers, and prints the SVG for each run as JSON.
// scripts/profile/check_typography.py measures these runs against the font files.
import { createRequire } from "node:module"
import { readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const here = dirname(fileURLToPath(import.meta.url))
const require = createRequire(join(here, "package.json"))
const satoriModule = require("satori")
const satori = satoriModule.default ?? satoriModule

const FONT_DIR = join(here, "..", "..", "..", "fonts", "montserrat")
const FACES = {
  300: "Montserrat-LightItalic.ttf",
  400: "Montserrat-Italic.ttf",
  500: "Montserrat-MediumItalic.ttf",
  600: "Montserrat-SemiBoldItalic.ttf",
}
const RUNS = ["H", "Hg", "AV", "commits", "2026", "Montserrat"]
const SIZE = 200

const fonts = Object.entries(FACES).map(([weight, file]) => ({
  name: "Montserrat",
  data: readFileSync(join(FONT_DIR, file)),
  weight: Number(weight),
  style: "normal",
}))

const out = {}
for (const weight of Object.keys(FACES)) {
  for (const text of RUNS) {
    const node = {
      type: "div",
      props: {
        style: { display: "flex", fontFamily: "Montserrat", fontSize: SIZE, fontWeight: Number(weight), color: "#000000" },
        children: text,
      },
    }
    out[`${weight}|${text}`] = await satori(node, { width: 4000, height: 400, fonts })
  }
}
process.stdout.write(JSON.stringify(out))
