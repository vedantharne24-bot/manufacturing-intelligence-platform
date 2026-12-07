import { useState } from 'react'
import { Dict, dur, money, n, pct, sig } from '../lib/api'
import { HBars, Lines } from './charts'
import { Figures, ModelStatus, Notice, Scroll, Section, Tabs, Tag } from './ui'

const TIME: [string, string][] = [['setup_s', 'Setup'], ['changeover_s', 'Changeover'], ['loading_s', 'Loading'], ['processing_s', 'Processing'], ['unloading_s', 'Unloading'], ['tool_change_s', 'Tool change'], ['inspection_s', 'Inspection']]

/** What the last edit did, so an unchanged figure is explained rather than looking broken. */
export function ChangeLine({ prev, r, what }: { prev: Dict; r: Dict; what: string }) {
  const d = [['time per component', r.time.per_component_s - prev.time.per_component_s, (v: number) => `${n(v, 2)} s`], ['cost', r.cost.per_component - prev.cost.per_component, (v: number) => money(v, r.currency)], ['energy', r.energy.per_component_kwh - prev.energy.per_component_kwh, (v: number) => `${n(v, 5)} kWh`]] as [string, number, (v: number) => string][]
  const moved = d.filter(x => Math.abs(x[1]) > 1e-6), still = d.filter(x => Math.abs(x[1]) <= 1e-6).map(x => x[0])
  return <p role="status" className="text-[13px] border-l-2 border-cyan pl-3 my-3"><b>{what}</b> {moved.length ? <>changed {moved.map(([l, v, f], i) => <span key={l}>{i > 0 && ', '}{l} by <span className="num">{v > 0 ? '+' : ''}{f(v)}</span></span>)}.</> : 'changed none of the figures; it is used for checks or a quality value.'}{moved.length > 0 && still.length > 0 && <> In this process it does not affect {still.join(' or ')}.</>}</p>
}

