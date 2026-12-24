// All the calculations, as plain functions: data in, numbers out, no React.
// GitHub only gives running totals, so every "gain" is one check minus an earlier one.

import type { DashboardData, Hack, Range, Snapshot } from './types'

const DAY = 24 * 60 * 60 * 1000
const ms = (time: string) => new Date(time).getTime()

/** "2026-12-23" in your own time zone. */
export const localDay = (time: string | number) => new Date(time).toLocaleDateString('en-CA')

const hackId = (tag: string) => tag.replace(/-v[^-]*$/, '')

export function buildHacks(data: DashboardData): Hack[] {
  const byId = Map.groupBy(data.releases, (r) => hackId(r.tag))
  return [...byId].map(([id, list]) => {
    const releases = list.toSorted((a, b) => ms(b.published) - ms(a.published))
    const name = releases[0].title.replace(/\s+v[\d.]+$/, '')
    const dash = name.lastIndexOf(' - ')
    return {
      id,
      name,
      game: dash < 0 ? name : name.slice(0, dash),
      edition: dash < 0 ? '' : name.slice(dash + 3),
      console: data.hacks[id]?.console ?? 'Other',
      screenshot: data.hacks[id]?.screenshot ?? null,
      url: releases[0].url,
      releases,
      firstReleased: releases.at(-1)!.published,
      count: sum(releases.map((r) => r.count)),
    }
  })
}

export const sum = (numbers: number[]) => numbers.reduce((a, b) => a + b, 0)

/** Adds up gains. One unknown gain makes the whole sum unknown. */
export function sumKnown(gains: (number | null)[]): number | null {
  return gains.includes(null) ? null : sum(gains as number[])
}

/** A hack's total in one check, or null if that check didn't have it. */
function countIn(check: Snapshot, hack: Hack): number | null {
  const tags = Object.keys(check.counts).filter((tag) => hackId(tag) === hack.id)
  return tags.length ? sum(tags.map((tag) => check.counts[tag])) : null
}

/** What a hack gained between a check and a later total, or null if unknown. */
function gainSince(check: Snapshot, hack: Hack, total: number): number | null {
  const before = countIn(check, hack)
  if (before !== null) return total - before
  // Released after that check: every download is new.
  return ms(hack.firstReleased) > ms(check.time) ? total : null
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
  return ms(hack.firstReleased) > start ? hack.count : null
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
  score: number | null // what the list ranks by: all downloads, or the gain in the range
}

export function rankHacks(data: DashboardData, hacks: Hack[], range: Range): RankedHack[] {
  return hacks
    .map((hack) => ({
      hack,
      day: gain(data, hack, 1),
      score: range === 'all' ? hack.count : gain(data, hack, Number(range)),
    }))
    .sort((a, b) => (b.score ?? -Infinity) - (a.score ?? -Infinity) || b.hack.count - a.hack.count)
    .map((row, i) => ({ ...row, rank: i + 1 }))
}
