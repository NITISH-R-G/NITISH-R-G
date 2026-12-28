// Bundles the vendored shieldcn renderer into dist/shieldcn-render.mjs.
// The only substitution is the font registry: every "satori-fonts" import resolves to
// src/montserrat-fonts.ts, so all text is Montserrat Italic.
import { build } from "esbuild"
import { dirname, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const here = dirname(fileURLToPath(import.meta.url))
const montserrat = resolve(here, "src", "montserrat-fonts.ts")
const svgoShim = resolve(here, "src", "svgo-shim.ts")

await build({
  entryPoints: [resolve(here, "src", "entry.ts")],
  outfile: resolve(here, "dist", "shieldcn-render.mjs"),
  bundle: true,
  external: ['satori'],
  platform: "node",
  format: "esm",
  target: "node20",
  logLevel: "warning",
  inject: [resolve(here, "src", "react-inject.ts")],
  banner: {
    js: "import { createRequire as __createRequire } from 'node:module'; const require = __createRequire(import.meta.url);",
  },
  plugins: [
    {
      name: "profile-montserrat-fonts",
      setup(b) {
        b.onResolve({ filter: /(^|\/)satori-fonts$/ }, () => ({ path: montserrat }))
        b.onResolve({ filter: /^svgo$/ }, () => ({ path: svgoShim }))
      },
    },
  ],
})

console.log("built dist/shieldcn-render.mjs")
