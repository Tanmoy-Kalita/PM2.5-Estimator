import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, ArrowDownToLine, ArrowRight, BarChart3, Check, ChevronDown,
  CircleAlert, CloudSun, Database, FileUp, FlaskConical, Globe2, Layers3,
  LoaderCircle, MapPin, Play, Search, SlidersHorizontal, Table2, Wind,
} from 'lucide-react'
import {
  Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
  Scatter, ScatterChart, Line, LineChart,
} from 'recharts'

const navigation = [
  ['Overview', Activity], ['Model lab', FlaskConical],
  ['Results', BarChart3], ['Data explorer', Table2],
]
const families = [
  ['run_ml', 'Machine learning', 'Random Forest, XGBoost, SVM, KNN, LightGBM, CatBoost'],
  ['run_dl', 'Deep learning', 'Dense neural network and LSTM'],
  ['run_ens', 'Ensemble methods', 'Bagging, voting, stacking and blending'],
  ['run_hyb', 'Hybrid models', 'Random Forest, XGBoost and SVM with LSTM'],
  ['run_kfold', 'Cross-validation', 'Five-fold validation across ML models'],
]
const categories = ['Good', 'Satisfactory', 'Moderately polluted', 'Poor', 'Very poor', 'Severe']
const colors = ['#29a778', '#e5b23c', '#ee873e', '#df5555', '#9857b7', '#80394e']
const defaults = { run_ml: true, run_dl: false, run_ens: false, run_hyb: false, run_kfold: false, dl_epochs: 50, dl_batch_size: 32 }
const sampleCities = ['Delhi', 'London', 'Tokyo', 'New York']

