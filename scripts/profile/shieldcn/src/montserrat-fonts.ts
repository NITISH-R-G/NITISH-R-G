/**
 * Montserrat Italic font registry for the vendored shieldcn renderer.
 *
 * Replaces shieldcn's bundled satori-fonts.ts (Inter, Geist, and so on). Every badge, group
 * and text run in the profile is set in the supplied Montserrat Italic faces, so no text
 * falls back to another typeface. The italic files are registered with style "normal"
 * because shieldcn's layout requests upright text only; the glyph outlines are the italic
 * designs. Satori converts the text to paths, so the output SVGs carry no font dependency.
 */

import { readFileSync } from "node:fs"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"

const here = dirname(fileURLToPath(import.meta.url))
// dist/shieldcn-render.mjs  ->  <repo>/fonts/montserrat
const FONT_DIR = process.env.PROFILE_FONT_DIR || join(here, "..", "..", "..", "..", "fonts", "montserrat")

const read = (file: string) => readFileSync(join(FONT_DIR, file))

const DATA = {
  light: read("Montserrat-LightItalic.ttf"),
  regular: read("Montserrat-Italic.ttf"),
  medium: read("Montserrat-MediumItalic.ttf"),
  semibold: read("Montserrat-SemiBoldItalic.ttf"),
}

export const FAMILY = "Montserrat"

export type BadgeFont = "inter" | "geist" | "geist-mono" | "jetbrains-mono" | "fira-code" | "roboto" | "space-grotesk"

// Every shieldcn font id resolves to Montserrat Italic: the id is kept only for API shape.
export const FONT_CONFIG: Record<BadgeFont, { name: string; data: Buffer }> = {
  inter: { name: FAMILY, data: DATA.medium },
  geist: { name: FAMILY, data: DATA.medium },
  "geist-mono": { name: FAMILY, data: DATA.medium },
  "jetbrains-mono": { name: FAMILY, data: DATA.medium },
  "fira-code": { name: FAMILY, data: DATA.medium },
  roboto: { name: FAMILY, data: DATA.medium },
  "space-grotesk": { name: FAMILY, data: DATA.medium },
}

/** Satori `fonts` option: all four Montserrat Italic weights registered under one family. */
export function getFonts(_font: BadgeFont = "inter") {
  return [
    { name: FAMILY, data: DATA.light, weight: 300 as const, style: "normal" as const },
    { name: FAMILY, data: DATA.regular, weight: 400 as const, style: "normal" as const },
    { name: FAMILY, data: DATA.medium, weight: 500 as const, style: "normal" as const },
    { name: FAMILY, data: DATA.semibold, weight: 600 as const, style: "normal" as const },
  ]
}

/** Custom brand fonts are not used by the profile; the Montserrat set is returned instead. */
export function getCustomFonts(_custom: { name: string; data: Uint8Array }) {
  return getFonts()
}
