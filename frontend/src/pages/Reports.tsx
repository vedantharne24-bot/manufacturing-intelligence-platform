import { useState } from 'react'
import { Link } from 'react-router-dom'
import { FileDown, Trash2 } from 'lucide-react'
import { useAuth } from '../App'
import { Confirm, Empty, Load, Page, Scroll, Section, Select, Tag, useAction } from '../components/ui'
import { api, Dict, download, money, useFetch, when } from '../lib/api'

export default function Reports() {
  const { can } = useAuth(); const eq = useFetch<Dict[]>('/estimates'), mq = useFetch<Dict[]>('/models'), oq = useFetch<Dict[]>('/orders'); const act = useAction()
  const [model, setModel] = useState(''); const [del, setDel] = useState<Dict | null>(null)
  const get = (p: string, name: string) => act.run(() => download(p, name), `${name} downloaded`)
  return (
    <Page no={12} title="Reports" lead="Every report is built from stored records and model cards at the moment you download it.">
      <Load q={{ ...eq, error: eq.error ?? mq.error ?? oq.error, data: eq.data && mq.data && oq.data }}>{() => <>
        <Section title="Estimates">{eq.data!.length === 0 ? <Empty title="No saved estimate" action={<Link className="btn btn-main" to="/app/estimator">Open the estimator</Link>}>Save an estimate to get a PDF report and an Excel costing sheet.</Empty> : <Scroll><table className="tbl"><thead><tr><th>Estimate</th><th>Process</th><th>Cost each</th><th>Feasible</th><th>Saved</th><th>Download</th><th /></tr></thead><tbody>{eq.data!.map(e => <tr key={e.id}><td><Link to={`/app/estimator?estimate=${e.id}`}>{e.name}</Link></td><td>{e.result.process_name}</td><td className="num">{money(e.result.cost.per_component, e.result.currency)}</td><td>{e.result.feasible ? <Tag tone="ok">Yes</Tag> : <Tag tone="bad">No</Tag>}</td><td>{when(e.created_at)}</td><td><div className="flex gap-1"><button className="btn btn-sm" disabled={act.busy} onClick={() => get(`/reports/estimate/${e.id}.pdf`, `estimate-${e.id}.pdf`)}><FileDown size={13} />PDF</button><button className="btn btn-sm" disabled={act.busy} onClick={() => get(`/reports/estimate/${e.id}.xlsx`, `costing-${e.id}.xlsx`)}><FileDown size={13} />Excel</button></div></td><td><button className="btn btn-sm btn-bad" aria-label={`Delete ${e.name}`} disabled={!can('engineer')} onClick={() => setDel(e)}><Trash2 size={13} /></button></td></tr>)}</tbody></table></Scroll>}</Section>
        <dl className="border-t max-w-[900px]">{([
          ['Production records', `${oq.data!.length} orders, CSV`, <button className="btn" disabled={act.busy || !oq.data!.length} onClick={() => get('/reports/orders.csv', 'production-records.csv')}><FileDown size={15} />CSV</button>],
          ['Energy report', `${eq.data!.length} estimates and ${oq.data!.length} orders, Excel`, <button className="btn" disabled={act.busy || !(eq.data!.length + oq.data!.length)} onClick={() => get('/reports/energy.xlsx', 'energy-report.xlsx')}><FileDown size={15} />Excel</button>],
          ['Process comparison', 'Choose the estimates on the comparison page', <Link className="btn" to="/app/comparison">Open comparison</Link>],
          ['Model evaluation', <div className="max-w-[340px]"><Select label="Model" value={model || mq.data![0]?.id} onChange={e => setModel(e.target.value)} options={mq.data!.map(m => ({ value: m.id, label: `${m.target_label} (${m.process.replace(/_/g, ' ')})` }))} /></div>, <button className="btn" disabled={act.busy || !mq.data!.length} onClick={() => { const i = model || mq.data![0].id; get(`/reports/model/${i}.pdf`, `model-${i}.pdf`) }}><FileDown size={15} />PDF</button>],
        ] as [string, any, any][]).map(([t, s, b]) => <div key={t} className="grid sm:grid-cols-[200px_1fr_auto] gap-4 items-center border-b py-4"><dt className="font-head">{t}</dt><dd className="text-mute">{s}</dd><dd>{b}</dd></div>)}</dl>
      </>}</Load>
      {del && <Confirm title="Delete estimate" text={`Delete ${del.name}? Orders linked to it keep their planned figures.`} action="Delete estimate" onNo={() => setDel(null)} onYes={() => act.run(async () => { await api.del(`/estimates/${del.id}`); setDel(null); eq.reload() }, 'Estimate deleted')} />}
    </Page>
  )
}
