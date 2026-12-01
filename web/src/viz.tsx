import { useState } from 'react'
import { AlertTriangle, ArrowUpRight, MapPin } from 'lucide-react'
import { Panel, Pill } from './ui'
import { serviceName, type Risk, type Trend } from './types'

const colors = ['#178778', '#4378bd', '#9272b6', '#b45c2c', '#4867a4', '#996310']
const x = (index: number) => 44 + 75 * index

export function TrendChart({ trend }: { trend: Trend[] }) {
  const [weeks, setWeeks] = useState(8)
  const [active, setActive] = useState(7)
  const series = trend.slice(-weeks)
  const services = Object.keys(series[0].counts)
  const [focus, setFocus] = useState('')
  const visible = focus ? [focus] : services.slice(0, 6)
  const limit = Math.max(4, Math.ceil(Math.max(...series.flatMap(week => visible.map(service => week.counts[service]))) / 4) * 4)
  const y = (value: number) => 165 - value * 140 / limit
  const selected = Math.min(active, weeks - 1)
  const chartX = (index: number) => x(index * 7 / (weeks - 1))
  return <Panel title="Complaint trends" subtitle="Weekly volume by service category"
    action={<label className="compact-select"><span className="sr-only">Reporting period</span><select value={weeks} onChange={event => {
      const count = Number(event.target.value)
      setWeeks(count)
      setActive(count - 1)
    }}><option value="8">Last 8 weeks</option><option value="4">Last 4 weeks</option></select></label>}>
    <div className="chart-content">
      <svg className="trend-chart" viewBox="0 0 600 200" role="img" aria-label="Line chart of weekly complaints by service. Use the chart controls below for exact counts.">
        {[0, 1, 2, 3, 4].map(mark => <g key={mark}>
          <line x1="44" y1={y(mark * limit / 4)} x2="577" y2={y(mark * limit / 4)} className="grid-line" />
          <text x="29" y={y(mark * limit / 4) + 4} textAnchor="end">{mark * limit / 4}</text>
        </g>)}
        <line x1={chartX(selected)} x2={chartX(selected)} y1="21" y2="166" className="active-line" />
        {visible.map((service, index) => {
          const points = series.map((week, index) => chartX(index) + ',' + y(week.counts[service])).join(' ')
          return <g key={service}>
            {index === 0 && <polygon points={chartX(0) + ',165 ' + points + ' ' + chartX(weeks - 1) + ',165'} fill={colors[index]} opacity=".07" />}
            <polyline points={points} fill="none" stroke={colors[index]} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"
              strokeDasharray={service === 'food' ? '5 3' : service === 'roads' ? '2 4' : undefined} />
            {series.map((week, point) => <circle key={week.label} cx={chartX(point)} cy={y(week.counts[service])}
              r={selected === point ? 4.5 : 2.4} fill={colors[index]} />)}
          </g>
        })}
        {series.map((week, index) => <text key={week.label} x={chartX(index)} y="190" textAnchor="middle">{week.label}</text>)}
      </svg>
      <div className="chart-legend"><select aria-label="Chart week" value={selected} onChange={event => setActive(Number(event.target.value))}>
        {series.map((week, index) => <option key={week.label} value={index}>{week.label}</option>)}
      </select><select aria-label="Chart service" value={focus} onChange={event => setFocus(event.target.value)}>
        <option value="">{services.length > 6 ? 'First 6 services' : 'All services'}</option>
        {services.map(service => <option value={service} key={service}>{serviceName(service)}</option>)}</select>
        {visible.map((service, index) => <span className={'legend-item ' + service} key={service}>
        <svg width="7" height="7" aria-hidden><circle cx="3.5" cy="3.5" r="3.5" fill={colors[index]} /></svg>{serviceName(service)} <strong>{series[selected].counts[service]}</strong>
      </span>)}</div>
    </div>
  </Panel>
}

