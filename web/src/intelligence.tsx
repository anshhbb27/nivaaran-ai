import { useState } from 'react'
import { AlertTriangle, ArrowUpRight, ClipboardList, FileText, GitBranch, RotateCcw, ScanSearch, Search } from 'lucide-react'
import { api, useResource } from './api'
import { Empty, formatDate, LinkButton, LoadState, Panel, Pill, ServiceTag } from './ui'
import { HotspotMap, Signals, TrendChart } from './viz'
import { serviceName, type Analytics, type Cluster, type Decision, type GrievancePage, type Service } from './types'

export function Overview({ data, threshold }: { data: Analytics; threshold: number }) {
  const kpis = [
    { label: 'Total grievances', value: data.total, description: 'Across all reporting periods', icon: FileText, tone: 'blue' },
    { label: 'Active clusters', value: data.clusters.length, description: 'Recurring service patterns', icon: ScanSearch, tone: 'teal' },
    { label: 'Returns after closure', value: data.recurrence.length, description: 'Matched at the same location', icon: RotateCcw, tone: 'amber' },
    { label: 'High-risk locations', value: new Set(data.risks.filter(item => item.score >= threshold).map(item => JSON.stringify([item.district, item.location]))).size,
      description: 'Heuristic score ≥ ' + threshold, icon: AlertTriangle, tone: 'violet' },
  ]
  return <>
    <div className="kpis">{kpis.map(({ label, value, description, icon: Icon, tone }) =>
      <section className="kpi" key={label}><div className="kpi-top"><h2>{label}</h2><span className={'metric-icon ' + tone}><Icon size={17} aria-hidden /></span></div>
        <div className="metric-value">{value}</div><p>{description}</p></section>)}</div>
    <div className="overview-grid">
      <TrendChart trend={data.trend} />
      <Signals risks={data.risks} threshold={threshold} />
      <ClusterTable clusters={data.clusters} />
      <HotspotMap risks={data.risks} threshold={threshold} />
    </div>
  </>
}

function ClusterTable({ clusters }: { clusters: Cluster[] }) {
  return <Panel title="Grievance clusters" subtitle="Recurring patterns with the strongest evidence"
    action={<LinkButton to="cause">Open CauseIQ</LinkButton>} className="cluster-panel">
    {clusters.length ? <div className="table-scroll" role="region" aria-label="Grievance clusters" tabIndex={0}><table>
      <thead><tr><th scope="col">Service</th><th scope="col">District</th><th scope="col">Reports</th><th scope="col">Evidence</th></tr></thead>
      <tbody>{clusters.map(item => <tr key={item.id}>
        <td><a className="table-link" href={'#cause/' + item.id}><ServiceTag service={item.service} /></a>
          <span className="secondary">{item.topic}</span></td><td>{item.district}</td>
        <td>{item.count}<span className="secondary">{item.recurrences.length} after closure</span></td>
        <td><Pill tone="teal">{item.hypotheses[0].score}/100</Pill></td>
      </tr>)}</tbody></table></div> : <Empty text="No recurring patterns in this dataset." />}
  </Panel>
}

