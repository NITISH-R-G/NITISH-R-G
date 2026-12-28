/**
 * Public surface of the vendored shieldcn renderer used by the profile build.
 * Badges, groups, headers and charts come from shieldcn's own modules; only the font registry
 * is replaced (see montserrat-fonts.ts).
 */

export { renderBadge, renderBadgeBase, renderErrorBadge } from "../vendor/src/badges/render"
export { renderBadgeGroup } from "../vendor/src/badges/render-group"
export { renderHeader } from "../vendor/src/badges/render-header"
export { resolveHeaderBackground, DEFAULT_HEADER_PRESET } from "../vendor/src/badges/header-backgrounds"
export { renderChart } from "../vendor/src/badges/render-chart"
export { animateSvg, parseAnimate } from "../vendor/src/badges/animate"
export { themes, DEFAULT_THEME, resolveTheme, resolveColor } from "../vendor/src/badges/themes"
export { darkMode, lightMode, getButtonStyle, getButtonSize } from "../vendor/src/badges/button-tokens"
export type { BadgeConfig, ResolvedColors, BadgeStyle, BadgeSize } from "../vendor/src/badges/types"
