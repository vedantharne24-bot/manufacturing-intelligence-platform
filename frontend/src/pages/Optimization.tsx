import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../App'
import { visible } from '../components/JobForm'
import { Cloud } from '../components/charts'
import { Check, Empty, Input, Load, Loader, Notice, Page, Scroll, Section, Select, Tag, useAction } from '../components/ui'
import { api, Dict, dur, money, n, pct, ProcessInfo, sig, useFetch } from '../lib/api'

export default function Optimization() {
  const { can } = useAuth()
  const q = useFetch<Dict[]>('/estimates'), pq = useFetch<ProcessInfo[]>('/processes'); const act = useAction()
  const [id, setId] = useState<number | null>(null); const [obj, setObj] = useState('cost'); const [lim, setLim] = useState<Dict<string>>({}); const [b, setB] = useState<Dict<{ on: boolean; lo: string; hi: string }>>({}); const [r, setR] = useState<Dict | null>(null)
  return (
    <Page no={7} title="Manufacturing Optimization" lead="Searches the physics model, or for a data-driven process its trained models, for a cheaper, faster or lower-energy setting inside your limits. Results are suggestions to verify.">
      <Load q={{ ...q, error: q.error ?? pq.error, data: q.data && pq.data }}>{() => {
        const e = q.data!.find(x => x.id === id) ?? q.data![0]
        if (!e) return <Empty title="No saved estimate" action={<Link className="btn btn-main" to="/app/estimator">Open the estimator</Link>}>Optimisation starts from a saved estimate.</Empty>
        const p = pq.data!.find(x => x.id === e.process)!
        const vars = p.fields.filter(f => f.optimizable && typeof e.request.inputs[f.key] === 'number' && e.request.inputs[f.key] > 0 && visible(p.id, f, e.request.inputs))
        const range = (k: string) => p.fields.find(f => f.key === k)?.soft_range
        // data-driven: nothing is varied until chosen, and the default range stays inside the training data
        const st = (k: string, cur: number) => { const r = range(k); return b[k] ?? { on: !p.data_driven, lo: sig(r ? Math.max(cur * .5, r[0]) : cur * .5), hi: sig(r ? Math.min(cur * 1.5, r[1]) : cur * 1.5) } }
        const go = () => act.run(async () => {
          const variables = Object.fromEntries(vars.filter(f => st(f.key, e.request.inputs[f.key]).on).map(f => { const s = st(f.key, e.request.inputs[f.key]); return [f.key, [Number(s.lo), Number(s.hi)]] }))
          if (!Object.keys(variables).length) throw new Error('Choose at least one parameter to vary.')
          setR({ id: e.id, ...await api.post('/optimize', { estimate: e.request, objective: obj, variables, max_roughness_um: lim.ra ? Number(lim.ra) : null, min_tool_life_min: lim.tl ? Number(lim.tl) : null, heat_input_range: lim.hl && lim.hh ? [Number(lim.hl), Number(lim.hh)] : null }) })
        })
        return <div className="grid xl:grid-cols-[400px_1fr] gap-10 items-start">
          <div className="grid gap-4">
            <Select label="Estimate" value={e.id} onChange={x => { setId(+x.target.value); setB({}); setR(null); setLim({}) }} options={q.data!.map(x => ({ value: x.id, label: `${x.name} (${x.result.process_name})` }))} />
            <p className="text-[13px] text-mute">{p.optimize_note}</p>
            {p.data_driven && vars.length > 0 && <Notice tone="amber">Tick only the settings you can change on the machine, such as speeds and feeds. Part dimensions, material and wear describe the job, not the setting. The search never leaves the range each model was trained on.</Notice>}
            {vars.length === 0 ? <Notice>This process has no parameter that can be varied safely without a quality model.</Notice> : <>
              <Select label="Minimise" value={obj} onChange={x => setObj(x.target.value)} options={[{ value: 'cost', label: 'Cost per component' }, { value: 'time', label: 'Time per component' }, { value: 'energy', label: 'Energy per component' }]} />
              <fieldset className="grid gap-3"><legend className="font-head text-[15px] mb-1">Search range</legend>{vars.map(f => { const cur = e.request.inputs[f.key], s = st(f.key, cur), up = (x: any) => setB({ ...b, [f.key]: { ...s, ...x } }); return <div key={f.key} className="border-t pt-2"><Check label={`${f.label}, now ${sig(cur)} ${f.unit}`} checked={s.on} onChange={on => up({ on })} />{s.on && <div className="grid grid-cols-2 gap-3 mt-1"><Input label="From" type="number" step="any" value={s.lo} onChange={x => up({ lo: x.target.value })} /><Input label="To" type="number" step="any" value={s.hi} onChange={x => up({ hi: x.target.value })} /></div>}{s.on && f.soft_range && <p className="text-[12px] text-mute mt-1">Trained on {sig(f.soft_range[0])} to {sig(f.soft_range[1])}; the search is kept inside that.</p>}</div> })}</fieldset>
              {p.id === 'conventional_turning' && <Input label="Maximum ideal roughness Ra (optional)" unit="um" type="number" step="any" help="Default: no rougher than now." value={lim.ra ?? ''} onChange={x => setLim({ ...lim, ra: x.target.value })} />}
              {['cnc_machining', 'conventional_turning', 'milling', 'drilling'].includes(p.id) && <Input label="Minimum tool life (optional)" unit="min" type="number" step="any" help="Default: 15 min, or the current life if shorter." value={lim.tl ?? ''} onChange={x => setLim({ ...lim, tl: x.target.value })} />}
              {p.id === 'welding' && <div className="grid grid-cols-2 gap-3"><Input label="Heat input from" unit="kJ/mm" type="number" step="any" value={lim.hl ?? ''} onChange={x => setLim({ ...lim, hl: x.target.value })} /><Input label="to" unit="kJ/mm" type="number" step="any" value={lim.hh ?? ''} onChange={x => setLim({ ...lim, hh: x.target.value })} /></div>}
              <button className="btn btn-main justify-self-start" disabled={act.busy || !can('engineer')} onClick={go}>{act.busy ? 'Searching' : 'Find a better setting'}</button>{!can('engineer') && <p className="text-[12px] text-mute">Needs the engineer role.</p>}</>}
          </div>
          <div className="min-w-0">{act.busy ? <Loader label="Evaluating settings" /> : !r || r.id !== e.id ? <div className="graph border border-dashed rounded p-8 text-mute">The current and suggested settings, the limits that were kept and every feasible point evaluated will appear here.</div> : <>
            <Notice tone={r.feasible ? (r.improved ? 'ok' : 'cyan') : 'bad'}><b>Model-based recommendation.</b> {r.disclaimer.replace(/^Model-based recommendation, /, 'It is ')} {r.notes.join(' ')}</Notice>
            <Section title="Outcome per component" className="mt-6"><Scroll><table className="tbl"><thead><tr><th /><th>Current</th><th>Suggested</th><th>Change</th></tr></thead><tbody>{([['Cost', 'cost', (v: number) => money(v, r.currency)], ['Time', 'time', dur], ['Energy', 'energy', (v: number) => `${n(v, 4)} kWh`], ['Output per hour', 'output_per_h', (v: number) => n(v, 2)], ['Carbon per batch', 'carbon', (v: number) => `${n(v)} kg`]] as [string, string, (v: number) => string][]).map(([l, k, f]) => <tr key={k}><td>{l}</td><td className="num">{f(r.current[k])}</td><td className="num">{f(r.suggested[k])}</td><td className="num">{pct(r.change_pct[k])}</td></tr>)}</tbody></table></Scroll></Section>
            <Section title="Parameters"><Scroll><table className="tbl"><thead><tr><th>Parameter</th><th>Current</th><th>Suggested</th><th>Searched</th></tr></thead><tbody>{r.variables.map((v: Dict) => <tr key={v.key}><td>{v.label}</td><td className="num">{sig(v.current)} {v.unit}</td><td className="num text-amber">{sig(v.suggested)} {v.unit}</td><td className="num text-mute">{sig(v.low)} to {sig(v.high)}</td></tr>)}</tbody></table></Scroll></Section>
            <Section title="Limits"><Scroll><table className="tbl"><tbody>{r.constraints.map((c: Dict) => <tr key={c.name}><td>{c.name}</td><td>{c.limit}</td><td className="num">{c.value === null ? '' : sig(c.value)}</td><td>{c.satisfied ? <Tag tone="ok">Kept</Tag> : <Tag tone="bad">Broken</Tag>}</td></tr>)}</tbody></table></Scroll></Section>
            {r.cloud.length > 1 && <Section title="Time against cost" note={`${r.evaluations.toLocaleString()} settings evaluated; a sample of the feasible ones is drawn.`}><Cloud sets={[{ label: 'Feasible settings', points: r.cloud.map((c: Dict) => ({ x: c.time, y: c.cost })) }, { label: 'Current', big: true, points: [{ x: r.current.time, y: r.current.cost }] }, { label: 'Suggested', big: true, points: [{ x: r.suggested.time, y: r.suggested.cost }] }]} xLabel="Time per component (s)" yLabel={`Cost (${r.currency})`} /></Section>}
            <Section title="Uncertainty"><p className="max-w-[85ch] text-[13px]">{r.uncertainty}</p>{r.ml.map((m: Dict) => <p key={m.model_id} className="text-[13px] mt-2">{m.target} at the suggested setting: <span className="num">{sig(m.prediction)} {m.unit}</span> (90 % interval {sig(m.low)} to {sig(m.high)}){!m.in_domain && <Tag tone="bad">Outside training data</Tag>}</p>)}</Section></>}</div>
        </div>
      }}</Load>
    </Page>
  )
}