export default function Result({ r, curve, sens, machines }: { r: Dict; curve?: Dict[] | null; sens?: Dict[] | null; machines?: Dict[] | null }) {
  const [tab, setTab] = useState<'cost' | 'time' | 'energy' | 'model' | 'whatif' | 'method'>('cost')
  const { cost: c, time: t, energy: e, currency: cur } = r
  const bad = r.checks.filter((x: Dict) => x.level === 'violation'), warn = r.checks.filter((x: Dict) => x.level !== 'violation')
  return (
    <div>
      {bad.length > 0 && <div className="mb-4"><Notice tone="bad"><b>Not feasible as entered.</b><ul>{bad.map((x: Dict) => <li key={x.message}>{x.message}</li>)}</ul></Notice></div>}
      {warn.length > 0 && <div className="mb-4"><Notice tone="amber"><ul>{warn.map((x: Dict) => <li key={x.message}>{x.message}</li>)}</ul></Notice></div>}
      <Figures items={[
        { label: 'Cost per component', value: money(c.per_component, cur), sub: `${money(c.total, cur)} for ${n(r.job.batch_qty, 0)}`, accent: true }, { label: 'Time per component', value: dur(t.per_component_s), sub: `${dur(r.process_seconds)} processing` },
        { label: 'Batch completion', value: dur(t.batch_completion_s), sub: `${n(t.throughput_per_h, 1)} per hour` }, { label: 'Labour', value: dur(t.labour_s) }, { label: 'Electricity', value: `${n(e.batch_kwh)} kWh`, sub: e.is_measured ? 'measured input' : 'estimated' }, { label: 'Selling price', value: money(c.selling_price, cur), sub: `${c.profit_pct} % margin` }]} />
      <div className="mt-6"><Tabs label="Result" value={tab} onChange={setTab} tabs={[{ id: 'cost', label: 'Cost' }, { id: 'time', label: 'Time' }, { id: 'energy', label: 'Electricity' }, { id: 'model', label: 'Model cross-check' }, { id: 'whatif', label: 'What if' }, { id: 'method', label: 'Method' }]} /></div>
      {tab === 'cost' && <>
        <HBars label="Cost breakdown" rows={c.breakdown.filter((x: Dict) => Math.abs(x.amount) > 1e-9).map((x: Dict) => ({ label: x.label, value: x.amount, note: `${n(Math.abs(x.share) < .0005 ? 0 : x.share * 100, 1)} %` }))} format={v => n(v)} />
        <p className="text-[12px] text-mute mt-3">{cur} for the batch. Per start including rejects: {money(c.per_operation, cur)}. Batch selling price: {money(c.batch_price, cur)}.{c.recovery_value > 0 && ` Scrap recovery of ${money(c.recovery_value, cur)} is credited against scrap.`}</p>
        {c.notes.map((x: string) => <p key={x} className="text-[12px] text-mute">{x}</p>)}
        {machines && machines.length > 1 && <Section title="Other machines" className="mt-7 mb-0"><Scroll><table className="tbl"><thead><tr><th>Machine</th><th>Cost each</th><th>Time each</th><th>kWh each</th><th>Feasible</th></tr></thead><tbody>{machines.map(m => <tr key={m.machine_id}><td>{m.machine}</td><td className="num">{money(m.per_component, cur)}</td><td className="num">{dur(m.per_component_s)}</td><td className="num">{n(m.kwh, 3)}</td><td>{m.feasible ? <Tag tone="ok">Yes</Tag> : <span className="text-bad">{m.issues[0]}</span>}</td></tr>)}</tbody></table></Scroll></Section>}
      </>}
      {tab === 'time' && <>
        <h3 className="mb-2">Per component</h3><HBars label="Process steps" rows={r.steps.map((s: Dict) => ({ label: s.name, value: s.seconds }))} format={v => dur(v)} />
        <h3 className="mt-6 mb-2">Batch</h3><HBars label="Batch time" rows={TIME.map(([k, l]) => ({ label: l, value: t[k] }))} format={v => dur(v)} />
        <dl className="grid sm:grid-cols-3 gap-4 mt-5 text-[13px]">{([['Machine occupancy', dur(t.machine_occupancy_s)], ['Machine idle inside it', dur(t.idle_machine_s)], ['Operator labour', dur(t.labour_s)], ['Parallel work', dur(t.parallel_s)], ['Parts started / rejected', `${t.starts} / ${t.scrapped}`], ['Tool changes', String(t.tool_changes)]] as const).map(([a, b]) => <div key={a}><dt className="text-mute text-[12px]">{a}</dt><dd className="num">{b}</dd></div>)}</dl>
      </>}
      {tab === 'energy' && <>
        <Notice tone={e.is_measured ? 'ok' : 'cyan'}>{e.basis_label}</Notice>
        <div className="mt-4"><HBars label="Energy split" rows={[{ label: 'While processing', value: e.active_kwh }, { label: 'While idle', value: e.idle_kwh }]} format={v => `${n(v, 3)} kWh`} /></div>
        <dl className="grid sm:grid-cols-3 gap-4 mt-5 text-[13px]">{([['Active power', `${n(e.active_power_kw)} kW`], ['Idle power', `${n(e.idle_power_kw)} kW`], ['Per component', `${n(e.per_component_kwh, 4)} kWh`], ['Cost', money(e.cost, cur)], ['Carbon', `${n(e.carbon_kg)} kg CO2e`], ['Load factor', e.load_factor_actual === null ? '–' : `${n(e.load_factor_actual * 100, 0)} %`]] as const).map(([a, b]) => <div key={a}><dt className="text-mute text-[12px]">{a}</dt><dd className="num">{b}</dd></div>)}</dl>
      </>}
      {tab === 'model' && (r.ml.length === 0 ? <Notice>No trained model applies when quoting this process, either because no suitable open dataset was found or because its models need live machine signals. The figures above are engineering calculations.</Notice> :
        <div className="grid gap-5">{r.ml.map((m: Dict) => m.error ? <Notice key={m.model_id} tone="amber">{m.target}: {m.error}</Notice> : (
          <article key={m.model_id} className="border-l-2 border-cyan pl-4"><div className="flex flex-wrap gap-2 items-center"><h3>{m.target}</h3><ModelStatus s={m.status} />{!m.in_domain && <Tag tone="bad">Outside training data</Tag>}</div>
            <p className="num text-[20px] mt-1">{sig(m.prediction)} {m.unit} <span className="text-[13px] text-mute">90 % interval {sig(m.low)} to {sig(m.high)}</span></p>
            <p className="text-[12px] text-mute">{m.algorithm}, version {m.version}, test R² {n(m.test_r2, 3)}. {m.note}</p>
            {m.out_of_domain.map((o: Dict) => <p key={o.feature} className="text-[13px] text-bad">{o.label}: {typeof o.value === 'number' ? sig(o.value) : String(o.value)} {o.allowed ? `is not in: ${o.allowed.join(', ')}` : `is outside ${sig(o.min)} to ${sig(o.max)}`}.</p>)}
          </article>))}<p className="text-[12px] text-mute">{r.data_driven ? "This is a data-driven process: the processing-time model above sets the time, and so the cost. The other models are shown for information." : "Model values do not feed the cost. They are shown so you can compare them with the physics result."}</p></div>)}
      {tab === 'whatif' && <>
        {curve && <><h3 className="mb-1">Unit cost against batch quantity</h3><Lines data={curve} x="quantity" logX series={[{ key: 'per_component', label: 'Cost per component' }]} xLabel="Batch quantity (log scale)" yLabel={cur} format={v => money(v, cur)} /></>}
        {sens && <><h3 className="mt-6 mb-2">Effect of a 10 % change in one input</h3><Scroll><table className="tbl"><thead><tr><th>Change</th><th>Time</th><th>Cost</th><th>Energy</th><th /></tr></thead><tbody>{[...sens].sort((a, b) => Math.abs(b.cost_pct) - Math.abs(a.cost_pct)).slice(0, 14).map(s => <tr key={s.key + s.direction}><td>{s.direction === 'increase' ? 'Raise' : 'Lower'} {s.label} to <span className="num">{sig(s.to)} {s.unit}</span></td><td className="num">{pct(s.time_pct)}</td><td className="num">{pct(s.cost_pct)}</td><td className="num">{pct(s.energy_pct)}</td><td>{!s.feasible && <Tag tone="bad">Not feasible</Tag>}</td></tr>)}</tbody></table></Scroll></>}
      </>}
      {tab === 'method' && <><Scroll><table className="tbl"><thead><tr><th>Quantity</th><th>Value</th><th>Formula</th></tr></thead><tbody>{r.metrics.map((m: Dict) => <tr key={m.label}><td>{m.label}</td><td className="num">{sig(m.value)} {m.unit}</td><td className="num text-mute">{m.formula}</td></tr>)}{r.steps.map((s: Dict) => <tr key={s.name}><td>{s.name}</td><td className="num">{sig(s.seconds)} s</td><td className="num text-mute">{s.formula}</td></tr>)}</tbody></table></Scroll>
        <h3 className="mt-5 mb-1">Assumptions</h3><ul className="list-disc pl-5 text-[13px]">{r.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul>{r.references.length > 0 && <p className="text-[12px] text-mute mt-3">References: {r.references.join('; ')}</p>}</>}
    </div>
  )
}
