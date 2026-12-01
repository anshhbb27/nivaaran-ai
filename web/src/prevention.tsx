import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowUpRight, Bot, ClipboardCheck, Send } from 'lucide-react'
import { api, useResource } from './api'
import { Empty, formatDate, LinkButton, LoadState, Panel, Pill, ServiceTag } from './ui'
import { STATUSES, serviceName, type Analytics, type Answer, type Intervention, type Rate, type Status } from './types'

const prompts = [
  'Why are water complaints increasing?', 'Which locations are experiencing repeat complaints?',
  'Which suppliers are associated with grievance clusters?', 'Which interventions require attention?',
  'Which complaints returned after resolution?', 'What preventive action should be prioritized?',
]
const phases = ['Detect', 'Diagnose', 'Recommend', 'Act', 'Verify', 'Learn']

export function Planner({ data, initial }: { data: Analytics; initial?: string }) {
  const clusterById = (id: string) => data.clusters.find(item => item.id === id)
  const [service, setService] = useState(clusterById(initial ?? '')?.id ?? data.clusters[0]?.id ?? '')
  const [title, setTitle] = useState(clusterById(service)?.action ?? '')
  const [owner, setOwner] = useState('')
  const [deadline, setDeadline] = useState('')
  const [saved, setSaved] = useState<Intervention>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const history = useResource<Intervention[]>('/interventions')
  const similar = (history.data ?? []).filter(item => item.cluster === service)
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setSaved(undefined)
    try {
      setSaved(await api<Intervention>('/interventions', { method: 'POST', body: { cluster: service, title, owner, deadline } }))
      history.refresh()
    } catch (issue) {
      setError((issue as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <>
    <ol className="phases" aria-label="Prevention workflow">{phases.map((phase, index) => <li key={phase}
      aria-current={phase === 'Act' ? 'step' : undefined}><span>{index + 1}</span>{phase}</li>)}</ol>
    <div className="two-columns">
      <Panel title="Create intervention" subtitle="Assign a preventive check to a responsible team with a due date.">
        <form className="inset form-grid" onSubmit={event => void submit(event)}>
          <label className="field">Grievance cluster<select required value={service} onChange={event => {
            const value = event.target.value
            setService(value); setTitle(clusterById(value)?.action ?? ''); setSaved(undefined)
          }}>{data.clusters.map(item => <option key={item.id} value={item.id}>{serviceName(item.service)} · {item.district}{data.clusters.some(other => other.id !== item.id && other.service === item.service && other.district === item.district) ? ' · ' + item.topic : ''}</option>)}</select></label>
          <label className="field">Intervention title<textarea value={title} required minLength={3} maxLength={180} onChange={event => setTitle(event.target.value)} /></label>
          <label className="field">Responsible team<input value={owner} required minLength={2} maxLength={100} onChange={event => setOwner(event.target.value)} placeholder="e.g. District inspection team" /></label>
          <label className="field">Deadline<input type="date" value={deadline} required onChange={event => setDeadline(event.target.value)} /></label>
          <button className="button primary" disabled={busy || !data.clusters.length} type="submit">{busy ? 'Saving…' : 'Create intervention'}</button>
          {error && <p className="notice" role="alert">{error}</p>}
          {saved && <div className="notice success" role="status"><ClipboardCheck size={18} aria-hidden />Intervention created. <LinkButton to={'tracker/' + saved.id}>Track intervention</LinkButton></div>}
        </form>
      </Panel>
      <Panel title="Similar interventions" subtitle="Previous work within the selected service cluster.">
        {!history.data ? <LoadState error={history.error} retry={history.refresh} /> : similar.length ? <div className="inset history">
          {similar.map(item => <article key={item.id}><Pill tone={item.status === 'Verified' ? 'teal' : 'neutral'}>{item.status}</Pill>
            <h3>{item.title}</h3><p>{item.feedback || item.owner}</p><LinkButton to={'tracker/' + item.id}>View intervention</LinkButton></article>)}
        </div> : <Empty text="No intervention history for this cluster." />}
      </Panel>
    </div>
  </>
}

function RateBox({ label, rate }: { label: string; rate: Rate }) {
  return <div className="rate"><span>{label}</span><strong>{rate.rate === null ? 'Unavailable' : rate.rate + '%'}</strong>
    <small>{rate.repeats} repeats / {rate.total} reports</small></div>
}

function InterventionDetail({ item, asOf, onSaved }: { item: Intervention; asOf: string; onSaved: (item: Intervention) => void }) {
  const [status, setStatus] = useState(item.status)
  const [feedback, setFeedback] = useState(item.feedback)
  const [completed, setCompleted] = useState(item.completed ?? '')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const options = STATUSES.slice(STATUSES.indexOf(item.status), STATUSES.indexOf(item.status) + 2)
  const requiresDate = status === 'Implemented' || status === 'Verified'
  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setSaved(false)
    setError('')
    try {
      const result = await api<Intervention>('/interventions/' + item.id, {
        method: 'PATCH', body: { status, feedback, completed: requiresDate ? completed : null },
      })
      onSaved(result)
      setFeedback(result.feedback)
      setSaved(true)
    } catch (issue) {
      setError((issue as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <Panel title={item.title} subtitle={item.owner + ' · Due ' + formatDate(item.deadline)}
    action={<Pill tone={item.status === 'Verified' ? 'teal' : 'neutral'}>{item.status}</Pill>}>
    <div className="inset form-grid">
      <div className="inline-group"><ServiceTag service={item.service} />{!item.editable && <Pill>Synthetic history</Pill>}
        {item.deadline < asOf && (item.status === 'Planned' || item.status === 'In progress') && <Pill tone="warn">Past due</Pill>}</div>
      {item.outcome ? <div className="outcome">
        <h3>Repeat rate · {item.outcome.days}-day windows</h3>
        <div className="two-columns"><RateBox label="Before completion" rate={item.outcome.before} /><RateBox label="After completion" rate={item.outcome.after} /></div>
        <p>{item.outcome.caveat} Change alone does not establish causation.
          {!item.outcome.complete && ' The after period is still incomplete at the synthetic reporting date.'}</p>
      </div> : <p className="muted">Record a completion date to compare repeat rates.</p>}
      {item.editable ? <form className="form-grid" onSubmit={event => void submit(event)}>
        <label className="field">Intervention status<select value={status} onChange={event => { setStatus(event.target.value as Status); setSaved(false) }}>
          {options.map(option => <option key={option}>{option}</option>)}</select></label>
        {requiresDate && <label className="field">Completion date<input type="date" required readOnly={item.status === 'Verified'} max={asOf} value={completed} onChange={event => setCompleted(event.target.value)} /></label>}
        <label className="field">Officer feedback<textarea maxLength={600} value={feedback} onChange={event => setFeedback(event.target.value)}
          placeholder="Record findings, follow-up work or verification notes" /></label>
        <button className="button primary" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save update'}</button>
        {saved && <p className="notice success" role="status">Intervention updated.</p>}
        {error && <p className="notice" role="alert">{error}</p>}
      </form> : item.feedback && <div className="evidence"><h3>Officer feedback</h3><p>{item.feedback}</p></div>}
    </div>
  </Panel>
}

export function Tracker({ data, initial }: { data: Analytics; initial?: string }) {
  const result = useResource<Intervention[]>('/interventions')
  const [updates, setUpdates] = useState<Intervention[]>([])
  const [active, setActive] = useState(initial ? Number(initial) : null)
  if (!result.data) return <LoadState error={result.error} retry={result.refresh} />
  const rows = result.data.map(item => updates.find(next => next.id === item.id) ?? item)
  const selected = rows.find(item => item.id === active) ?? rows[0]
  return <div className="tracker-layout">
    <Panel title="Intervention register" subtitle="Workspace actions and synthetic history." action={<LinkButton to="planner">Create</LinkButton>}>
      {rows.length ? <div className="entry-list">{rows.map(item => <button className="entry" aria-pressed={item.id === selected?.id}
        key={item.id} onClick={() => setActive(item.id)}>
        <strong>{item.title}</strong><span>{item.status} · {serviceName(item.service)}{item.district && ' · ' + item.district}</span></button>)}</div>
        : <Empty text="No interventions have been created." />}
    </Panel>
    {selected && <InterventionDetail key={selected.id} item={selected} asOf={data.as_of}
      onSaved={item => setUpdates(list => [...list.filter(value => value.id !== item.id), item])} />}
  </div>
}

export function Copilot() {
  const [question, setQuestion] = useState('')
  const [submitted, setSubmitted] = useState('')
  const [answer, setAnswer] = useState<Answer>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const responseRegion = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if ((answer || error) && matchMedia('(max-width: 580px)').matches) responseRegion.current?.focus()
  }, [answer, error])
  async function ask(value: string) {
    setQuestion(value); setSubmitted(value); setAnswer(undefined); setError(''); setBusy(true)
    try {
      setAnswer(await api<Answer>('/copilot', { method: 'POST', body: { question: value } }))
    } catch (issue) {
      setError((issue as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <div className="tracker-layout">
    <Panel title="Supported questions" subtitle="Choose a question to retrieve evidence from the workspace.">
      <div className="entry-list">{prompts.map(prompt => <button key={prompt} className="entry prompt" disabled={busy} onClick={() => void ask(prompt)}>
        <span>{prompt}</span><ArrowUpRight size={15} aria-hidden /></button>)}</div>
    </Panel>
    <Panel title="Ask Officer Copilot" subtitle="Structured lookup across synthetic records. Supported topics are listed alongside.">
      <div className="inset form-grid">
        <form className="copilot-form" onSubmit={event => { event.preventDefault(); void ask(question.trim()) }}>
          <label className="field">Question<input placeholder="Ask about closures, suppliers or interventions…" required minLength={3} maxLength={300}
            value={question} onChange={event => setQuestion(event.target.value)} /></label>
          <button className="button primary" type="submit" disabled={busy}><Send size={16} aria-hidden /> Ask</button>
        </form>
        {busy && <LoadState />}
        {error && <div ref={responseRegion} tabIndex={-1} className="notice" role="alert">{error}</div>}
        {!submitted && <div className="empty"><Bot size={26} aria-hidden /><p>Select a suggested question or enter your own.</p></div>}
        {answer && <div ref={responseRegion} tabIndex={-1} className="answer" aria-live="polite"><h3>{submitted}</h3><p>{answer.summary}</p>
          {answer.evidence.length ? <ul>{answer.evidence.map(item => <li key={item.label + item.detail}><a className="text-link" href={'#' + item.route}>{item.label}<ArrowUpRight size={13} aria-hidden /></a><span>{item.detail}</span></li>)}</ul>
            : <p className="muted">No matching evidence was returned.</p>}</div>}
      </div>
    </Panel>
  </div>
}

export function Methodology() {
  return <div className="method-grid">
    <Panel title="CauseIQ" subtitle="Root-cause intelligence"><div className="inset evidence">
      <p>Unicode normalization and a bilingual symptom vocabulary map English and Hindi phrases to shared terms. Character TF-IDF cosine similarity compares up to 40 earlier reports per service within 30 days.</p>
      <p>District and service group the recorded symptoms. Evidence combines affected locations, shared dependencies and reports matched after a local closure. Every hypothesis includes supporting signals and gaps for officer review.</p>
    </div></Panel>
    <Panel title="PulseIQ" subtitle="Early warning intelligence"><div className="inset evidence">
      <p>The latest seven days are compared with the previous 28 days. Severity, excess volume, closure returns and shared exposure contribute to a 0–100 prioritization score.</p>
      <p>The alert threshold changes what is highlighted. Scores are heuristic and have not been calibrated as probabilities.</p>
    </div></Panel>
    <Panel title="TraceIQ" subtitle="Dependency intelligence"><div className="inset evidence">
      <p>Each graph edge comes from a supplied location-to-supplier, batch, contractor or asset record. Shared exposure is flagged when a recorded dependency links affected and unreported locations.</p>
      <p>Field teams can inspect the source record and open an intervention from a suggested check.</p>
    </div></Panel>
    <Panel title="Verification and privacy" subtitle="Synthetic data and observational outcomes"><div className="inset evidence">
      <p>Before and after windows use service-level repeat reports divided by total reports. Small samples and changes in reporting can alter the measured rates. Improvements cannot be attributed from this comparison alone.</p>
      <p>All complaint, dependency and history records are fictional. Workspace updates are scoped to a private browser cookie. Use team names and avoid personal information in notes.</p>
    </div></Panel>
  </div>
}
