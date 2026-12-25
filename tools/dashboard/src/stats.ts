// All the calculations, as plain functions: data in, numbers out, no React.
// GitHub only gives running totals, so every "gain" is one check minus an earlier one.

import type { DashboardData, Hack, Range, Snapshot, RgtHack } from './types'

const DAY = 24 * 60 * 60 * 1000
const ms = (time: string) => new Date(time).getTime()

/** "2026-12-23" in your own time zone. */
export const localDay = (time: string | number) => new Date(time).toLocaleDateString('en-CA')

const hackId = (tag: string) => tag.replace(/-v[^-]*$/, '')

export function buildHacks(data: DashboardData): Hack[] {
  const byId = Map.groupBy(data.releases, (r) => hackId(r.tag))
  return [...byId].map(([id, list]) => {
    // Only the newest release counts: a new version starts again from zero.
    const latest = list.reduce((a, b) => (ms(b.published) > ms(a.published) ? b : a))
    const name = latest.title.replace(/\s+v[\d.]+$/, '')
    const dash = name.lastIndexOf(' - ')
    return {
      id,
      name,
      game: dash < 0 ? name : name.slice(0, dash),
      edition: dash < 0 ? '' : name.slice(dash + 3),
      console: data.hacks[id]?.console ?? 'Other',
      screenshot: data.hacks[id]?.screenshot ?? null,
      tag: latest.tag,
      version: latest.tag.slice(id.length + 1),
      url: latest.url,
      published: latest.published,
      count: latest.count,
    }
  })
}

export const sum = (numbers: number[]) => numbers.reduce((a, b) => a + b, 0)

/** Adds up gains. One unknown gain makes the whole sum unknown. */
export function sumKnown(gains: (number | null)[]): number | null {
  return gains.includes(null) ? null : sum(gains as number[])
}

/** The release's total in one check, or null if that check didn't have it. */
const countIn = (check: Snapshot, hack: Hack): number | null => check.counts[hack.tag] ?? null

/** What a hack gained between a check and a later total, or null if unknown. */
function gainSince(check: Snapshot, hack: Hack, total: number): number | null {
  const before = countIn(check, hack)
  if (before !== null) return total - before
  // Released after that check: every download is new.
  return ms(hack.published) > ms(check.time) ? total : null
}

/** Downloads gained in the last `days` days, or null if the history doesn't reach back that far. */
export function gain(data: DashboardData, hack: Hack, days: number): number | null {
  const start = ms(data.updated) - days * DAY
  const distance = (check: Snapshot) => Math.abs(ms(check.time) - start)
  // The check nearest to that moment, if there is one near enough (6 hours for a day).
  const nearest = data.snapshots
    .filter((check) => distance(check) <= (days * DAY) / 4)
    .sort((a, b) => distance(a) - distance(b))[0]
  if (nearest) return gainSince(nearest, hack, hack.count)
  return ms(hack.published) > start ? hack.count : null
}

/** The last check of each day. */
function dailyChecks(data: DashboardData): Snapshot[] {
  return [...new Map(data.snapshots.map((s) => [localDay(s.time), s])).values()]
}

/** The first moment a range covers. */
function rangeStart(data: DashboardData, range: Range): number {
  return range === 'all' ? 0 : ms(data.updated) - Number(range) * DAY
}

export type DailyGain = {
  day: string
  gain: number | null // null: no check that day
  covers: number // how many days this gain adds up, more than 1 after missed days
}

/** Downloads gained per day, for one or more hacks together. */
export function dailyGains(data: DashboardData, hacks: Hack[], range: Range): DailyGain[] {
  const checks = dailyChecks(data)
  const result: DailyGain[] = []
  for (let i = 1; i < checks.length; i++) {
    const [previous, current] = [checks[i - 1], checks[i]]
    const missed = daysBetween(localDay(previous.time), localDay(current.time))
    result.push(...missed.map((day) => ({ day, gain: null, covers: 0 })))
    const gains = hacks.map((hack) => {
      const total = countIn(current, hack)
      return total === null ? null : gainSince(previous, hack, total)
    })
    const known = gains.filter((g) => g !== null)
    result.push({
      day: localDay(current.time),
      gain: known.length ? sum(known) : null,
      covers: missed.length + 1,
    })
  }
  const first = localDay(rangeStart(data, range))
  return result.filter((d) => d.day > first)
}