export function Explorer({ data, initial = '' }: { data: Analytics; initial?: string }) {
  const [q, setQuery] = useState(initial)
  const [applied, setApplied] = useState(initial)
  const [service, setService] = useState('')
  const [district, setDistrict] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [expanded, setExpanded] = useState('')
  const params = new URLSearchParams({ page: String(page) })
  if (applied) params.set('q', applied)
  if (service) params.set('service', service)
  if (district) params.set('district', district)
  if (status) params.set('status', status)
  const result = useResource<GrievancePage>('/grievances?' + params)
  return <Panel title="Grievance records" subtitle="Search bilingual reports by text, location or record ID.">
    <form className="filters" onSubmit={event => { event.preventDefault(); setPage(1); setApplied(q.trim()) }}>
      <label className="search-input"><Search size={16} aria-hidden /><span className="sr-only">Search grievances</span>
        <input placeholder="Search grievances…" value={q} maxLength={120} onChange={event => setQuery(event.target.value)} /></label>
      <button className="button" type="submit">Search</button>
      <label><span className="sr-only">Service</span><select aria-label="Service" value={service} onChange={event => { setPage(1); setService(event.target.value) }}>
        <option value="">All services</option>{data.services.map(item => <option key={item} value={item}>{serviceName(item)}</option>)}</select></label>
      <label><span className="sr-only">District</span><select aria-label="District" value={district} onChange={event => { setPage(1); setDistrict(event.target.value) }}>
        <option value="">All districts</option>{data.districts.map(item => <option key={item}>{item}</option>)}</select></label>
      <label><span className="sr-only">Status</span><select aria-label="Status" value={status} onChange={event => { setPage(1); setStatus(event.target.value) }}>
        <option value="">All statuses</option><option>Open</option><option>Resolved</option></select></label>
    </form>
    {!result.data ? <LoadState error={result.error} retry={result.refresh} /> : result.data.items.length ? <>
      <div className="table-scroll" role="region" aria-label="Grievance records" tabIndex={0}><table>
        <thead><tr><th scope="col">Report</th><th scope="col">Location</th><th scope="col">Received</th><th scope="col">Status</th></tr></thead>
        <tbody>{result.data.items.map(item => {
          const closure = data.recurrence.find(link => link.id === item.id)
          const similar = data.duplicates.filter(link => link.id === item.id)
          return <tr key={item.id}>
            <td><button className="record-button" aria-expanded={expanded === item.id} onClick={() => setExpanded(expanded === item.id ? '' : item.id)}>
              <span>{item.id}</span><strong lang={/[\u0900-\u097F]/.test(item.text) ? 'hi' : undefined}>{item.text}</strong></button>
              {expanded === item.id && <div className="record-detail"><p>{item.department} · Severity {item.severity}/5</p>
                <p>{item.closed ? 'Closed ' + formatDate(item.closed) : 'No closure date'} · {data.duplicate_counts[item.id] ?? 0} earlier exact or near matches</p>
                {similar.slice(-3).map(link => <p key={link.previous}><a className="text-link" href={'#grievances/' + link.previous}>{link.previous}</a> · {link.kind} · {Math.round(link.score * 100)}% text similarity</p>)}
                {closure && <p>After closure of <a className="text-link" href={'#grievances/' + closure.previous}>{closure.previous}</a></p>}
              </div>}</td>
            <td>{item.location}<span className="secondary">{item.district}</span></td>
            <td>{formatDate(item.created)}</td><td><Pill tone={item.reopened ? 'warn' : item.status === 'Open' ? 'blue' : 'neutral'}>{item.reopened ? 'Reopened' : item.status}</Pill></td>
          </tr>
        })}</tbody>
      </table></div>
      <div className="pagination"><span role="status">{result.data.total} records · Page {page} of {Math.ceil(result.data.total / result.data.size)}</span>
        <button className="button" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
        <button className="button" disabled={page * result.data.size >= result.data.total} onClick={() => setPage(page + 1)}>Next</button></div>
    </> : <Empty text="No grievances match these filters." />}
  </Panel>
}

