// The shape of stats/dashboard.json, which tools/common/downloads.py writes.

export type Release = {
  tag: string // "jackal-v1.2"
  title: string // "Jackal - Wingman v1.2"
  url: string
  published: string
  count: number
}

export type Referrer = { referrer: string; count: number; uniques: number }

/** One check of GitHub: the running total of every release at that moment. */
export type Snapshot = {
  time: string
  counts: Record<string, number>
  referrers?: Referrer[] // missing if GitHub gave no traffic data
}

export type DashboardData = {
  updated: string
  problem: string | null // why there is no traffic data, if there isn't
  releases: Release[]
  snapshots: Snapshot[]
  hacks: Record<string, { console: string; screenshot: string | null }>
}

/** A hack: all its releases added together. */
export type Hack = {
  id: string // the tag without its version: "jackal"
  name: string // "Jackal - Wingman"
  game: string // "Jackal"
  edition: string // "Wingman"
  console: string
  screenshot: string | null
  url: string // newest release
  releases: Release[] // newest first
  firstReleased: string
  count: number
}

export type Range = 'all' | '30' | '7'
