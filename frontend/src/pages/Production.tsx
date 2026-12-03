import { FormEvent, useState } from 'react'
import { FileDown, Pencil, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../App'
import { fitMachines, fitMaterials, num } from '../components/JobForm'
import { Confirm, Empty, Input, Load, Modal, Notice, Page, Scroll, Select, Tag, useAction } from '../components/ui'
import { api, Dict, download, dur, money, n, ProcessInfo, useFetch } from '../lib/api'

const ST: Dict<{ l: string; t: 'mute' | 'amber' | 'ok' | 'bad' }> = { planned: { l: 'Planned', t: 'mute' }, in_progress: { l: 'In progress', t: 'amber' }, completed: { l: 'Completed', t: 'ok' }, cancelled: { l: 'Cancelled', t: 'bad' } }

export default function Production() {
  const { can } = useAuth(); const act = useAction()
  const [f, setF] = useState({ q: '', status: '', process: '', sort: 'created_at', desc: 'true' })
  const q = useFetch<Dict[]>('/orders?' + new URLSearchParams(f)), pq = useFetch<ProcessInfo[]>('/processes'), mq = useFetch<any[]>('/materials'), cq = useFetch<any[]>('/machines'), eq = useFetch<Dict[]>('/estimates'), sq = useFetch<Dict>('/settings')
  const [edit, setEdit] = useState<Dict | null>(null); const [del, setDel] = useState<Dict | null>(null)
  const S = (k: keyof typeof f) => (e: any) => setF({ ...f, [k]: e.target.value })
  const filtered = !!(f.q || f.status || f.process)
  return (
    <Page no={8} title="Production Management" lead="Orders, their status, and what they really took." actions={<><button className="btn" disabled={act.busy} onClick={() => act.run(() => download('/reports/orders.csv', 'production-records.csv'))}><FileDown size={15} />Export CSV</button><button className="btn btn-main" disabled={!can('engineer') || !pq.data} onClick={() => setEdit({ process: pq.data![0].id, title: '', quantity: 100 })}><Plus size={15} />New order</button></>}>
      <div className="grid grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr_1fr] gap-3 mb-5">
        <Input label="Search" placeholder="Title or order number" value={f.q} onChange={S('q')} /><Select label="Status" value={f.status} onChange={S('status')} options={[{ value: '', label: 'All' }, ...Object.entries(ST).map(([value, x]) => ({ value, label: x.l }))]} /><Select label="Process" value={f.process} onChange={S('process')} options={[{ value: '', label: 'All' }, ...(pq.data ?? []).map(p => ({ value: p.id, label: p.name }))]} /><Select label="Sort by" value={f.sort} onChange={S('sort')} options={[['created_at', 'Created'], ['due_date', 'Due date'], ['quantity', 'Quantity'], ['est_cost', 'Estimated cost'], ['title', 'Title'], ['status', 'Status']].map(([value, label]) => ({ value, label }))} /><Select label="Order" value={f.desc} onChange={S('desc')} options={[{ value: 'true', label: 'Descending' }, { value: 'false', label: 'Ascending' }]} /></div>
      <Load q={{ ...q, error: q.error ?? pq.error, data: q.data && pq.data && sq.data && cq.data && mq.data && eq.data }}>{() => q.data!.length === 0 ? <Empty title={filtered ? 'No order matches' : 'No orders yet'} action={filtered ? <button className="btn" onClick={() => setF({ ...f, q: '', status: '', process: '' })}>Clear filters</button> : undefined}>{filtered ? 'Change or clear the filters.' : 'Create an order and link a saved estimate to plan its time, cost and energy.'}</Empty> :
        <Scroll><table className="tbl"><thead><tr><th>Order</th><th>Process</th><th>Machine</th><th>Qty</th><th>Due</th><th>Status</th><th>Time est / act</th><th>Cost est / act</th><th>kWh est / act</th><th /></tr></thead><tbody>{q.data!.map(o => <tr key={o.id}><td><span className="num text-[12px] text-mute block">{o.order_no}</span>{o.title}</td><td>{pq.data!.find(p => p.id === o.process)?.name}</td><td>{cq.data!.find(m => m.id === o.machine_id)?.name ?? '–'}</td><td className="num">{n(o.quantity, 0)}</td><td className={'num ' + (o.due_date && o.due_date < new Date().toISOString().slice(0, 10) && !['completed', 'cancelled'].includes(o.status) ? 'text-bad' : '')}>{o.due_date ?? '–'}</td><td><Tag tone={ST[o.status].t}>{ST[o.status].l}</Tag></td><td className="num">{dur(o.est_time_s)}<br />{dur(o.act_time_s)}</td><td className="num">{o.est_cost === null ? '–' : money(o.est_cost, sq.data!.currency)}<br />{o.act_cost === null ? '–' : money(o.act_cost, sq.data!.currency)}</td><td className="num">{n(o.est_kwh, 1)}<br />{n(o.act_kwh, 1)}</td><td><div className="flex gap-1"><button className="btn btn-sm" disabled={!can('engineer')} aria-label={`Edit ${o.title}`} onClick={() => setEdit(o)}><Pencil size={13} /></button><button className="btn btn-sm btn-bad" disabled={!can('engineer')} aria-label={`Delete ${o.title}`} onClick={() => setDel(o)}><Trash2 size={13} /></button></div></td></tr>)}</tbody></table></Scroll>}</Load>
      {edit && pq.data && mq.data && cq.data && eq.data && <OrderModal o={edit} processes={pq.data} materials={mq.data} machines={cq.data} estimates={eq.data} currency={sq.data?.currency ?? ''} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); q.reload() }} />}
      {del && <Confirm title="Delete order" text={`Delete ${del.order_no}, ${del.title}? Its history and recorded actuals are removed for good.`} action="Delete order" onNo={() => setDel(null)} onYes={() => act.run(async () => { await api.del(`/orders/${del.id}`); setDel(null); q.reload() }, 'Order deleted')} />}
    </Page>
  )
}