export function Cause({ data, initial }: { data: Analytics; initial?: string }) {
  const [active, setActive] = useState(initial || data.clusters[0]?.id)
  const cluster = data.clusters.find(item => item.id === active) ?? data.clusters[0]
  const decisions = useResource<Decision[]>('/decisions')
  const [saved, setSaved] = useState<Decision[]>([])
  const [feedback, setFeedback] = useState<Record<string, string>>({})
  const [message, setMessage] = useState<{ text: string; error?: boolean }>()
  const [pending, setPending] = useState(false)
  if (!cluster) return <Empty text="There are no clusters to review." />
  const selectedCluster = cluster
  async function decide(hypothesis: string, decision: Decision['decision']) {
    setPending(true)
    setMessage(undefined)
    try {
      const earlier = [...saved, ...(decisions.data ?? [])].find(value => value.cluster === selectedCluster.id && value.hypothesis === hypothesis)
      const item = await api<Decision>('/clusters/' + selectedCluster.id + '/hypotheses/' + hypothesis, {
        method: 'PUT', body: { decision, feedback: feedback[selectedCluster.id + hypothesis] ?? earlier?.feedback ?? '' },
      })
      setFeedback(value => ({ ...value, [selectedCluster.id + hypothesis]: item.feedback }))
      setSaved(items => [...items.filter(value => value.cluster !== item.cluster || value.hypothesis !== item.hypothesis), item])
      setMessage({ text: 'Officer review saved.' })
    } catch (error) {
      setMessage({ text: (error as Error).message, error: true })
    } finally {
      setPending(false)
    }
  }
  return <>
    <label className="field cluster-picker">Grievance pattern
      <select value={cluster.id} onChange={event => { setActive(event.target.value); setMessage(undefined) }}>
        {data.clusters.map(item => <option key={item.id} value={item.id}>
          {serviceName(item.service)} · {item.district} · {item.topic}
        </option>)}
      </select>
    </label>
    <Panel title={serviceName(cluster.service) + ' · ' + cluster.district}
      subtitle={cluster.count + ' symptom reports across ' + cluster.locations.length + ' locations'}
      action={<LinkButton to={'planner/' + cluster.id}>Plan intervention</LinkButton>}>
      <div className="inset"><p className="cluster-topic">{cluster.topic}</p><div className="inline-group">{cluster.locations.map(location => <Pill key={location}>{location}</Pill>)}</div>
      <p className="recommendation"><ClipboardList size={19} aria-hidden /><span><strong>Suggested inspection</strong>{cluster.action}</span></p></div>
    </Panel>
    <div className="two-columns">{cluster.hypotheses.map(item => {
      const review = [...saved, ...(decisions.data ?? [])].find(value => value.cluster === cluster.id && value.hypothesis === item.id)
      const key = cluster.id + item.id
      return <Panel key={key} title={item.title} subtitle="Root-cause hypothesis" action={<Pill tone="teal">{item.score}/100 evidence</Pill>}>
        <div className="inset evidence"><h3>Supporting evidence</h3><ul>{item.support.map(value => <li key={value}>{value}</li>)}</ul>
          <h3>Contradictions and gaps</h3><ul>{item.contradict.map(value => <li key={value}>{value}</li>)}</ul>
          <h3>Grievance records</h3><div className="inline-group">{item.complaints.map(id => <a className="record-chip" href={'#grievances/' + id} key={id}>{id}</a>)}</div>
          {review && <p><Pill tone={review.decision === 'Accepted' ? 'teal' : 'warn'}>{review.decision}</Pill> by an officer</p>}
          <label className="field">Review note<textarea maxLength={600} value={feedback[key] ?? review?.feedback ?? ''}
            onChange={event => setFeedback(value => ({ ...value, [key]: event.target.value }))} placeholder="Optional inspection notes" /></label>
          <div className="inline-group"><button className="button primary" disabled={pending} onClick={() => void decide(item.id, 'Accepted')}>Accept hypothesis</button>
            <button className="button" disabled={pending} onClick={() => void decide(item.id, 'Rejected')}>Reject hypothesis</button></div>
        </div>
      </Panel>
    })}</div>
    {decisions.error && <LoadState error={decisions.error} retry={decisions.refresh} />}
    {message && <p className={'notice ' + (message.error ? '' : 'success')} role={message.error ? 'alert' : 'status'}>{message.text}</p>}
    <Panel title="Closure auditor" subtitle="Matching reports received after a prior complaint closed at the same location.">
      {cluster.recurrences.length ? <div className="table-scroll" role="region" aria-label="Closure audit" tabIndex={0}><table>
        <thead><tr><th scope="col">New report</th><th scope="col">Earlier closed report</th><th scope="col">Match</th></tr></thead>
        <tbody>{cluster.recurrences.slice(-8).reverse().map(link => <tr key={link.id}>
          <td><a className="text-link" href={'#grievances/' + link.id}>{link.id}</a></td>
          <td><a className="text-link" href={'#grievances/' + link.previous}>{link.previous}</a></td>
          <td>{link.kind} · {Math.round(link.score * 100)}%</td>
        </tr>)}</tbody>
      </table></div> : <Empty text="No returns after closure in this cluster." />}
    </Panel>
  </>
}

export function Pulse({ data, threshold, setThreshold, initial }: { data: Analytics; threshold: number; setThreshold: (value: number) => void; initial?: string }) {
  const [scope, setScope] = useState(initial ?? '')
  const [cleared, setCleared] = useState(false)
  const rows = data.risks.filter(item => !scope || item.service === scope)
  const topics = new Map(data.clusters.map(item => [item.id, item.topic]))
  return <>
    <div className="two-columns"><HotspotMap risks={rows} threshold={threshold} /><Signals risks={rows} threshold={threshold} /></div>
    <Panel title="Location risk register" subtitle="Scores prioritize inspection. They are heuristic and uncalibrated."
      action={<label className="threshold">Alert threshold <input type="number" min="0" max="100" value={cleared ? '' : threshold} onBlur={() => setCleared(false)}
        onChange={event => {
          setCleared(!event.target.value)
          if (event.target.value) setThreshold(Math.max(0, Math.min(100, Number(event.target.value))))
        }} /></label>}>
      <div className="filters"><label><span className="sr-only">Filter risk by service</span><select value={scope} onChange={event => setScope(event.target.value)}>
        <option value="">All services</option>{data.services.map(service => <option value={service} key={service}>{serviceName(service)}</option>)}</select></label></div>
      {rows.length ? <div className="table-scroll" role="region" aria-label="Location risk register" tabIndex={0}><table>
        <thead><tr><th scope="col">Location</th><th scope="col">Service</th><th scope="col">This week</th><th scope="col">Baseline / wk</th><th scope="col">Closure returns (14d)</th><th scope="col">Risk</th></tr></thead>
        <tbody>{rows.map(item => <tr key={item.cluster + item.location}>
          <td><strong>{item.location}</strong><span className="secondary">{item.district}</span></td><td><ServiceTag service={item.service} /><span className="secondary">{topics.get(item.cluster)}</span></td>
          <td>{item.recent}</td><td>{item.baseline.toFixed(1)}</td><td>{item.repeats}</td>
          <td><Pill tone={item.score >= threshold ? 'warn' : item.exposed ? 'blue' : 'neutral'}>{item.score}/100 · {item.exposed ? 'Exposed' : item.score >= threshold ? 'Alert' : item.spike ? 'Spike' : 'Monitor'}</Pill></td>
        </tr>)}</tbody>
      </table></div> : <Empty text="No location signals match the filter." />}
    </Panel>
  </>
}

