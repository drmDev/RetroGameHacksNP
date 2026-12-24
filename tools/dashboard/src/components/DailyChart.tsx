import { Bar, BarChart, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { shortDay, signed } from '../format'
import type { DailyGain } from '../stats'
import styles from './DailyChart.module.css'

// With Recharts a chart is built from components: axes, bars and a tooltip
// inside a <BarChart>. dataKey says which field of each day to use.
export function DailyChart({ days }: { days: DailyGain[] }) {
  if (!days.some((d) => d.gain !== null)) {
    return <p>The first bar appears after checks on two different days. GitHub keeps no past daily counts.</p>
  }
  const few = days.length <= 10 // room for a number on every bar
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={days} margin={{ top: 20, right: 0, bottom: 0, left: 0 }}>
        <XAxis dataKey="day" tickFormatter={shortDay} stroke="var(--ink)" tick={{ fontSize: 13 }} axisLine={false} tickLine={false} minTickGap={16} />
        {!few && <YAxis width={36} allowDecimals={false} stroke="var(--ink)" tick={{ fontSize: 13 }} axisLine={false} tickLine={false} />}
        <Tooltip filterNull={false} content={<DayTooltip />} cursor={{ fill: 'var(--pale-yellow)' }} isAnimationActive={false} />
        <ReferenceLine y={0} stroke="var(--ink)" />
        <Bar dataKey="gain" fill="var(--red)" maxBarSize={56} isAnimationActive={false}>
          {few && <LabelList dataKey="gain" position="top" fill="var(--ink)" fontSize={13} />}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

// Recharts passes these props in when the mouse is over a day.
function DayTooltip({ active, payload }: { active?: boolean; payload?: readonly { payload: DailyGain }[] }) {
  if (!active || !payload?.length) return null
  const { day, gain, covers } = payload[0].payload
  return (
    <div className={styles.tooltip}>
      <b>{shortDay(day)}</b>
      <br />
      {gain === null ? 'No check this day' : `${signed(gain)} downloads`}
      {covers > 1 && ` over ${covers} days`}
    </div>
  )
}
