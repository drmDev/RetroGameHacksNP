import { createRoot } from 'react-dom/client'
import App from './App'
import './index.css'
import type { DashboardData } from './types'

// The data sits in the page itself, as JSON text in a <script> tag (see index.html).
const json = document.getElementById('dashboard-data')!.textContent!
const data: DashboardData = JSON.parse(json)

// This is where React takes over: it draws <App> inside <div id="root">.
createRoot(document.getElementById('root')!).render(<App data={data} />)
