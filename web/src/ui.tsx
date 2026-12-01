import { AlertCircle, ArrowRight, CircleHelp, Briefcase, Droplets, HardHat, Utensils } from 'lucide-react'
import type { ReactNode } from 'react'
import { serviceName, type Service } from './types'

const serviceIcons: Partial<Record<Service, typeof Briefcase>> = { food: Utensils, water: Droplets, roads: HardHat }
export const formatDate = (value: string) =>
  new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(value))

export function Pill({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return <span className={'pill ' + tone}>{children}</span>
}

export function ServiceTag({ service }: { service: Service }) {
  const Icon = Object.hasOwn(serviceIcons, service) ? serviceIcons[service]! : Briefcase
  return <span className={'service-tag ' + service}><Icon size={14} aria-hidden />{serviceName(service)}</span>
}

export function Panel({ title, subtitle, action, children, className = '' }: {
  title: string; subtitle?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    <div className="panel-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>
    {children}
  </section>
}

export function Empty({ text }: { text: string }) {
  return <div className="empty"><CircleHelp size={22} aria-hidden /><p>{text}</p></div>
}

export function LoadState({ error, retry }: { error?: string; retry?: () => void }) {
  return error
    ? <div className="notice" role="alert"><AlertCircle size={18} aria-hidden /><span>{error}</span>{retry && <button className="button" onClick={retry}>Retry</button>}</div>
    : <div className="loading" role="status"><span className="spinner" />Loading workspace data…</div>
}

export function LinkButton({ to, children }: { to: string; children: ReactNode }) {
  return <a className="text-link" href={'#' + to}>{children}<ArrowRight size={15} aria-hidden /></a>
}
