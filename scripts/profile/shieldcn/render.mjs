// Renders shieldcn output from real data: status and statistic badges, a stack group, the hero
// header and the commit chart. Files go to scripts/profile/shieldcn/.raw (not committed).
// outline_shieldcn.py then outlines all text in Montserrat Italic and writes the files the README uses.
//
// Every colour is pure ink (#000000 or #FFFFFF). Values come from activity.json and
// languages.json (GitHub data) or from verified profile sources, noted beside each entry.
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { dirname, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import * as S from "./dist/shieldcn-render.mjs"

const here = dirname(fileURLToPath(import.meta.url))
const repo = resolve(here, "..", "..", "..")
const raw = resolve(here, ".raw")
rmSync(raw, { recursive: true, force: true }) // start empty, so stale outputs cannot leak into the repo
const load = (name) => JSON.parse(readFileSync(resolve(repo, "assets", "profile", "data", name), "utf8"))
const activity = load("activity.json")
const june = load("hackerrank.json").results.find(row => row.edition === "2026-06")
const languages = load("languages.json")

const MODES = ["dark", "light"]
// Badges and stack chips are solid pills in the ink colour, with the page colour as their text. A pill
// in the page colour vanishes on that page: the light badges were white on white until this change.
const PALETTE = {
  dark: { labelBg: "#FFFFFF", labelFg: "#000000", valueBg: "#FFFFFF", valueFg: "#000000", border: "#000000", ink: "#FFFFFF", muted: "#BFBFBF" },
  light: { labelBg: "#000000", labelFg: "#FFFFFF", valueBg: "#000000", valueFg: "#FFFFFF", border: "#FFFFFF", ink: "#000000", muted: "#404040" },
}

const fmt = (n) => Number(n).toLocaleString("en-US")
const monthYear = new Date(`${activity.accountCreatedAt}T00:00:00Z`).toLocaleString("en-US", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
})

function save(folder, name, svg) {
  const dir = resolve(raw, folder)
  mkdirSync(dir, { recursive: true })
  writeFileSync(resolve(dir, name), svg)
  return `${folder}/${name} ${svg.length} chars`
}

const log = []

// Badges. Achievements are the verified items on LinkedIn's awards list (HackerRank Orchestrate
// June 2026 #73; SQL practice leaderboard No. 1; Most Deployable, Tech for Good 2026).
const BADGES = [
  { id: "contributions-12m", label: "Contributions, 12 months", value: fmt(activity.lastYear.totalContributions) },
  { id: "commits-lifetime", label: "Commit contributions, lifetime", value: fmt(activity.lifetimeCommits.total) },
  { id: "github-since", label: "On GitHub since", value: monthYear },
  { id: "hackerrank-orchestrate", label: "HackerRank Orchestrate", value: `#${june.rank} global, June 2026` },
  { id: "hackerrank-sql", label: "HackerRank SQL", value: "Peak rank 1" },
  { id: "tech-for-good", label: "Tech for Good 2026", value: "Most Deployable" },
]

for (const badge of BADGES) {
  for (const mode of MODES) {
    const p = PALETTE[mode]
    const svg = await S.renderBadge({
      label: badge.label,
      value: badge.value,
      style: "default",
      size: "default",
      font: "inter",
      height: 28,
      fontSize: 12,
      radius: 6,
      padX: 10,
      colors: { labelBg: p.labelBg, labelFg: p.labelFg, valueBg: p.valueBg, valueFg: p.valueFg, border: p.border },
      hasThemeOverride: true,
      mode,
      animate: "none",
      statusDot: Boolean(badge.statusDot),
      statusColor: badge.statusDot ? p.ink : undefined,
    })
    log.push(save("badges", `${badge.id}.${mode}.svg`, svg))
  }
}

// Hero header: name and verified LinkedIn headline facts, on a transparent background.
for (const mode of MODES) {
  const p = PALETTE[mode]
  const width = 380 // phone-first: at 375 px the header shows at about 0.9x, so the subtitle stays near 12 px
  const height = 120
  const background = S.resolveHeaderBackground({ preset: "transparent", mode, width, height, radius: 12 })
  const svg = await S.renderHeader({
    title: "Nitish R G",
    subtitle: activity.display.subtitle,
    width,
    height,
    mode,
    align: "left",
    radius: 12,
    background,
    fontFamily: "'Montserrat', sans-serif",
    titleColor: p.ink,
    subtitleColor: p.muted,
    border: false,
    watermark: false,
  })
  log.push(save("header", `hero.${mode}.svg`, svg))
}

// Stack groups: language shares from GitHub (languages.json). shieldcn draws a group as one row, and
// six languages in one row are too wide to read at 375 px, so they are split into rows of three.
const STACK_PER_ROW = 3
const stackRows = []
for (let i = 0; i < languages.top.length; i += STACK_PER_ROW) stackRows.push(languages.top.slice(i, i + STACK_PER_ROW))
for (const mode of MODES) {
  const p = PALETTE[mode]
  for (const [index, row] of stackRows.entries()) {
    const svg = await S.renderBadgeGroup({
      segments: row.map((item) => ({ label: item.name, value: `${item.share}%` })),
      style: "default",
      size: "default",
      mode,
      font: "inter",
      hasThemeOverride: true,
      colors: { labelBg: p.labelBg, labelFg: p.labelFg, valueBg: p.valueBg, valueFg: p.valueFg, border: p.border },
    })
    log.push(save("groups", `stack-${index + 1}.${mode}.svg`, svg))
  }
}

// Commit chart: cumulative commit contributions in monthly windows (activity.json).
const points = activity.lifetimeCommits.points.map((point) => ({ value: point.value, date: point.date }))
for (const mode of MODES) {
  const p = PALETTE[mode]
  const svg = S.renderChart({
    title: "Commit contributions, cumulative",
    subtitle: `Monthly windows since ${monthYear}`,
    series: [{ label: "Commits", points, color: p.ink, fill: p.ink }],
    width: 400,
    height: 220,
    mode,
    area: true,
    background: "transparent",
    border: false,
    logo: false,
    yTicks: 4,
    xTicks: 4,
    fontFamily: "'Montserrat', sans-serif",
  })
  log.push(save("charts", `commit-history.${mode}.svg`, svg))
}

console.log(log.join("\n"))
