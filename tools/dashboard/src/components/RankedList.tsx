import { number, signed } from '../format'
import { countHistory, type RankedHack, type SortId } from '../stats'
import type { DashboardData, Range } from '../types'
import styles from './RankedList.module.css'
import { Sparkline } from './Sparkline'

type Props = {
  data: DashboardData
  ranking: RankedHack[]
  range: Range
  sort: SortId
  reversed: boolean
  onSort: (sort: SortId) => void
  selectedId: string | null
  onSelect: (id: string) => void
}

export function RankedList({ data, ranking, range, sort, reversed, onSort, selectedId, onSelect }: Props) {
  // A heading you can click: sorts by its column, and a second click turns the list around.
  // Its id is also the name of its style in RankedList.module.css.
  function sortHeading(id: 'name' | 'day' | 'score', label: string) {
    // Names start at A and numbers at the highest, so they begin in opposite directions.
    const direction = sort !== id ? 'none' : (id === 'name') === reversed ? 'descending' : 'ascending'
    const arrow = { none: '', ascending: ' ↑', descending: ' ↓' }[direction]
    return (
      <th
        scope="col"
        className={styles[id]}
        aria-sort={direction}
      >
        <button onClick={() => onSort(id)}>
          {label}
          {arrow}
        </button>
      </th>
    )
  }

  const unknown = range !== 'all' && ranking.some((row) => row.score === null)

  return (
    <section>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col" className={styles.rank}>Rank</th>
            {sortHeading('name', 'Hack')}
            <th scope="col" className={styles.trend}>Trend</th>
            {sortHeading('day', '24 hours')}
            {sortHeading('score', range === 'all' ? 'Downloads' : `${range} days`)}
          </tr>
        </thead>
        <tbody>
          {ranking.map(({ hack, rank, day, score }) => {
            const selected = hack.id === selectedId
            return (
              <tr key={hack.id} className={selected ? styles.selected : ''} onClick={() => onSelect(hack.id)}>
                <td className={styles.rank}>{rank}</td>
                <td className={styles.name}>
                  {/* A real button, so the keyboard works too. Its click reaches the row. */}
                  <button aria-pressed={selected}>{hack.game}</button>
                  <small>
                    {[hack.edition, hack.console, range !== 'all' && `${number(hack.count)} in all`]
                      .filter(Boolean)
                      .join(', ')}
                  </small>
                </td>
                <td className={styles.trend}>
                  <Sparkline points={countHistory(data, hack, range)} />
                </td>
                <td className={styles.day}>{signed(day)}</td>
                <td className={styles.score}>{range === 'all' ? number(hack.count) : signed(score)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {unknown && <p className={styles.note}>– means the history doesn't reach back {range} days yet.</p>}
    </section>
  )
}
