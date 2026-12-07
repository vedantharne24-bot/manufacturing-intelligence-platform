import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Load, ModelStatus, Page, Scroll, Tag } from '../components/ui'
import { n, ProcessInfo, useFetch } from '../lib/api'
import ProcessAnim, { ANIMATED } from '../process/ProcessAnim'

export default function Processes() {
  const q = useFetch<ProcessInfo[]>('/processes')
  const [sel, setSel] = useState('cnc_machining')
  return (
    <Page no={2} title="Manufacturing Processes" lead="What each process needs, how its time is calculated and what data stands behind it.">
      <Load q={q}>{() => {
        const p = q.data!.find(x => x.id === sel) ?? q.data![0]
        const fam = [...new Set(q.data!.map(x => x.family))]
        return <div className="grid xl:grid-cols-[250px_1fr] gap-9 items-start">
          <nav aria-label="Processes" className="grid sm:grid-cols-2 xl:grid-cols-1 gap-x-6 gap-y-3">{fam.map(f => <div key={f}><div className="text-[12px] text-mute pb-1 border-b">{f}</div>{q.data!.filter(x => x.family === f).map(x => <button key={x.id} aria-current={x.id === p.id} onClick={() => setSel(x.id)} className={`flex justify-between w-full text-left py-1.5 px-2 border-l-[3px] transition-colors ${x.id === p.id ? 'border-amber bg-raised' : 'border-transparent text-mute hover:text-ink hover:bg-raised/60'}`}>{x.name}</button>)}</div>)}</nav>
          <div className="min-w-0">
            <div className="graph border rounded grid lg:grid-cols-[1.4fr_1fr] items-center">{ANIMATED.includes(p.id) ? <ProcessAnim key={p.id} id={p.id} className="w-full p-4" /> : <div className="p-8 text-mute text-center">Data-driven process: estimates come from models trained on uploaded data.</div>}<div className="p-6 lg:border-l h-full bg-panel"><h2 className="text-[22px]">{p.name}</h2><p className="text-mute mt-1 mb-4">{p.summary}</p><p className="text-[13px]">Materials: {p.material_classes.map(c => c.replace(/_/g, ' ')).join(', ')}</p><p className="text-[13px] mt-2">Optimiser: {p.optimize_note}</p>{p.references.length > 0 && <p className="text-[13px] mt-2 text-mute">{p.references.join('; ')}</p>}<Link className="btn btn-main mt-5" to={`/app/estimator?process=${p.id}`}>Estimate this process</Link></div></div>
            <h2 className="mt-8 mb-2">Data and models</h2>
            {p.models.length ? <Scroll><table className="tbl"><thead><tr><th>Target</th><th>Algorithm</th><th>Test R²</th><th>Status</th><th>Role</th></tr></thead><tbody>{p.models.map(m => <tr key={m.id}><td><Link to={`/app/models/${m.id}`}>{m.target}</Link></td><td>{m.algorithm}</td><td className="num">{n(m.test_r2, 3)}</td><td><ModelStatus s={m.status} /></td><td>{m.planning ? 'Cross-checks estimates' : 'Exploration only'}</td></tr>)}</tbody></table></Scroll> : <p className="max-w-[85ch]"><Tag tone="amber">Insufficient data</Tag> <span className="ml-2">{p.search_note} Estimates use engineering calculations only.</span></p>}
            <h2 className="mt-8 mb-2">Parameters</h2>
            <Scroll><table className="tbl"><thead><tr><th>Parameter</th><th>Group</th><th>Unit</th><th>Accepted range</th><th>Default</th></tr></thead><tbody>{p.fields.map(f => <tr key={f.key}><td>{f.label}{f.optional && <span className="text-mute"> (optional)</span>}</td><td className="text-mute">{f.group}</td><td className="num">{f.unit || '–'}</td><td className="num">{f.type === 'select' ? f.options.map(o => o.label).join(', ') : `${f.exclusive_min ? '> ' : ''}${f.min ?? '–'} to ${f.max ?? '–'}`}</td><td className="num">{f.default ?? '–'}</td></tr>)}</tbody></table></Scroll>
          </div></div>
      }}</Load>
    </Page>
  )
}