const geographicPosition = ([longitude, latitude]: NonNullable<Risk['coordinates']>) => ({
  x: 31 + (longitude - 74) * 35, y: 21 + (26.5 - latitude) * 34,
})

export function HotspotMap({ risks, threshold = 70 }: { risks: Risk[]; threshold?: number }) {
  const [selected, setSelected] = useState('')
  const districtNames = [...new Set(risks.map(risk => risk.district))].sort()
  const districts = districtNames.map(district => risks.filter(risk => risk.district === district).sort((a, b) => b.score - a.score)[0])
  const district = districts.find(item => item.district === selected) || districts[0]
  return <Panel title="District hotspots" subtitle="Madhya Pradesh · schematic map">
    <div className="map-content">
      <svg viewBox="0 0 365 225" className="hotspot-map" role="img" aria-label="Schematic district map of Madhya Pradesh. Select a district below for location details.">
        <path className="state-outline" d="M32 133 45 112 61 104 67 80 94 75 111 56 140 58 165 37 169 20 189 20 200 40 192 64 218 78 239 66 246 88 275 84 281 100 310 106 334 93 345 112 329 141 312 147 301 176 275 170 259 186 242 177 220 193 196 188 172 206 149 187 127 196 112 177 95 180 78 157 53 162Z" />
        <path className="district-lines" d="M45 133h288M74 173l29-86 52-9 36 107m-74 8 18-64 76-51 39 107m-4-98-4 79 75-24M167 58l18 43 10 86" />
        {districts.map(item => {
          if (!item.coordinates) return null
          const { x, y } = geographicPosition(item.coordinates)
          return <g key={item.district}>
            <circle cx={x} cy={y} r={item.district === district?.district ? 14 : 10} className={item.score >= threshold ? 'hot high' : 'hot'} />
            <circle cx={x} cy={y} r="4.5" className={item.score >= threshold ? 'map-dot high' : 'map-dot'} />
            <text x={x + 12} y={y + 4}>{item.district}</text>
          </g>
        })}
      </svg>
      <div className="district-options" aria-label="Districts">{districts.map(item =>
        <button type="button" key={item.district} className="district-button" aria-pressed={item.district === district?.district}
          onClick={() => setSelected(item.district)}><MapPin size={13} aria-hidden />{item.district}</button>)}</div>
      {district && <div className="map-summary" aria-live="polite"><span>{district.district} peak score{!district.coordinates && ' · No map coordinates'}</span>
        <Pill tone={district.score >= threshold ? 'warn' : 'teal'}>{district.score}/100</Pill></div>}
    </div>
  </Panel>
}

export function Signals({ risks, threshold }: { risks: Risk[]; threshold: number }) {
  const signals = [
    ...risks.filter(item => !item.exposed && item.score >= threshold).filter((item, i, all) => all.findIndex(row => row.service === item.service) === i).slice(0, 2),
    ...risks.filter(item => item.exposed).slice(0, 1),
  ]
  return <Panel title="Priority signals" subtitle="Locations that warrant review"
    action={<span className="signal-icon"><AlertTriangle size={17} aria-hidden /></span>} className="signals-panel">
    <div className="signals">{signals.length ? signals.map(item =>
      <a className="signal-row" href={item.exposed ? '#trace/' + item.cluster : '#pulse/' + item.service} key={item.cluster + item.location}>
        <span className={'signal-indicator ' + (item.exposed ? 'exposure' : 'priority')} />
        <div><strong>{item.location}</strong><span>{item.exposed ? 'Recorded dependency exposure' : item.spike ? 'Spike above historical baseline' : 'Elevated heuristic risk'}</span>
          <small>{item.exposed ? 'No matching complaint at this location' : item.recent + ' this week · ' + item.baseline.toFixed(1) + '/week baseline'}</small></div>
        <ArrowUpRight size={16} aria-hidden />
      </a>) : <p className="muted">No signals at this threshold.</p>}</div>
    <a className="all-signals" href="#pulse">Review all signals <ArrowUpRight size={15} aria-hidden /></a>
  </Panel>
}