function OrderModal({ o, processes, materials, machines, estimates, currency, onClose, onSaved }: { o: Dict; processes: ProcessInfo[]; materials: any[]; machines: any[]; estimates: Dict[]; currency: string; onClose: () => void; onSaved: () => void }) {
  const [v, setV] = useState<Dict>({ notes: '', material_id: null, machine_id: null, estimate_id: null, status: 'planned', act_time_s: null, act_cost: null, act_kwh: null, ...o, due_date: o.due_date ?? '' })
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false)
  const set = (k: string, x: any) => setV({ ...v, [k]: x })
  const p = processes.find(x => x.id === v.process)!
  async function save(e: FormEvent) {
    e.preventDefault(); setErr(null)
    if (!v.title.trim()) return setErr('Give the order a title.')
    if (!Number.isInteger(v.quantity) || v.quantity < 1) return setErr('Quantity must be a whole number of at least 1.')
    setBusy(true)
    const base = { title: v.title, quantity: v.quantity, material_id: v.material_id, machine_id: v.machine_id, estimate_id: v.estimate_id, due_date: v.due_date || null, notes: v.notes }
    try { o.id ? await api.patch(`/orders/${o.id}`, { ...base, status: v.status, act_time_s: v.act_time_s, act_cost: v.act_cost, act_kwh: v.act_kwh }) : await api.post('/orders', { ...base, process: v.process }); onSaved() }
    catch (x: any) { setErr(x.message) } finally { setBusy(false) }
  }
  const opt = (none: string, l: any[]) => [{ value: '', label: none }, ...l.map(x => ({ value: x.id, label: x.name }))]
  return <Modal wide title={o.id ? `Order ${o.order_no}` : 'New order'} onClose={onClose}><form onSubmit={save} className="grid sm:grid-cols-2 gap-4">
    <Input label="Title" value={v.title} maxLength={160} onChange={e => set('title', e.target.value)} /><Select label="Process" value={v.process} disabled={!!o.id} onChange={e => setV({ ...v, process: e.target.value, machine_id: null, material_id: null, estimate_id: null })} options={processes.map(x => ({ value: x.id, label: x.name }))} />
    <Input label="Quantity" type="number" unit="pcs" value={v.quantity ?? ''} onChange={e => set('quantity', num(e.target.value))} /><Input label="Due date (optional)" type="date" value={v.due_date} onChange={e => set('due_date', e.target.value)} />
    <Select label="Estimate" value={v.estimate_id ?? ''} onChange={e => set('estimate_id', num(e.target.value))} options={opt('Not linked', estimates.filter(x => x.process === v.process))} /><Select label="Machine" value={v.machine_id ?? ''} onChange={e => set('machine_id', num(e.target.value))} options={opt('From the estimate', fitMachines(p, machines))} />
    <Select label="Material" value={v.material_id ?? ''} onChange={e => set('material_id', num(e.target.value))} options={opt('From the estimate', fitMaterials(p, materials))} />{o.id && <Select label="Status" value={v.status} onChange={e => set('status', e.target.value)} options={Object.entries(ST).map(([value, x]) => ({ value, label: x.l }))} />}
    {o.id && <fieldset className="sm:col-span-2 grid sm:grid-cols-3 gap-4"><legend className="font-head text-[15px] mb-2">Recorded actuals</legend><Input label="Machine time" unit="h" type="number" step="any" min="0" value={v.act_time_s === null ? '' : +(v.act_time_s / 3600).toFixed(4)} onChange={e => set('act_time_s', e.target.value === '' ? null : Number(e.target.value) * 3600)} /><Input label="Cost" unit={currency} type="number" step="any" min="0" value={v.act_cost ?? ''} onChange={e => set('act_cost', num(e.target.value))} /><Input label="Electricity" unit="kWh" type="number" step="any" min="0" value={v.act_kwh ?? ''} onChange={e => set('act_kwh', num(e.target.value))} /></fieldset>}
    <div className="sm:col-span-2"><label className="lab" htmlFor="notes">Notes</label><textarea id="notes" className="inp" rows={2} value={v.notes} onChange={e => set('notes', e.target.value)} /></div>
    {!!o.history?.length && <details className="sm:col-span-2"><summary className="cursor-pointer">History ({o.history.length})</summary><ul className="text-[13px] mt-2 max-h-[160px] overflow-y-auto">{[...o.history].reverse().map((h: Dict, i: number) => <li key={i} className="py-1 border-b"><span className="num text-[12px] text-mute">{new Date(h.at).toLocaleString()}</span> {h.by}: {h.text}</li>)}</ul></details>}
    {err && <div className="sm:col-span-2"><Notice tone="bad">{err}</Notice></div>}<div className="sm:col-span-2 flex justify-end gap-2"><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn btn-main" disabled={busy}>{o.id ? 'Save order' : 'Create order'}</button></div>
  </form></Modal>
}
