# The hack chart

A page with the download counts of this repo's hacks (only the newest release of each game counts), made with React. Double-click `downloads.bat` in the repo root to get the newest numbers and open it.

## Working on it

Run these in this folder:

- `npm install`: once, gets the packages.
- `npm run dev`: opens the page and shows every edit as soon as you save. Uses the numbers from the last `downloads.bat` run. Stop it with Ctrl+C.
- `npm test`: checks the calculations.
- `npm run build`: makes the page `downloads.bat` uses. Run it when you're happy with your edits, or `downloads.bat` keeps showing the old page.

## Where things are

Read them in this order:

1. `src/App.tsx`: the whole page in one place. Holds the filter choices and hands data to the parts.
2. `src/components/`: one file per part, each with its styles in a `.module.css` next to it.
   - `Masthead`: the yellow top with the totals
   - `Filters`, `Dropdown`: the black bar
   - `Comments`: new comments and reviews on RetroGameTalk. The browser remembers which you have read
   - `RankedList`: the hacks. Click a heading to sort by it
   - `HackDetail`, `DailyChart`: the selected hack and its bars
   - `Sources`: where visitors come from
   - `Sparkline`: the tiny trend lines
3. `src/stats.ts`: all the calculations. No React in here.
4. `src/index.css`: colors and fonts for the whole page.
5. `src/types.ts`: what the data looks like.

`tools/common/downloads.py` gets the numbers from GitHub (and, through `rgt.py`, from RetroGameTalk) and puts them into the built page. A Windows task runs it every day at noon.

## First things to try

1. Change `--yellow` in `src/index.css`.
2. Add a "Last 14 days" choice: `RANGES` in `src/components/Filters.tsx`, and `Range` in `src/types.ts`.
3. Add a "Newest" choice to "Sort by": one line in `SORTS` in `src/stats.ts`. `row.hack.published` is a date as text, so turn it into a number with `ms(...)`.
4. Show each hack's average downloads per day in `src/components/HackDetail.tsx`. `hack.count` and `hack.published` are all you need.