/** The days strictly between two days. */
function daysBetween(from: string, to: string): string[] {
  const days = []
  const day = new Date(from + 'T12:00') // noon, so clock changes can't skip a day
  for (day.setDate(day.getDate() + 1); localDay(day.getTime()) < to; day.setDate(day.getDate() + 1)) {
    days.push(localDay(day.getTime()))
  }
  return days
}

export type Point = { time: number; value: number }

/** A hack's running total, one point per day. */
export function countHistory(data: DashboardData, hack: Hack, range: Range): Point[] {
  return points(data, range, (check) => countIn(check, hack))
}

/** Visitors a site sent in the 14 days before each check, one point per day. */
export function sourceHistory(data: DashboardData, site: string, range: Range): Point[] {
  return points(data, range, (check) =>
    check.referrers ? (check.referrers.find((r) => r.referrer === site)?.uniques ?? 0) : null,
  )
}

function points(data: DashboardData, range: Range, value: (check: Snapshot) => number | null): Point[] {
  return dailyChecks(data)
    .filter((check) => ms(check.time) >= rangeStart(data, range))
    .map((check) => ({ time: ms(check.time), value: value(check) }))
    .filter((p): p is Point => p.value !== null)
}

export type RankedHack = {
  hack: Hack
  rank: number
  day: number | null // gained in the last 24 hours
  score: number | null // all downloads, or the gain in the range
}

type Unranked = Omit<RankedHack, 'rank'>

/**
 * What the list can be sorted by. To add a choice, add a line: it shows up in the
 * "Sort by" dropdown by itself. The first one is what the page starts with.
 * Numbers go from high to low, text from A to Z, and unknown values (null) come last.
 */
export const SORTS = [
  { value: 'day', label: '24 hours', by: (row: Unranked) => row.day },
  { value: 'score', label: 'Downloads', by: (row: Unranked) => row.score },
  { value: 'name', label: 'Name', by: (row: Unranked) => row.hack.name },
] as const

export type SortId = (typeof SORTS)[number]['value']

/** The hacks in the chosen order. Ties go to the hack with the most downloads. */
export function rankHacks(
  data: DashboardData, hacks: Hack[], range: Range, sort: SortId, reversed = false,
): RankedHack[] {
  const by: (row: Unranked) => string | number | null = SORTS.find((s) => s.value === sort)!.by
  const rows = hacks
    .map((hack) => ({
      hack,
      day: gain(data, hack, 1),
      score: range === 'all' ? hack.count : gain(data, hack, Number(range)),
    }))
    .sort((a, b) => compare(by(a), by(b)) || b.hack.count - a.hack.count)
    .map((row, i) => ({ ...row, rank: i + 1 }))
  if (!reversed) return rows
  // Upside down, but unknown values stay at the bottom.
  return [...rows.filter((r) => by(r) !== null).reverse(), ...rows.filter((r) => by(r) === null)]
}

function compare(a: string | number | null, b: string | number | null): number {
  if (a === null || b === null) return Number(a === null) - Number(b === null)
  if (typeof a === 'number' && typeof b === 'number') return b - a
  return String(a).localeCompare(String(b), undefined, { numeric: true })
}

/** What you have already seen of each RetroGameTalk page, by url. */
export type Seen = Record<string, { comments: number; reviews: number }>

/** What came in since you last looked. A page never opened counts in full. */
export const unread = (hack: RgtHack, seen: Seen) => ({
  comments: Math.max(0, hack.comments - (seen[hack.url]?.comments ?? 0)),
  reviews: Math.max(0, hack.reviews - (seen[hack.url]?.reviews ?? 0)),
})

/** RetroGameTalk downloads since the last check on an earlier day; null if there is none. */
export function rgtGain(data: DashboardData, hack: RgtHack): number | null {
  if (!data.rgt.time) return null
  const today = localDay(data.rgt.time)
  const before = data.snapshots.findLast((s) => s.rgt?.[hack.url] && localDay(s.time) < today)
  return before ? hack.downloads - before.rgt![hack.url][0] : null
}
