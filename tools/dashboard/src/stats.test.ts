import { expect, test } from 'vitest'
import { buildHacks, countHistory, dailyGains, gain, rankHacks, rgtGain, sumKnown, unread, type SortId } from './stats'
import type { DashboardData, Release } from './types'

// Times without a "Z" are local, so the tests give the same result in any time zone.
const release = (tag: string, count: number, published: string): Release => ({
  tag, count, published, title: `${tag.toUpperCase()} - Test v1.0`, url: '',
})
const check = (time: string, counts: Record<string, number>) => ({ time, counts })
const make = (releases: Release[], snapshots: DashboardData['snapshots']): DashboardData => ({
  updated: snapshots.at(-1)!.time, problem: null, releases, snapshots, hacks: {},
  rgt: { time: null, problem: null, hacks: [] },
})
const day = (d: number) => `2026-01-${String(d).padStart(2, '0')}T12:00:00`
const OLD = '2025-12-01T12:00:00'

test('only the newest release of a game counts', () => {
  const hacks = buildHacks(make(
    [release('dub-dragon2-v1.0', 60, OLD), release('dub-dragon2-v1.2', 15, day(1))],
    [check(day(2), {})],
  ))
  expect(hacks).toHaveLength(1)
  expect(hacks[0]).toMatchObject({ id: 'dub-dragon2', tag: 'dub-dragon2-v1.2', count: 15, published: day(1), edition: 'Test' })
})

test('older releases, deleted or not, do not change the numbers', () => {
  const data = make([release('a-v1.2', 63, OLD), release('b-v1.0', 60, OLD), release('b-v1.1', 20, '2026-01-01T18:00:00')], [
    check(day(1), { 'a-v1.1': 33, 'a-v1.2': 54, 'b-v1.0': 50 }),
    check(day(2), { 'a-v1.2': 63, 'b-v1.0': 60, 'b-v1.1': 20 }),
  ])
  const [a, b] = buildHacks(data)
  expect(gain(data, a, 1)).toBe(9)
  expect(gain(data, b, 1)).toBe(20)
  expect(dailyGains(data, [a], 'all').map((d) => d.gain)).toEqual([9])
  expect(countHistory(data, a, 'all').map((p) => p.value)).toEqual([54, 63])
})

test('with one check, an old hack has no known gain and no daily bars', () => {
  const data = make([release('a-v1.0', 50, OLD)], [check(day(2), { 'a-v1.0': 50 })])
  const hacks = buildHacks(data)
  expect(gain(data, hacks[0], 1)).toBeNull()
  expect(dailyGains(data, hacks, 'all')).toEqual([])
})

test('a hack released within the period gained all its downloads in it', () => {
  const data = make([release('a-v1.0', 50, day(1))], [check(day(2), { 'a-v1.0': 50 })])
  expect(gain(data, buildHacks(data)[0], 7)).toBe(50)
})

test('gain compares with the check nearest to that time', () => {
  const data = make([release('a-v1.0', 90, OLD)], [
    check(day(1), { 'a-v1.0': 10 }), check(day(7), { 'a-v1.0': 70 }), check(day(8), { 'a-v1.0': 90 }),
  ])
  const [hack] = buildHacks(data)
  expect(gain(data, hack, 1)).toBe(20)
  expect(gain(data, hack, 7)).toBe(80)
  expect(gain(data, hack, 30)).toBeNull()
})

test('missed days have no gain, and the next check covers them', () => {
  const data = make([release('a-v1.0', 40, OLD)], [
    check(day(1), { 'a-v1.0': 10 }), check(day(4), { 'a-v1.0': 40 }),
  ])
  expect(dailyGains(data, buildHacks(data), 'all')).toEqual([
    { day: '2026-01-02', gain: null, covers: 0 },
    { day: '2026-01-03', gain: null, covers: 0 },
    { day: '2026-01-04', gain: 30, covers: 3 },
  ])
})

test('only the last check of a day counts', () => {
  const data = make([release('a-v1.0', 30, OLD)], [
    check(day(1), { 'a-v1.0': 10 }), check('2026-01-02T08:00:00', { 'a-v1.0': 15 }), check(day(2), { 'a-v1.0': 30 }),
  ])
  expect(dailyGains(data, buildHacks(data), 'all').map((d) => d.gain)).toEqual([20])
  expect(countHistory(data, buildHacks(data)[0], 'all').map((p) => p.value)).toEqual([10, 30])
})

