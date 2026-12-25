import { date, number } from '../format'
import { dailyGains } from '../stats'
import type { DashboardData, Hack, Range } from '../types'
import { DailyChart } from './DailyChart'
import styles from './HackDetail.module.css'

type Props = {
  data: DashboardData
  hack: Hack | null // null: all hacks together
  hacks: Hack[]
  range: Range
}

export function HackDetail({ data, hack, hacks, range }: Props) {
  return (
    <section>
      {hack ? <HackFacts hack={hack} /> : <h2 className={styles.name}>All hacks</h2>}
      <h3 className={styles.heading}>Downloads per day</h3>
      <DailyChart days={dailyGains(data, hack ? [hack] : hacks, range)} />
    </section>
  )
}

function HackFacts({ hack }: { hack: Hack }) {
  return (
    <>
      {hack.screenshot ? (
        <img className={styles.screenshot} src={hack.screenshot} alt={`${hack.name} being played`} />
      ) : (
        <div className={styles.noScreenshot}>{hack.game}</div>
      )}
      <h2 className={styles.name}>
        <a href={hack.url}>{hack.name}</a>
      </h2>
      <p className={styles.release}>
        <b>{hack.version}</b>
        <span>{date(hack.published)}</span>
        <span>{number(hack.count)}</span>
      </p>
    </>
  )
}