export function Trace({ data, initial }: { data: Analytics; initial?: string }) {
  const initialCluster = data.clusters.find(item => item.id === initial)
  const services = [...new Set(data.dependencies.map(item => item.service))].sort()
  const [service, setService] = useState<Service>(initialCluster?.service ?? services.find(item => item === initial) ?? services[0] ?? '')
  const [district, setDistrict] = useState(initialCluster?.district ?? '')
  const [asset, setAsset] = useState('')
  const [selectedEdge, setSelectedEdge] = useState('')
  const districts = [...new Set(data.dependencies.flatMap(item => item.service === service && item.district ? [item.district] : []))].sort()
  const activeDistrict = districts.includes(district) ? district : districts[0] ?? ''
  const records = data.dependencies.filter(item => item.service === service && (!activeDistrict || item.district === activeDistrict))
  const assets = [...new Map(records.map(item => [item.asset, item])).values()]
  const focus = assets.find(item => item.asset === asset) ?? assets[0]
  const edges = records.filter(item => item.asset === focus?.asset)
  const edge = edges.find(item => item.id === selectedEdge)
  const applicable = data.clusters.filter(item => item.service === service && (!activeDistrict || item.district === activeDistrict))
  const related = applicable.filter(item => item.records.some(record => record.asset === focus?.asset))
  const cluster = related.find(item => item.id === initial) ?? related[0] ?? applicable[0]
  return <>
    <div className="segmented" aria-label="Service dependency graph">{services.map(item => <button key={item} aria-pressed={item === service}
      onClick={() => { setService(item); setAsset(''); setSelectedEdge('') }}><ServiceTag service={item} /></button>)}</div>
    <Panel title="Recorded dependency graph" subtitle="Select a dependency and a connected location to examine the source record."
      action={assets.length > 0 && <div className="inline-group">
        {districts.length > 1 && <select aria-label="Dependency district" value={activeDistrict}
          onChange={event => { setDistrict(event.target.value); setAsset(''); setSelectedEdge('') }}>
          {districts.map(value => <option key={value}>{value}</option>)}</select>}
        <label className="field compact"><span className="sr-only">Dependency asset</span><select value={focus.asset}
        onChange={event => { setAsset(event.target.value); setSelectedEdge('') }}>{assets.map(item => <option key={item.asset} value={item.asset}>{item.label}</option>)}</select></label></div>}>
      {focus ? <div className="graph inset">
        <div className="graph-node"><GitBranch size={22} aria-hidden /><strong>{focus.label}</strong><span>{focus.asset} · {focus.kind}</span></div>
        <div className="graph-branches">{edges.map(item => <button key={item.id} className="graph-location" aria-pressed={selectedEdge === item.id}
          onClick={() => setSelectedEdge(item.id)}><strong>{item.location}</strong><span>{item.id} · {cluster?.exposed.includes(item.location) && cluster.records.some(record => record.id === item.id) ? 'Exposure flagged' : 'Recorded link'}</span></button>)}</div>
        {edge && <div className="recommendation" role="status"><GitBranch size={18} aria-hidden /><span><strong>Source record {edge.id}</strong>
          {edge.location} is linked to {focus.label} ({focus.asset}) in the supplied synthetic records.</span></div>}
      </div> : <Empty text="No supplied dependencies for this service." />}
    </Panel>
    {cluster && <Panel title="Preventive inspection" subtitle="Connected locations can share exposure even without a matching report.">
      <div className="inset"><p>{cluster.action}</p>
        {cluster.exposed.length > 0 && <ul>{cluster.exposed.map(item => <li key={item}>{item} · No matching symptom report</li>)}</ul>}
        <div className="inline-group"><LinkButton to={'planner/' + cluster.id}>Plan inspection</LinkButton>
          <a className="text-link" href="#pulse">Review risk register <ArrowUpRight size={14} aria-hidden /></a></div>
      </div>
    </Panel>}
  </>
}