test('a hack released since the last check counts from zero', () => {
  const data = make([release('a-v1.0', 12, OLD), release('b-v1.0', 5, '2026-01-01T18:00:00')], [
    check(day(1), { 'a-v1.0': 10 }), check(day(2), { 'a-v1.0': 12, 'b-v1.0': 5 }),
  ])
  expect(dailyGains(data, buildHacks(data), 'all')[0].gain).toBe(7)
})

test('a count that went down shows as a loss', () => {
  const data = make([release('a-v1.0', 4, OLD)], [
    check(day(1), { 'a-v1.0': 10 }), check(day(2), { 'a-v1.0': 4 }),
  ])
  expect(dailyGains(data, buildHacks(data), 'all')[0].gain).toBe(-6)
  expect(gain(data, buildHacks(data)[0], 1)).toBe(-6)
})

test('a range ranks by the gain in it, unknown gains last', () => {
  const data = make(
    [release('big-v1.0', 100, OLD), release('hot-v1.0', 60, OLD), release('lost-v1.0', 500, OLD)],
    [check(day(1), { 'big-v1.0': 99, 'hot-v1.0': 10 }), check(day(8), { 'big-v1.0': 100, 'hot-v1.0': 60, 'lost-v1.0': 500 })],
  )
  const ids = (range: 'all' | '7') => rankHacks(data, buildHacks(data), range, 'score').map((r) => r.hack.id)
  expect(ids('all')).toEqual(['lost', 'big', 'hot'])
  expect(ids('7')).toEqual(['hot', 'big', 'lost'])
})

test('sorting by 24 hours: ties go to the most downloads, unknown gains stay last', () => {
  const data = make(
    [release('big-v1.0', 100, OLD), release('hot-v1.0', 60, OLD), release('huge-v1.0', 300, OLD), release('lost-v1.0', 500, OLD)],
    [check(day(1), { 'big-v1.0': 99, 'hot-v1.0': 10, 'huge-v1.0': 299 }),
      check(day(2), { 'big-v1.0': 100, 'hot-v1.0': 60, 'huge-v1.0': 300, 'lost-v1.0': 500 })],
  )
  const rows = (sort: SortId, reversed = false) =>
    rankHacks(data, buildHacks(data), 'all', sort, reversed).map((r) => `${r.rank} ${r.hack.id}`)
  expect(rows('day')).toEqual(['1 hot', '2 huge', '3 big', '4 lost'])
  // Reversed, a hack keeps its rank.
  expect(rows('day', true)).toEqual(['3 big', '2 huge', '1 hot', '4 lost'])
  expect(rows('name')).toEqual(['1 big', '2 hot', '3 huge', '4 lost'])
})

test('one unknown gain makes the sum unknown', () => {
  expect(sumKnown([1, 2])).toBe(3)
  expect(sumKnown([1, null])).toBeNull()
})

test('RetroGameTalk: comments and reviews are new until seen, downloads compare with an earlier day', () => {
  const hack = { title: 'A', url: 'a', downloads: 30, rating: 5, comments: 5, reviews: 1, thread: null }
  expect(unread(hack, {})).toEqual({ comments: 5, reviews: 1 })
  expect(unread(hack, { a: { comments: 3, reviews: 1 } })).toEqual({ comments: 2, reviews: 0 })
  expect(unread(hack, { a: { comments: 6, reviews: 1 } })).toEqual({ comments: 0, reviews: 0 }) // a comment was deleted
  const data = make([], [
    { ...check(day(1), {}), rgt: { a: [20, 1] } },
    { ...check('2026-01-02T09:00:00', {}), rgt: { a: [28, 1] } },
    { ...check(day(2), {}), rgt: { a: [30, 5] } },
  ])
  data.rgt = { time: day(2), problem: null, hacks: [hack] }
  expect(rgtGain(data, hack)).toBe(10)
  expect(rgtGain(data, { ...hack, url: 'b' })).toBeNull()
})
