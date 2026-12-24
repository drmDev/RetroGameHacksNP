import {
  createColumnHelper,
  createSortedRowModel,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  tableFeatures,
  useTable,
} from '@tanstack/react-table'
import { number, signed } from '../format'
import { countHistory, type RankedHack } from '../stats'
import type { DashboardData, Range } from '../types'
import styles from './RankedList.module.css'
import { Sparkline } from './Sparkline'

// TanStack Table keeps track of columns and sorting. It draws nothing itself:
// the <table> below is ours. First we say which of its features we use.
const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric, basic: sortFn_basic },
})

// Each column says how to get its value from a row. Unknown gains (null) become
// undefined, which TanStack can keep at the bottom.
const helper = createColumnHelper<typeof features, RankedHack>()
const columns = helper.columns([
  helper.accessor((row) => row.hack.name, { id: 'name', sortFn: 'alphanumeric', sortDescFirst: false }),
  helper.accessor((row) => row.day ?? undefined, { id: 'day', sortFn: 'basic', sortDescFirst: true, sortUndefined: 'last' }),
  helper.accessor((row) => row.score ?? undefined, { id: 'score', sortFn: 'basic', sortDescFirst: true, sortUndefined: 'last' }),
])

type Props = {
  data: DashboardData
  ranking: RankedHack[]
  range: Range
  selectedId: string | null
  onSelect: (id: string) => void
}

export function RankedList({ data, ranking, range, selectedId, onSelect }: Props) {
  // Until a heading is clicked, the rows keep the order of `ranking`.
  const table = useTable({ features, columns, data: ranking, getRowId: (row) => row.hack.id })

  // A heading you can click: down, up, then back to the ranking.
  function sortHeading(columnId: string, label: string) {
    const column = table.getColumn(columnId)!
    const sorted = column.getIsSorted() // 'asc', 'desc' or false
    const arrow = sorted === 'asc' ? ' ↑' : sorted === 'desc' ? ' ↓' : ''
    return (
      <th
        scope="col"
        className={styles[columnId]}
        aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : 'none'}
      >
        <button onClick={() => column.toggleSorting()}>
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
          {table.getRowModel().rows.map((row) => {
            const { hack, rank, day, score } = row.original
            const selected = hack.id === selectedId
            return (
              <tr key={row.id} className={selected ? styles.selected : ''} onClick={() => onSelect(hack.id)}>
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
