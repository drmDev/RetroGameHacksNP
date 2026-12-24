import { dateTime, number, signed } from '../format'
import { gain, sum, sumKnown, type RankedHack } from '../stats'
import type { DashboardData } from '../types'
import styles from './Masthead.module.css'

export function Masthead({ ranking, data }: { ranking: RankedHack[]; data: DashboardData }) {
  return (
    <header className={styles.masthead}>
      <div>
        <h1 className={styles.title}>
          The hack
          <br />
          chart
        </h1>
        <p>GitHub checked {dateTime(data.updated)}</p>
      </div>
      <dl className={styles.figures}>
        <Figure label="Downloads" value={number(sum(ranking.map((r) => r.hack.count)))} />
        <Figure label="Hacks" value={number(ranking.length)} />
        <Gain label="24 hours" value={sumKnown(ranking.map((r) => r.day))} />
        <Gain label="7 days" value={sumKnown(ranking.map((r) => gain(data, r.hack, 7)))} />
      </dl>
    </header>
  )
}

// Small components used only here can live in the same file.
function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
      {/* "&&" in JSX: show the part on the right only if there is a note. */}
      {note && <dd className={styles.note}>{note}</dd>}
    </div>
  )
}

function Gain({ label, value }: { label: string; value: number | null }) {
  return <Figure label={label} value={signed(value)} note={value === null ? 'Not enough history yet' : undefined} />
}
