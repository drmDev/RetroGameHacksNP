import { existsSync, readFileSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'
import { viteSingleFile } from 'vite-plugin-singlefile'

const DATA_FILE = '../../stats/dashboard.json'

// While you work on the page (`npm run dev`) this puts the real data into
// index.html. In the built page, tools/common/downloads.py does the same job.
function devData(): Plugin {
  return {
    name: 'dashboard-dev-data',
    apply: 'serve',
    transformIndexHtml(html) {
      if (!existsSync(DATA_FILE)) {
        throw new Error('No data yet. Run downloads.bat once, then try again.')
      }
      const data = readFileSync(DATA_FILE, 'utf8').replaceAll('<', '\\u003c')
      return html.replace('__DASHBOARD_DATA__', () => data)
    },
  }
}

export default defineConfig({
  // viteSingleFile puts the scripts, styles and fonts inside index.html, so the
  // finished page is one file that opens with a double-click.
  plugins: [react(), devData(), viteSingleFile()],
})
