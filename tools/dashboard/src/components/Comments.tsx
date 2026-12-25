import { useState } from 'react'
import { dateTime, number, signed } from '../format'
import { rgtGain, sum, unread, type Seen } from '../stats'
import type { DashboardData, RgtHack } from '../types'
import styles from './Comments.module.css'

// What you have read is kept by the browser, so it survives the daily update of the page.
const KEY = 'rgt-seen'
function load(): Seen {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}')
  } catch {
    return {}
  }
}

type Kind = 'comments' | 'reviews'

export function Comments({ data }: { data: DashboardData }) {
  const [seen, setSeen] = useState<Seen>(load)
  const { hacks, problem, time } = data.rgt

  const markRead = (read: RgtHack[], kinds: Kind[] = ['comments', 'reviews']) => {
    const next = { ...seen }
    for (const h of read) {
      next[h.url] = { ...(next[h.url] ?? { comments: 0, reviews: 0 }) }
      for (const kind of kinds) next[h.url][kind] = h[kind]
    }
    setSeen(next)
    localStorage.setItem(KEY, JSON.stringify(next))
  }

  const news = (h: RgtHack) => sum(Object.values(unread(h, seen)))
  const fresh = hacks.filter((h) => news(h) > 0)
  const total = sum(fresh.map(news))
  const amount = (n: number, word: string, isNew: number) => (
    <span className={isNew > 0 ? styles.new : undefined}>
      {number(n)} {n === 1 ? word : word + 's'}
      {isNew > 0 && ` (${number(isNew)} new)`}
    </span>
  )
  // Opening a link marks what it shows as read. onAuxClick is the middle mouse button.
  const link = (h: RgtHack, kind: Kind) => ({
    target: '_blank',
    rel: 'noreferrer',
    onClick: () => markRead([h], [kind]),
    onAuxClick: () => markRead([h], [kind]),
  })
  const row = (h: RgtHack) => (
    <li key={h.url}>
      <span className={styles.title}>{h.title}</span>
      <a {...link(h, 'comments')} href={h.thread ?? `${h.url}?xf-comments=1`}>
        {amount(h.comments, 'comment', unread(h, seen).comments)}
      </a>
      <a {...link(h, 'reviews')} href={`${h.url}#rgt-reviews`}>
        {amount(h.reviews, 'review', unread(h, seen).reviews)}
      </a>
      <span>{h.rating === null ? 'no rating' : `★ ${h.rating}`}</span>
      <span>
        {number(h.downloads)} downloads{rgtGain(data, h) !== null && ` (${signed(rgtGain(data, h))})`}
      </span>
    </li>
  )

  return (
    <section className={styles.comments}>
      <header>
        <h3>{total > 0 ? `${number(total)} new on RetroGameTalk` : 'RetroGameTalk'}</h3>
        {total > 0 && <button onClick={() => markRead(fresh)}>Mark all as read</button>}
      </header>
      {problem && <p className={styles.problem}>{problem}</p>}
      {time && (
        <p>
          {total === 0 && 'Nothing new. '}Checked {dateTime(time)}
        </p>
      )}
      {total > 0 && <ul>{fresh.map(row)}</ul>}
      {hacks.length > 0 && (
        <details>
          <summary>All {hacks.length} hacks on RetroGameTalk</summary>
          <p>
            Comments open the hack's forum thread. Click “Watch” there once and the forum notifies you of new ones.
          </p>
          <ul>{hacks.map(row)}</ul>
        </details>
      )}
    </section>
  )
}
