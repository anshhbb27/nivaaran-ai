import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity, BookOpen, CalendarDays, ChevronRight, ClipboardCheck, FileText, FlaskConical, GitBranch,
  LayoutDashboard, Menu, Moon, ScanSearch, ShieldCheck, Sparkles, Sun, Target, X,
} from 'lucide-react'
import { useResource } from './api'
import { Cause, Explorer, Overview, Pulse, Trace } from './intelligence'
import { Copilot, Methodology, Planner, Tracker } from './prevention'
import { formatDate, LoadState } from './ui'
import type { Analytics } from './types'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/inter/latin-700.css'
import './styles.css'

const navigation = [
  { title: 'Workspace', items: [
    { id: 'overview', title: 'Intelligence Overview', icon: LayoutDashboard, subtitle: 'Monitor emerging risks, recurring grievances and preventive actions across districts.' },
    { id: 'grievances', title: 'Grievance Explorer', icon: FileText, subtitle: 'Review bilingual complaint records, administrative closures and text matches.' },
  ] },
  { title: 'Intelligence engines', items: [
    { id: 'cause', title: 'CauseIQ', icon: ScanSearch, subtitle: 'Review recurring symptoms, rank likely causes and document your assessment.' },
    { id: 'pulse', title: 'PulseIQ', icon: Activity, subtitle: 'Compare recent signals with historical baselines and prioritize inspections.' },
    { id: 'trace', title: 'TraceIQ', icon: GitBranch, subtitle: 'Trace supplied dependencies across locations, assets, batches and contractors.' },
  ] },
  { title: 'Prevention', items: [
    { id: 'planner', title: 'Prevention Planner', icon: Target, subtitle: 'Translate inspection recommendations into assigned, time-bound actions.' },
    { id: 'tracker', title: 'Intervention Tracker', icon: ClipboardCheck, subtitle: 'Track ownership, verify follow-up and compare observed repeat rates.' },
    { id: 'copilot', title: 'Officer Copilot', icon: Sparkles, subtitle: 'Retrieve source evidence for service trends, repeat reports and preventive work.' },
  ] },
  { title: 'Reference', items: [
    { id: 'methodology', title: 'System Methodology', icon: BookOpen, subtitle: 'Understand the methods, evidence standards and limitations behind each engine.' },
  ] },
]

function readRoute() {
  const [id, ...rest] = location.hash.slice(1).split('/')
  const item = navigation.flatMap(group => group.items).find(item => item.id === id) ?? navigation[0].items[0]
  return { ...item, detail: rest.join('/') }
}

function App() {
  const [route, setRoute] = useState(readRoute)
  const [mobileOpen, showMobile] = useState(false)
  const [theme, setTheme] = useState(() => localStorage.getItem('nivaaran-theme') === 'dark' ? 'dark' : 'light')
  const [threshold, setThreshold] = useState(() => {
    const stored = Number(localStorage.getItem('nivaaran-threshold') ?? 70)
    return Number.isFinite(stored) && stored >= 0 && stored <= 100 ? stored : 70
  })
  const result = useResource<Analytics>('/analytics')
  useEffect(() => {
    const change = () => {
      setRoute(readRoute()); showMobile(false)
      document.getElementById('main')?.focus({ preventScroll: true })
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  useEffect(() => {
    if (!mobileOpen) return
    document.querySelector<HTMLAnchorElement>('#sidebar [aria-current="page"]')?.focus()
    function close(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        showMobile(false)
        document.getElementById('mobile-menu')?.focus()
      }
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [mobileOpen])
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('nivaaran-theme', theme) }, [theme])
  useEffect(() => { localStorage.setItem('nivaaran-threshold', String(threshold)) }, [threshold])
  const detail = route.detail
  const data = result.data
  function content() {
    if (route.id === 'methodology') return <Methodology />
    if (!data) return <LoadState error={result.error} retry={result.refresh} />
    switch (route.id) {
      case 'grievances': return <Explorer key={detail} data={data} initial={detail} />
      case 'cause': return <Cause key={detail} data={data} initial={detail} />
      case 'pulse': return <Pulse key={detail} initial={detail} data={data} threshold={threshold} setThreshold={setThreshold} />
      case 'trace': return <Trace key={detail} data={data} initial={detail} />
      case 'planner': return <Planner key={detail} data={data} initial={detail} />
      case 'tracker': return <Tracker key={detail} data={data} initial={detail} />
      case 'copilot': return <Copilot />
      default: return <Overview data={data} threshold={threshold} />
    }
  }
  return <div className="app-shell">
    <a className="skip" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus() }}>Skip to content</a>
    <aside id="sidebar" className={'sidebar' + (mobileOpen ? ' mobile-open' : '')}>
      <a className="brand" href="#overview"><span className="brand-icon"><ShieldCheck size={25} strokeWidth={2} aria-hidden /></span>
        <span><strong>NIVAARAN <b>AI</b></strong><small>Grievance Intelligence</small></span></a>
      <nav aria-label="Main navigation">{navigation.map(group => <div className="nav-group" key={group.title}>
        <p>{group.title}</p>{group.items.map(({ id, title, icon: Icon }) => <a key={id} href={'#' + id} aria-current={route.id === id ? 'page' : undefined}
          onClick={() => showMobile(false)}><Icon size={17} strokeWidth={1.8} aria-hidden /><span>{title}</span></a>)}
      </div>)}</nav>
      <div className="sidebar-bottom"><span className="workspace-icon">MP</span><div><strong>Madhya Pradesh</strong><small>Demonstration workspace</small></div></div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <button id="mobile-menu" className="icon-button mobile-menu" type="button" aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'}
          aria-expanded={mobileOpen} aria-controls="sidebar" onClick={() => showMobile(value => !value)}>{mobileOpen ? <X size={20} /> : <Menu size={20} />}</button>
        <div className="breadcrumbs"><span>Workspace</span><ChevronRight size={14} aria-hidden /><strong>{route.title}</strong></div>
        <div className="top-actions"><span className="synthetic"><FlaskConical size={14} aria-hidden /> Synthetic data</span>
          <button type="button" className="icon-button" aria-label={theme === 'light' ? 'Use dark theme' : 'Use light theme'}
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme === 'light' ? <Moon size={17} /> : <Sun size={18} />}</button></div>
      </header>
      <main className="main" id="main" tabIndex={-1}>
        <div className="page-heading"><div><h1>{route.title}</h1><p>{route.subtitle}</p></div>
          {data && <div className="as-of"><CalendarDays size={16} aria-hidden /><span>As of {formatDate(data.as_of)}</span></div>}</div>
        <div className="page-content">{content()}</div>
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')!).render(<App />)
