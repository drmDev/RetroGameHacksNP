import { Line, LineChart, XAxis, YAxis } from 'recharts'
import type { Point } from '../stats'

/** A tiny line without axes, for the shape of a trend. */
export function Sparkline({ points }: { points: Point[] }) {
  if (points.length < 2) return null // one point is not a line yet
  return (
    <LineChart
      width={110}
      height={28}
      data={points}
      margin={{ top: 3, right: 3, bottom: 3, left: 3 }}
      accessibilityLayer={false}
    >
      <XAxis dataKey="time" type="number" domain={['dataMin', 'dataMax']} hide />
      <YAxis domain={['dataMin', 'dataMax']} hide />
      <Line dataKey="value" stroke="var(--trend, var(--red))" strokeWidth={2} dot={false} isAnimationActive={false} />
    </LineChart>
  )
}
