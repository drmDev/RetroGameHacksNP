import { SORTS, type SortId } from '../stats'
import type { Hack, Range } from '../types'
import { Dropdown } from './Dropdown'
import styles from './Filters.module.css'

const RANGES: { value: Range; label: string }[] = [
  { value: 'all', label: 'All time' },
  { value: '30', label: 'Last 30 days' },
  { value: '7', label: 'Last 7 days' },
]

type Props = {
  consoles: string[]
  consoleName: string
  onConsole: (name: string) => void
  hacks: Hack[]
  hackId: string
  onHack: (id: string) => void
  range: Range
  onRange: (range: Range) => void
  sort: SortId
  onSort: (sort: SortId) => void
}

// This component keeps no state: App owns the choices, this only shows and reports them.
export function Filters(props: Props) {
  return (
    <div className={styles.filters}>
      <Dropdown
        label="Sort by"
        value={props.sort}
        onChange={(value) => props.onSort(value as SortId)}
        options={[...SORTS]}
      />
      <Dropdown
        label="Console"
        value={props.consoleName}
        onChange={props.onConsole}
        options={[{ value: 'all', label: 'All' }, ...props.consoles.map((c) => ({ value: c, label: c }))]}
      />
      <Dropdown
        label="Hack"
        value={props.hackId}
        onChange={props.onHack}
        options={[
          { value: 'all', label: 'All hacks' },
          ...props.hacks.map((h) => ({ value: h.id, label: h.name })),
        ]}
      />
      <Dropdown
        label="Range"
        value={props.range}
        onChange={(value) => props.onRange(value as Range)}
        options={RANGES}
      />
    </div>
  )
}
