/**
 * Identity replacement for svgo in the vendored shieldcn renderer.
 *
 * shieldcn calls svgo only to minify SVG that Satori already emits compactly. svgo's CSS
 * tooling (css-tree) loads JSON through a runtime createRequire, which a bundle cannot
 * inline, so this build maps "svgo" here. The call sites read result.data, so the output
 * is the unminified SVG. Badge files stay small because Satori emits compact paths.
 */

export function optimize(svg: string, _options?: unknown): { data: string } {
  return { data: svg }
}
