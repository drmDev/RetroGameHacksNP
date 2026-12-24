import { date, number } from '../format'
import { sourceHistory } from '../stats'
import type { DashboardData, Range } from '../types'
import { Sparkline } from './Sparkline'
import styles from './Sources.module.css'

export function Sources({ data, range }: { data: DashboardData; range: Range }) {
  // The newest check that has visitor data: usually the last one.
  const check = data.snapshots.findLast((s) => s.referrers)
  const sites = (check?.referrers ?? []).toSorted((a, b) => b.uniques - a.uniques)
  const most = Math.max(1, ...sites.map((s) => s.uniques))

  return (
    <section className={styles.sources}>
      <h3>Where visitors come from</h3>
      <p>
        Unique visitors to the whole GitHub repo, all hacks together, in the 14 days before{' '}
        {date(check?.time ?? data.updated)}
      </p>
      {data.problem && <p className={styles.problem}>GitHub gave no visitor data at the last check: {data.problem}</p>}
      {sites.length === 0 && !data.problem && <p>No sites recorded yet.</p>}
      <ul>
        {sites.map((site) => (
          <li key={site.referrer}>
            <span className={styles.site}>{site.referrer}</span>
            <span className={styles.bar} style={{ width: `${(100 * site.uniques) / most}%` }} />
            <span className={styles.count}>{number(site.uniques)}</span>
            <span className={styles.trend}>
              <Sparkline points={sourceHistory(data, site.referrer, range)} />
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
