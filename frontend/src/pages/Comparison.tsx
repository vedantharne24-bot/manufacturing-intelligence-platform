import { useState } from 'react'
import { Link } from 'react-router-dom'
import { FileDown } from 'lucide-react'
import { HBars } from '../components/charts'
import { Check, Empty, Load, Notice, Page, Scroll, Section, Tag, useAction } from '../components/ui'
import { Dict, download, dur, money, n, useFetch } from '../lib/api'

export default function Comparison() {
  const q = useFetch<Dict[]>('/estimates'); const act = useAction()
  const [ids, setIds] = useState<number[] | null>(null)
  const use = ids ?? q.data?.slice(0, 2).map(x => x.id) ?? []
  const rows = (q.data ?? []).filter(x => use.includes(x.id))
  const M: [string, (r: Dict) => number, (v: number, r: Dict) => string][] = [['Cost per component', r => r.cost.per_component, (v, r) => money(v, r.currency)], ['Job cost', r => r.cost.total, (v, r) => money(v, r.currency)], ['Time per component', r => r.time.per_component_s, v => dur(v)], ['Batch completion', r => r.time.batch_completion_s, v => dur(v)], ['Labour', r => r.time.labour_s, v => dur(v)], ['Energy per component', r => r.energy.per_component_kwh, v => `${n(v, 4)} kWh`], ['Carbon per batch', r => r.energy.carbon_kg, v => `${n(v)} kg`], ['Material per component', r => r.material_kg, v => `${n(v, 3)} kg`]]
  const feas = rows.filter(x => x.result.feasible)
  return (
    <Page no={4} title="Process Comparison" lead="Set saved estimates side by side. Choose up to five." actions={<button className="btn" disabled={rows.length < 2 || act.busy} onClick={() => act.run(() => download(`/reports/comparison.pdf?ids=${use.join(',')}`, 'process-comparison.pdf'))}><FileDown size={15} />Comparison report</button>}>
      <Load q={q}>{() => q.data!.length < 2 ? <Empty title="Two saved estimates are needed" action={<Link className="btn btn-main" to="/app/estimator">Open the estimator</Link>}>{q.data!.length} saved so far. Estimate the same part with different processes or machines, then compare them here.</Empty> : <div className="grid xl:grid-cols-[270px_1fr] gap-9 items-start">
        <div><h3 className="mb-2">Saved estimates</h3><div className="max-h-[480px] overflow-y-auto pr-2">{q.data!.map(x => <Check key={x.id} label={`${x.name} (${x.result.process_name})`} checked={use.includes(x.id)} onChange={v => setIds(v ? [...use, x.id].slice(-5) : use.filter(i => i !== x.id))} />)}</div></div>
        <div className="min-w-0">{rows.length < 2 ? <Notice>Select at least two estimates.</Notice> : <>
          {new Set(rows.map(x => x.process)).size > 1 && <div className="mb-5"><Notice>Different processes are selected. The comparison is meaningful only if each estimate describes the same part.</Notice></div>}
          <Scroll><table className="tbl"><thead><tr><th>Measure</th>{rows.map(x => <th key={x.id}><Link to={`/app/estimator?estimate=${x.id}`}>{x.name}</Link><span className="block font-normal">{x.result.machine.name}</span></th>)}</tr></thead><tbody>
            <tr><td>Feasible</td>{rows.map(x => <td key={x.id}>{x.result.feasible ? <Tag tone="ok">Yes</Tag> : <Tag tone="bad">No</Tag>}</td>)}</tr><tr><td>Batch</td>{rows.map(x => <td key={x.id} className="num">{n(x.result.job.batch_qty, 0)}</td>)}</tr>
            {M.map(([l, g, f]) => { const best = feas.length ? Math.min(...feas.map(x => g(x.result))) : NaN; return <tr key={l}><td>{l}</td>{rows.map(x => { const v = g(x.result); return <td key={x.id} className={'num ' + (x.result.feasible && v === best ? 'text-ok' : '')}>{f(v, x.result)}{x.result.feasible && v === best && feas.length > 1 && <span className="text-[12px]"> lowest</span>}</td> })}</tr> })}</tbody></table></Scroll>
          <div className="grid lg:grid-cols-3 gap-8 mt-9"><Section title="Cost per component"><HBars label="Cost" rows={rows.map(x => ({ label: x.name, value: x.result.cost.per_component }))} format={v => n(v)} /></Section><Section title="Time per component"><HBars label="Time" rows={rows.map(x => ({ label: x.name, value: x.result.time.per_component_s }))} format={v => dur(v)} /></Section><Section title="Energy per component"><HBars label="Energy" rows={rows.map(x => ({ label: x.name, value: x.result.energy.per_component_kwh }))} format={v => `${n(v, 3)} kWh`} /></Section></div></>}</div>
      </div>}</Load>
    </Page>
  )
}
