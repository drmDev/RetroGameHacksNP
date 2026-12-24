import { useMemo, useState } from 'react'
import styles from './App.module.css'
import { Filters } from './components/Filters'
import { HackDetail } from './components/HackDetail'
import { Masthead } from './components/Masthead'
import { RankedList } from './components/RankedList'
import { Sources } from './components/Sources'
import { buildHacks, rankHacks } from './stats'
import type { DashboardData, Range } from './types'

// A component is a function: it takes "props" (here: data) and returns what to show.
export default function App({ data }: { data: DashboardData }) {
  // State is what the page remembers between clicks. Calling a set... function
  // makes React run this function again and update whatever changed on the page.
  const [consoleName, setConsoleName] = useState('all')
  const [range, setRange] = useState<Range>('all')
  const [selectedId, setSelectedId] = useState<string | null>(null) // null: nothing picked yet

  // Everything below is worked out from the data and the state, so it can never
  // disagree with them. useMemo keeps a result until something in its [list] changes.
  const allHacks = useMemo(() => buildHacks(data), [data])
  const ranking = useMemo(() => {
    const shown = allHacks.filter((h) => consoleName === 'all' || h.console === consoleName)
    return rankHacks(data, shown, range)
  }, [data, allHacks, consoleName, range])

  const hacks = ranking.map((row) => row.hack)
  const consoles = [...new Set(allHacks.map((h) => h.console))].sort()
  // Nothing picked, or the picked hack was filtered out: show the number one.
  const selected = hacks.find((h) => h.id === selectedId) ?? hacks[0]
  const showAll = selectedId === 'all'

  // Data goes down to the components as props. Clicks come back up through the
  // functions we hand them, such as onSelect.
  return (
    <>
      <Masthead ranking={ranking} data={data} />
      <Filters
        consoles={consoles}
        consoleName={consoleName}
        onConsole={setConsoleName}
        hacks={hacks}
        hackId={showAll ? 'all' : selected.id}
        onHack={setSelectedId}
        range={range}
        onRange={setRange}
      />
      <main className={styles.columns}>
        <RankedList
          data={data}
          ranking={ranking}
          range={range}
          selectedId={showAll ? null : selected.id}
          onSelect={setSelectedId}
        />
        <div>
          <HackDetail data={data} hack={showAll ? null : selected} hacks={hacks} range={range} />
          <Sources data={data} range={range} />
        </div>
      </main>
    </>
  )
}