async function request(path, options = {}) {
  const response = await fetch(path, options)
  if (!response.ok) {
    let message = 'The request could not be completed.'
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
    } catch {}
    throw new Error(message)
  }
  return response.json()
}
const jsonPost = (body) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const format = (n, digits = 1) => n == null || !Number.isFinite(Number(n)) ? '—' : Number(n).toFixed(digits)
const downloadCsv = (rows, filename) => {
  if (!rows.length) return
  const keys = Object.keys(rows[0])
  const escape = (v) => '"' + String(v ?? '').replaceAll('"', '""') + '"'
  const csv = [keys.map(escape).join(','), ...rows.map(r => keys.map(k => escape(r[k])).join(','))].join('\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function BrandMark() {
  return <svg viewBox="0 0 40 40" fill="none" aria-hidden="true">
    <path d="M6 15h19c5 0 5-7 0-7-2.5 0-4 1.5-4.5 3.5M5 21h27c5 0 5 7 0 7-2.5 0-4-1.4-4.6-3.3M9 27h10c4 0 5 5 1 6-2 .5-3.5-.5-4-2" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round"/>
  </svg>
}

const contours = Array.from({ length: 18 }, (_, i) => {
  const points = Array.from({ length: 100 }, (_, j) => {
    const t = j / 100 * Math.PI * 2
    const r = 23 + i * 12
    const wave = 1 + .13 * Math.sin(3 * t + i * .07) + .08 * Math.cos(5 * t - .8) + .05 * Math.sin(7 * t)
    return [285 + Math.cos(t) * r * 1.35 * wave, 145 + Math.sin(t) * r * .72 * wave]
  })
  return points.map(([x,y], j) => `${j ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ') + ' Z'
})
function Atmosphere() {
  return <svg className="atmosphere" viewBox="0 0 550 280" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs>
      <pattern id="grid" width="26" height="26" patternUnits="userSpaceOnUse"><path d="M26 0H0V26" fill="none" stroke="#82d5e3" strokeOpacity=".13" strokeWidth="1"/></pattern>
      <radialGradient id="glow"><stop stopColor="#45c9cf" stopOpacity=".32"/><stop offset="1" stopColor="#45c9cf" stopOpacity="0"/></radialGradient>
      <linearGradient id="line" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#73dae2" stopOpacity=".15"/><stop offset=".55" stopColor="#87eced" stopOpacity=".8"/><stop offset="1" stopColor="#5da8cb" stopOpacity=".24"/></linearGradient>
    </defs>
    <rect width="550" height="280" fill="url(#grid)"/>
    <ellipse cx="285" cy="145" rx="220" ry="125" fill="url(#glow)"/>
    {contours.map((d,i) => <path key={i} d={d} fill="none" stroke="url(#line)" strokeWidth={i % 4 === 0 ? 1.6 : .9} opacity={.85}/>)}
    <circle cx="287" cy="142" r="13" fill="#63e3df" opacity=".18"/><circle cx="287" cy="142" r="5" fill="#b5ffed"/>
    <path d="M299 137l25-25h54" stroke="#9dece6" strokeWidth="1" fill="none" opacity=".8"/>
    <text x="329" y="104" fill="#b4eee9" fontSize="10" letterSpacing="1.5">PM2.5</text>
  </svg>
}

function Hero() {
  return <section className="hero">
    <Atmosphere/>
    <div className="hero-copy">
      <div className="eyebrow hero-eyebrow"><span className="pulse-dot"/> Air quality workspace</div>
      <h1>PM2.5 Estimator</h1>
      <p>Explore air quality data, train prediction models, and compare results in one workspace.</p>
      <div className="hero-meta"><span><Globe2 size={15}/> Open-Meteo data</span><i/><span><Layers3 size={15}/> 15 model options</span></div>
    </div>
  </section>
}
function CardHeading({ icon: Icon, title, subtitle, number }) {
  return <div className="card-heading">
    <div className="icon-box"><Icon size={21}/></div>
    <div><div className="heading-line"><h2>{title}</h2>{number && <span className="step">{number}</span>}</div><p>{subtitle}</p></div>
  </div>
}
function Notice({ children }) {
  return children ? <div className="notice" role="alert"><CircleAlert size={17}/><span>{children}</span></div> : null
}

function SourceCard({ onLoad, dataset, loading, disabled, onBusy }) {
  const [mode, setMode] = useState('live')
  const [query, setQuery] = useState('')
  const [locations, setLocations] = useState([])
  const [selected, setSelected] = useState(null)
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const [file, setFile] = useState(null)
  const [name, setName] = useState('My dataset')
  const fileRef = useRef(null)
  const autoSelect = useRef(false)
  useEffect(() => {
    let active = true
    if (query.trim().length < 2 || selected) { setLocations([]); setSearching(false); return }
    setSearching(true)
    const timer = setTimeout(() => {
      request('/api/locations?q=' + encodeURIComponent(query.trim()))
        .then(data => {
          if (!active) return
          setLocations(data.locations)
          if (autoSelect.current && data.locations.length) {
            setSelected(data.locations[0]); setLocations([]); autoSelect.current = false
          }
        })
        .catch(e => { if (active) setError(e.message) })
        .finally(() => { if (active) setSearching(false) })
    }, 350)
    return () => { active = false; clearTimeout(timer) }
  }, [query, selected])
  const selectCity = (city) => { setSelected(city); setQuery(city.display_name); setLocations([]); setError('') }
  const load = async () => {
    setError('')
    onBusy(true)
    try {
      let data
      if (mode === 'live') {
        data = await request('/api/datasets/live', jsonPost({ lat: selected.lat, lon: selected.lon, name: selected.display_name }))
      } else {
        data = await request('/api/datasets/csv?name=' + encodeURIComponent(name || 'Uploaded dataset'), { method: 'POST', body: file })
      }
      onLoad(data)
    } catch (e) { setError(e.message) }
    finally { onBusy(false) }
  }
  return <section className="card source-card">
    <CardHeading icon={Database} title="Data source" subtitle="Choose the data for your analysis." number="01"/>
    <div className="segmented" role="group" aria-label="Data source">
      <button className={mode === 'live' ? 'active' : ''} onClick={() => { setMode('live'); setError('') }}><Globe2 size={16}/> Live location</button>
      <button className={mode === 'csv' ? 'active' : ''} onClick={() => { setMode('csv'); setError('') }}><FileUp size={16}/> Upload CSV</button>
    </div>
    {mode === 'live' ? <>
      <label className="field-label" htmlFor="city">Search for a location</label>
      <div className="search-wrap">
        <div className="input-icon"><Search size={18}/><input id="city" value={query} autoComplete="off" placeholder="Search city or region" onChange={e => { setQuery(e.target.value); setSelected(null); setError(''); autoSelect.current = false }}/>{searching && <LoaderCircle className="spin" size={17}/>}</div>
        {locations.length > 0 && !selected && <div className="suggestions">{locations.map((city,i) => <button key={i} onClick={() => selectCity(city)}><MapPin size={15}/>{city.display_name}</button>)}</div>}
      </div>
      {selected ? <div className="selected-city"><Check size={15}/> {selected.display_name}</div> : <div className="quick-cities"><span>Try a city</span>{sampleCities.map(city => <button key={city} onClick={() => { autoSelect.current = true; setSelected(null); setQuery(city); setError('') }}>{city}</button>)}</div>}
      <div className="source-note"><CloudSun size={20}/><div><strong>Open-Meteo</strong><p>Hourly air quality and weather data, aggregated into daily records.</p></div></div>
    </> : <>
      <label className="field-label" htmlFor="dataset-name">Dataset name</label>
      <input id="dataset-name" className="text-input" value={name} maxLength={80} onChange={e => setName(e.target.value)}/>
      <input ref={fileRef} type="file" accept=".csv,text/csv" className="hidden" onChange={e => setFile(e.target.files?.[0] || null)}/>
      <button className="upload-zone" onClick={() => fileRef.current?.click()}><FileUp size={21}/><span>{file ? file.name : 'Choose a CSV file'}</span><small>Up to 10 MB · 20–10,000 rows</small></button>
      <p className="help-text">Use daily NO2, SO2, CO, O3, aerosol_optical_depth, temperature_2m, RelativeHumidity, WindSpeed and PM2.5. Include Date for time-based splits.</p>
    </>}
    <Notice>{error}</Notice>
    <button className="primary wide" disabled={loading || disabled || (mode === 'live' ? !selected : !file)} onClick={load}>
      {loading ? <LoaderCircle size={17} className="spin"/> : <ArrowRight size={17}/>} {loading ? 'Loading data…' : mode === 'live' ? 'Load modeled history' : 'Load CSV data'}
    </button>
    {dataset && <div className="loaded-note"><Check size={15}/> Loaded {dataset.name}</div>}
  </section>
}

function ModelCard({ settings, setSettings, dataset, job, onRun, loading }) {
  const running = job && ['queued','running'].includes(job.status)
  const hasSelection = families.some(([key]) => settings[key])
  return <section className="card model-card">
    <CardHeading icon={SlidersHorizontal} title="Model setup" subtitle="Select the methods to evaluate." number="02"/>
    <div className="family-list">{families.map(([key, label, description]) =>
      <label className="family" key={key}>
        <input type="checkbox" checked={settings[key]} disabled={running} onChange={e => setSettings(s => ({ ...s, [key]: e.target.checked }))}/>
        <span className="check-box"><Check size={13}/></span>
        <span><strong>{label}</strong><small>{description}</small></span>
      </label>)}</div>
    <details className="advanced">
      <summary>Deep learning settings <ChevronDown size={16}/></summary>
      <div className="settings-grid">
        <label>Epochs<input type="number" min="1" max="200" value={settings.dl_epochs} onChange={e => setSettings(s => ({ ...s, dl_epochs: Math.max(1, Math.min(200, +e.target.value || 1)) }))}/></label>
        <label>Batch size<input type="number" min="8" max="128" value={settings.dl_batch_size} onChange={e => setSettings(s => ({ ...s, dl_batch_size: Math.max(8, Math.min(128, +e.target.value || 8)) }))}/></label>
      </div>
    </details>
    <button className="primary wide" disabled={!dataset || !hasSelection || running || loading} onClick={onRun}>
      {running ? <LoaderCircle className="spin" size={17}/> : <Play size={16}/>} {running ? 'Analysis running…' : 'Run analysis'}
    </button>
    <p className="button-hint">{running ? job.message : dataset ? 'Training uses a chronological split when dates are available.' : 'Load a dataset to enable analysis.'}</p>
  </section>
}

function Metric({ label, value, unit, icon: Icon, tone = '' }) {
  return <div className="metric"><div className={'metric-icon ' + tone}><Icon size={18}/></div><div><span>{label}</span><strong>{value} <small>{unit}</small></strong></div></div>
}
function Chart({ rows, dataKey, label, color = '#168d92' }) {
  const step = Math.max(1, Math.ceil(rows.length / 500))
  const sampled = rows.filter((_,i) => i % step === 0)
  return <div className="chart"><ResponsiveContainer width="100%" height="100%">
    <AreaChart data={sampled} margin={{ top: 12, right: 16, left: 0, bottom: 4 }}>
      <defs><linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={.3}/><stop offset="100%" stopColor={color} stopOpacity={.02}/></linearGradient></defs>
      <CartesianGrid stroke="#e6edf0" strokeDasharray="3 4" vertical={false}/>
      <XAxis dataKey="label" tick={{fontSize: 11, fill: '#617584'}} minTickGap={45} axisLine={false} tickLine={false}/>
      <YAxis tick={{fontSize: 11, fill: '#617584'}} axisLine={false} tickLine={false} width={42}/>
      <Tooltip contentStyle={{borderRadius: 10, border: '1px solid #dce6e9'}}/>
      <Area type="monotone" dataKey={dataKey} name={label} stroke={color} strokeWidth={2} fill="url(#areaFill)" dot={false}/>
    </AreaChart>
  </ResponsiveContainer></div>
}
function Distribution({ dataset }) {
  return <div className="distribution">{dataset.distribution.map((item,i) => <div className="dist-row" key={item.category}>
    <span><i style={{background: colors[i]}}/>{item.category}</span>
    <div className="dist-track"><b style={{width: (item.count / dataset.summary.count * 100) + '%', background: colors[i]}}/></div><strong>{item.count}</strong>
  </div>)}</div>
}
function ComparisonChart({ rows }) {
  const step = Math.max(1, Math.ceil(rows.length / 500))
  return <div className="chart"><ResponsiveContainer width="100%" height="100%">
    <LineChart data={rows.filter((_, i) => i % step === 0)} margin={{top: 12, right: 16, left: 0, bottom: 4}}>
      <CartesianGrid stroke="#e6edf0" strokeDasharray="3 4" vertical={false}/>
      <XAxis dataKey="label" tick={{fontSize: 11, fill: '#617584'}} minTickGap={45} axisLine={false} tickLine={false}/>
      <YAxis tick={{fontSize: 11, fill: '#617584'}} axisLine={false} tickLine={false} width={42}/>
      <Tooltip contentStyle={{borderRadius: 10, border: '1px solid #dce6e9'}}/>
      <Line type="linear" dataKey="actual" name="Actual" stroke="#168d92" strokeWidth={2} dot={false}/>
      <Line type="linear" dataKey="predicted" name="Estimated" stroke="#557cba" strokeWidth={2} dot={false}/>
    </LineChart>
  </ResponsiveContainer><div className="chart-legend"><span><i/> Actual</span><span><i/> Estimated</span></div></div>
}
function DatasetSummary({ dataset }) {
  const rows = dataset.rows.map((r,i) => ({ label: r.Date?.slice(0,10) || String(i + 1), value: r['PM2.5'] }))
  return <section className="card summary-card">
    <CardHeading icon={Activity} title="Dataset overview" subtitle={dataset.name}/>
    <div className="metrics">
      <Metric label="Records" value={dataset.summary.count.toLocaleString()} icon={Database}/>
      <Metric label="Mean PM2.5" value={format(dataset.summary.mean)} unit="µg/m³" icon={Wind}/>
      <Metric label="Peak PM2.5" value={format(dataset.summary.max)} unit="µg/m³" icon={Activity}/>
      <Metric label="Mean category" value={dataset.summary.category} icon={CloudSun} tone="warm"/>
    </div>
    {dataset.live && <div className="live-strip"><span><b>Latest available</b> {dataset.live.time}</span><span>Temperature {format(dataset.live.temperature)} °C</span><span>Humidity {format(dataset.live.humidity)}%</span><span>Wind {format(dataset.live.wind_speed)} km/h</span></div>}
    <div className="subheading"><h3>PM2.5 over time</h3><span>µg/m³</span></div>
    <Chart rows={rows} dataKey="value" label="PM2.5"/>
  </section>
}
function GettingStarted() {
  return <section className="getting">
    <div className="section-label"><span/> Getting started</div>
    <div className="steps">
      {[[MapPin,'1','Load data','Search a city or upload a CSV dataset.'],[SlidersHorizontal,'2','Choose models','Select the model families to train.'],[BarChart3,'3','Explore results','Compare scores, predictions, and AQI.']].map(([Icon,n,title,desc]) =>
        <div className="step-card" key={n}><div className="step-icon"><Icon size={19}/></div><div><strong>{title}</strong><p>{desc}</p></div><span>{n}</span></div>)}
    </div>
  </section>
}
function Empty({ icon: Icon, title, text, action, onAction }) {
  return <section className="card empty"><div className="empty-icon"><Icon size={28}/></div><h2>{title}</h2><p>{text}</p><button className="primary" onClick={onAction}>{action} <ArrowRight size={16}/></button></section>
}
function Results({ result, onNavigate }) {
  const names = Object.keys(result?.models || {})
  const [chosen, setChosen] = useState('')
  const best = names.reduce((a, b) => result.models[a].R2 >= result.models[b].R2 ? a : b, names[0])
  const model = names.includes(chosen) ? chosen : best
  if (!result) return <Empty icon={BarChart3} title="No analysis results yet" text="Load a dataset and run an analysis to compare model performance." action="Open model lab" onAction={() => onNavigate('Model lab')}/>
  const rows = names.map(n => ({ Model: n, 'R²': result.models[n].R2, RMSE: result.models[n].RMSE, MAE: result.models[n].MAE }))
  const current = result.models[model]
  const points = current ? result.actual.map((actual,i) => ({ label: result.dates[i], actual, predicted: current.predicted[i] })) : []
  return <div className="stack">
    {names.length > 0 && <section className="card">
      <CardHeading icon={BarChart3} title="Model comparison" subtitle="Performance on the held-out test set."/>
      <div className="table-scroll"><table><thead><tr>{Object.keys(rows[0]).map(k => <th key={k}>{k}</th>)}</tr></thead><tbody>{rows.sort((a,b) => b['R²'] - a['R²']).map(r => <tr key={r.Model}>{Object.values(r).map((v,i) => <td key={i}>{v}</td>)}</tr>)}</tbody></table></div>
      <button className="secondary" onClick={() => downloadCsv(rows,'model-results.csv')}><ArrowDownToLine size={16}/> Export results</button>
    </section>}
    {current && <section className="card">
      <div className="subheading"><h2>Prediction detail</h2><select value={model} onChange={e => setChosen(e.target.value)}>{names.map(n => <option key={n}>{n}</option>)}</select></div>
      <div className="metrics"><Metric label="R² score" value={format(current.R2, 3)} icon={Activity}/><Metric label="RMSE" value={format(current.RMSE)} unit="µg/m³" icon={BarChart3}/><Metric label="MAE" value={format(current.MAE)} unit="µg/m³" icon={Wind}/><Metric label="Band match" value={format(current.aqiMatch)} unit="%" icon={Check}/></div>
      <h3>Actual and estimated PM2.5</h3><ComparisonChart rows={points}/>
      <h3>Actual vs estimated</h3><div className="chart"><ResponsiveContainer width="100%" height="100%"><ScatterChart><CartesianGrid stroke="#e6edf0"/><XAxis type="number" dataKey="actual" name="Actual"/><YAxis type="number" dataKey="predicted" name="Estimated"/><Tooltip cursor={{strokeDasharray:'3 3'}}/><Scatter data={points} fill="#168d92"/></ScatterChart></ResponsiveContainer></div>
      <h3>CPCB PM2.5 band comparison</h3><p className="help-text">Within ±10 µg/m³: {current.within10}% · Within ±20 µg/m³: {current.within20}%</p>
      <div className="table-scroll"><table><thead><tr><th>Category</th><th>Actual</th><th>Predicted</th><th>Match %</th></tr></thead><tbody>{current.aqi.map(r => <tr key={r['AQI Category']}>{Object.values(r).map((v,i) => <td key={i}>{v}</td>)}</tr>)}</tbody></table></div>
      <button className="secondary" onClick={() => downloadCsv(points,'prediction-comparison.csv')}><ArrowDownToLine size={16}/> Export predictions</button>
    </section>}
    {Object.keys(result.kfold || {}).length > 0 && <section className="card"><h2>Cross-validation</h2><div className="table-scroll"><table><thead><tr><th>Model</th><th>Mean R²</th><th>Std R²</th><th>Mean RMSE</th><th>Std RMSE</th></tr></thead><tbody>{Object.entries(result.kfold).map(([n,v]) => <tr key={n}><td>{n}</td><td>{v['Mean R2']}</td><td>{v['Std R2']}</td><td>{v['Mean RMSE']}</td><td>{v['Std RMSE']}</td></tr>)}</tbody></table></div><button className="secondary" onClick={() => downloadCsv(Object.entries(result.kfold).map(([Model,v]) => ({Model,...v})),'cross-validation.csv')}><ArrowDownToLine size={16}/> Export validation</button></section>}
  </div>
}
function Explorer({ dataset, onNavigate }) {
  const [page, setPage] = useState(0)
  if (!dataset) return <Empty icon={Table2} title="No dataset loaded" text="Load modeled history or a CSV to inspect records and feature relationships." action="Choose data" onAction={() => onNavigate('Overview')}/>
  const keys = Object.keys(dataset.rows[0] || {})
  const pageSize = 20
  return <div className="stack"><DatasetSummary dataset={dataset}/>
    <section className="card"><CardHeading icon={Activity} title="Feature correlation" subtitle="Pearson correlation between features and PM2.5."/>
      <div className="table-scroll"><table className="heatmap"><thead><tr><th></th>{dataset.correlation.labels.map(n => <th key={n}>{n}</th>)}</tr></thead><tbody>{dataset.correlation.labels.map(n => <tr key={n}><th>{n}</th>{dataset.correlation.labels.map(m => {
        const v = dataset.correlation.values[m]?.[n]
        return <td key={m} style={{background: v == null ? '#f2f5f6' : `rgba(${v >= 0 ? '22,141,146' : '209,103,71'},${Math.abs(v) * .75 + .06})`}}>{format(v,2)}</td>
      })}</tr>)}</tbody></table></div>
    </section>
    <section className="card"><div className="subheading"><h2>Data records</h2><button className="secondary" onClick={() => downloadCsv(dataset.rows,'pm25-data.csv')}><ArrowDownToLine size={16}/> Export CSV</button></div>
      <div className="table-scroll"><table><thead><tr>{keys.map(k => <th key={k}>{k}</th>)}</tr></thead><tbody>{dataset.rows.slice(page * pageSize, (page+1)*pageSize).map((r,i) => <tr key={i}>{keys.map(k => <td key={k}>{typeof r[k] === 'number' ? format(r[k],2) : String(r[k] ?? '').slice(0,10)}</td>)}</tr>)}</tbody></table></div>
      <div className="pagination"><button className="secondary" disabled={!page} onClick={() => setPage(p => p-1)}>Previous</button><span>Page {page+1} of {Math.ceil(dataset.rows.length/pageSize)}</span><button className="secondary" disabled={(page+1)*pageSize >= dataset.rows.length} onClick={() => setPage(p => p+1)}>Next</button></div>
    </section>
    <section className="card"><h2>PM2.5 bands</h2><Distribution dataset={dataset}/></section>
  </div>
}

export default function App() {
  const [page, setPage] = useState('Overview')
  const [dataset, setDataset] = useState(null)
  const [settings, setSettings] = useState(defaults)
  const [loading, setLoading] = useState(false)
  const [job, setJob] = useState(null)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [online, setOnline] = useState(false)
  useEffect(() => {
    const check = () => request('/api/health').then(() => setOnline(true)).catch(() => setOnline(false))
    check(); const timer = setInterval(check, 30000); return () => clearInterval(timer)
  }, [])
  useEffect(() => {
    if (!job || !['queued','running'].includes(job.status)) return
    let active = true
    const timer = setTimeout(() => request('/api/jobs/' + job.id).then(j => {
      if (!active) return
      setJob(j)
      if (j.status === 'complete') { setResult(j.result); setPage('Results') }
      if (j.status === 'failed') setError(j.message)
    }).catch(e => { if (active) { setError(e.message); setJob(null) } }), 1500)
    return () => { active = false; clearTimeout(timer) }
  }, [job])
  const onLoad = (data) => { setDataset(data); setResult(null); setJob(null); setError('') }
  const run = async () => {
    setError('')
    try { setJob(await request('/api/jobs', jsonPost({ dataset_id: dataset.id, ...settings }))) }
    catch (e) { setError(e.message) }
  }
  const navigate = (p) => { setPage(p); setError(''); window.scrollTo({top: 0, behavior: 'smooth'}) }
  const running = job && ['queued','running'].includes(job.status)
  const modelCard = <ModelCard settings={settings} setSettings={setSettings} dataset={dataset} job={job} onRun={run} loading={loading}/>
  return <>
    <header className="topbar"><div className="top-inner">
      <button className="brand" onClick={() => navigate('Overview')}><span className="brand-mark"><BrandMark/></span><span>PM2.5 <b>Training lab</b></span></button>
      <nav aria-label="Main navigation">{navigation.map(([label,Icon]) => <button key={label} className={page === label ? 'nav-active' : ''} onClick={() => navigate(label)}><Icon size={16}/>{label}</button>)}</nav>
      <div className="status"><i className={online ? '' : 'offline'}/>{online ? 'API online' : 'API offline'}</div>
    </div></header>
    <main className="container"><p className="help-text"><a href="./">← Open AirRecover</a> · Local experiments only. Location data uses modeled Open-Meteo targets. These scores do not validate the Pune estimator.</p>
      {page === 'Overview' && <>
        <Hero/>
        <div className="workspace-title"><div><div className="section-label"><span/> Workspace</div><h2>Configure your analysis</h2></div></div>
        <div className="workspace-grid">
          <SourceCard onLoad={onLoad} dataset={dataset} loading={loading} disabled={running} onBusy={setLoading}/>
          {modelCard}
        </div>
        {dataset ? <DatasetSummary dataset={dataset}/> : <GettingStarted/>}
      </>}
      {page === 'Model lab' && <><div className="page-heading"><div className="section-label"><span/> Training</div><h1>Model lab</h1><p>Configure model families and evaluate them on your loaded dataset.</p></div>
        <div className="workspace-grid">{modelCard}<section className="card"><CardHeading icon={Database} title="Active dataset" subtitle={dataset ? dataset.name : 'No dataset loaded'}/>{dataset ? <><div className="metrics"><Metric label="Records" value={dataset.summary.count} icon={Database}/><Metric label="Mean PM2.5" value={format(dataset.summary.mean)} unit="µg/m³" icon={Wind}/></div><button className="secondary" onClick={() => navigate('Data explorer')}>Explore data <ArrowRight size={16}/></button></> : <button className="primary" onClick={() => navigate('Overview')}>Choose data <ArrowRight size={16}/></button>}</section></div></>}
      {page === 'Results' && <><div className="page-heading"><div className="section-label"><span/> Evaluation</div><h1>Analysis results</h1><p>Compare model scores and inspect predictions.</p></div><Results result={result} onNavigate={navigate}/></>}
      {page === 'Data explorer' && <><div className="page-heading"><div className="section-label"><span/> Dataset</div><h1>Data explorer</h1><p>Inspect records, correlations, and air quality categories.</p></div><Explorer key={dataset?.id} dataset={dataset} onNavigate={navigate}/></>}
      <Notice>{error}</Notice>
      {running && <div className="job-banner" role="status"><LoaderCircle className="spin" size={19}/><div><strong>Analysis in progress</strong><span>{job.message}</span></div></div>}
    </main>
    <footer><span>PM2.5 Estimator</span><span>Air quality data by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a></span></footer>
  </>
}
