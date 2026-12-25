import { useMemo, useState } from 'react'
import styles from './App.module.css'
import { Comments } from './components/Comments'
import { Filters } from './components/Filters'
import { HackDetail } from './components/HackDetail'
import { Masthead } from './components/Masthead'
import { RankedList } from './components/RankedList'
import { Sources } from './components/Sources'
import { buildHacks, rankHacks, SORTS, type SortId } from './stats'
import type { DashboardData, Range } from './types'

// A component is a function: it takes "props" (here: data) and returns what to show.
export default function App({ data }: { data: DashboardData }) {
  // State is what the page remembers between clicks. Calling a set... function
  // makes React run this function again and update whatever changed on the page.
  const [consoleName, setConsoleName] = useState('all')
  const [range, setRange] = useState<Range>('all')
  const [sort, setSort] = useState<SortId>(SORTS[0].value)
  const [reversed, setReversed] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null) // null: nothing picked yet

  // Everything below is worked out from the data and the state, so it can never
  // disagree with them. useMemo keeps a result until something in its [list] changes.
  const allHacks = useMemo(() => buildHacks(data), [data])
  const ranking = useMemo(() => {
    const shown = allHacks.filter((h) => consoleName === 'all' || h.console === consoleName)
    return rankHacks(data, shown, range, sort, reversed)
  }, [data, allHacks, consoleName, range, sort, reversed])

  const hacks = ranking.map((row) => row.hack)
  const consoles = [...new Set(allHacks.map((h) => h.console))].sort()
  // Nothing picked, or the picked hack was filtered out: show the number one.
  const selected = hacks.find((h) => h.id === selectedId) ?? ranking.find((row) => row.rank === 1)!.hack
  const showAll = selectedId === 'all'

  // The dropdown and the headings both sort through here. A new choice starts the
  // normal way up; clicking the heading already in use turns the list around.
  const chooseSort = (id: SortId) => {
    setSort(id)
    setReversed(false)
  }
  const clickHeading = (id: SortId) => (id === sort ? setReversed(!reversed) : chooseSort(id))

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
        sort={sort}
        onSort={chooseSort}
      />
      <Comments data={data} />
      <main className={styles.columns}>
        <RankedList
          data={data}
          ranking={ranking}
          range={range}
          sort={sort}
          reversed={reversed}
          onSort={clickHeading}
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
