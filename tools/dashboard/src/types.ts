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
  rgt?: Record<string, [downloads: number, comments: number]> // by url; missing if RetroGameTalk couldn't be read
}

/** A hack's page in the RetroGameTalk repo. */
export type RgtHack = {
  title: string
  url: string
  downloads: number
  rating: number | null // the average of all stars, with or without a review
  comments: number
  reviews: number
  thread: string | null // the forum thread that holds the comments
}

export type DashboardData = {
  updated: string
  problem: string | null // why there is no traffic data, if there isn't
  rgt: { time: string | null; problem: string | null; hacks: RgtHack[] } // the last numbers that could be read
  releases: Release[]
  snapshots: Snapshot[]
  hacks: Record<string, { console: string; screenshot: string | null }>
}

/** A hack: the newest release of a game. Older releases don't count. */
export type Hack = {
  id: string // the tag without its version: "jackal"
  name: string // "Jackal - Wingman"
  game: string // "Jackal"
  edition: string // "Wingman"
  console: string
  screenshot: string | null
  tag: string // "jackal-v1.2"
  version: string // "v1.2"
  url: string
  published: string
  count: number
}

export type Range = 'all' | '30' | '7'
