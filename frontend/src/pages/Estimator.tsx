import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Save, Upload } from 'lucide-react'
import { useAuth } from '../App'
import CadPanel from '../components/CadPanel'
import JobForm, { Job, localErrors, newJob } from '../components/JobForm'
import Result, { ChangeLine } from '../components/Result'
import { Input, Load, Loader, Modal, Notice, Page, Select, Tag, useAction } from '../components/ui'
import { api, ApiError, Dict, ProcessInfo, useFetch } from '../lib/api'
import ProcessAnim, { ANIMATED } from '../process/ProcessAnim'

export default function Estimator() {
  const { can } = useAuth()
  const [sp, setSp] = useSearchParams()
  const pq = useFetch<ProcessInfo[]>('/processes'), mq = useFetch<any[]>('/materials'), cq = useFetch<any[]>('/machines'), sq = useFetch<Dict>('/settings')
  const [job, setJob] = useState<Job | null>(null)
  const [res, setRes] = useState<Dict | null>(null)
  const [extra, setExtra] = useState<{ curve?: any; sens?: any; machines?: any }>({})
  const [srv, setSrv] = useState<Dict<string>>({})
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState<string | null>(null)
  const [cad, setCad] = useState(false)
  const seq = useRef(0)
  const shown = useRef<{ job: Job; r: Dict } | null>(null)
  const [delta, setDelta] = useState<{ prev: Dict; what: string } | null>(null)
  const act = useAction()
  const ready = !!(pq.data && mq.data && cq.data && sq.data)
  const p = pq.data?.find(x => x.id === (job?.process ?? ''))
  const pid = sp.get('process'), eid = sp.get('estimate')

  useEffect(() => {
    if (!ready) return
    if (eid) { api.get(`/estimates/${eid}`).then(e => setJob(e.request)).catch(x => setMsg(x.message)); return }
    const want = pq.data!.find(x => x.id === pid) ?? pq.data![0]
    if (job?.process !== want.id) { setJob(newJob(want, mq.data!, cq.data!)); setRes(null); setExtra({}); setSrv({}) }
  }, [ready, pid, eid]) // eslint-disable-line

  const local = useMemo(() => p && job ? localErrors(p, job) : {}, [p, job])
  const ok = p && job && Object.keys(local).length === 0
  useEffect(() => {
    if (!ok) return
    const k = ++seq.current
    const h = setTimeout(async () => {
      setBusy(true)
      try {
        const r = await api.post('/estimate', job)
        if (k !== seq.current) return
        const old = shown.current
        if (old && old.job.process === job!.process) { const what = editName(old.job, job!, p!); setDelta(what ? { prev: old.r, what } : null) } else setDelta(null)
        shown.current = { job: job!, r }
        setRes(r); setSrv({}); setMsg(null)
        const [curve, sens, machines] = await Promise.all([api.post('/estimate/curve', job), api.post('/estimate/sensitivity', job), api.post('/estimate/machines', job)])
        if (k === seq.current) setExtra({ curve, sens, machines })
      } catch (e: any) {
        if (k !== seq.current) return
        setRes(null); setMsg(e.message); setSrv(e instanceof ApiError ? e.fields : {})
      } finally { if (k === seq.current) setBusy(false) }
    }, 350)
    return () => clearTimeout(h)
  }, [job, ok]) // eslint-disable-line

  const q = [pq, mq, cq, sq].find(x => x.error) ?? pq
  return (
    <Page no={3} title="Time & Cost Estimator" lead="Every figure updates as you type and can be traced to its formula under Method." actions={<>
      <button className="btn" onClick={() => setCad(true)}><Upload size={15} />Measure a CAD part</button>
      <button className="btn btn-main" disabled={!res || !ok || !can('engineer')} title={can('engineer') ? '' : 'Saving needs the engineer role'} onClick={() => setSaving(`${p!.name} ${new Date().toLocaleDateString()}`)}><Save size={15} />Save estimate</button></>}>
      <Load q={{ ...q, data: ready || null }}>{() => !job || !p ? (msg ? <Notice tone="bad">{msg}</Notice> : <Loader />) : (
        <div className="grid xl:grid-cols-[minmax(380px,460px)_1fr] gap-9 items-start">
          <div className="min-w-0">
            <Select label="Process" value={job.process} onChange={e => setSp({ process: e.target.value })} options={pq.data!.map(x => ({ value: x.id, label: x.data_driven ? `${x.name} (from uploaded data)` : x.name }))} />
            {ANIMATED.includes(p.id) ? <div className="graph border rounded my-4"><ProcessAnim id={p.id} className="w-full" /></div> : <div className="my-4"><Tag tone="cyan">Data-driven process</Tag> <Link className="text-[13px]" to="/app/train">Add or retrain its models</Link></div>}
            <p className="text-mute text-[13px] mb-5">{p.summary} {p.model_status === 'insufficient_data' && <Tag tone="amber" title={p.search_note ?? ''}>Insufficient data for a model</Tag>}</p>
            <JobForm p={p} job={job} set={setJob} errors={{ ...srv, ...local }} materials={mq.data!} machines={cq.data!} currency={sq.data!.currency} settings={sq.data!} />
          </div>
          <div className="min-w-0 xl:sticky xl:top-6" aria-live="polite" aria-busy={busy}>
            {!ok && <Notice tone="amber">Correct the marked fields to calculate: {Object.keys(local).map(k => p.fields.find(f => f.key === k)?.label ?? k.replace(/_/g, ' ')).join(', ')}.</Notice>}
            {ok && msg && <Notice tone="bad">{msg}</Notice>}
            {ok && !res && !msg && <Loader label="Calculating" />}
            {ok && res && res.process === job.process && <div className={busy ? 'opacity-70 transition-opacity' : 'transition-opacity'}>{delta && <ChangeLine prev={delta.prev} r={res} what={delta.what} />}<Result r={res} {...extra} /></div>}
          </div>
        </div>)}</Load>
      {saving !== null && <Modal title="Save estimate" onClose={() => setSaving(null)}><form onSubmit={e => { e.preventDefault(); act.run(async () => { await api.post('/estimates', { ...job, name: saving }); setSaving(null) }, 'Estimate saved') }}>
        <Input label="Name" value={saving} onChange={e => setSaving(e.target.value)} maxLength={160} /><div className="flex justify-between items-center mt-5"><Link to="/app/reports">Saved estimates</Link><button className="btn btn-main" disabled={!saving.trim() || act.busy}>Save</button></div></form></Modal>}
      {cad && <Modal title="Measure a CAD part" wide onClose={() => setCad(false)}><CadPanel process={p} onUse={v => { if (job) setJob({ ...job, inputs: { ...job.inputs, ...v } }); setCad(false) }} /></Modal>}
    </Page>
  )
}

/** Names the fields that differ between two jobs. */
export function editName(a: Job, b: Job, p: ProcessInfo): string {
  const out: string[] = []
  if (a.material_id !== b.material_id) out.push('Material')
  if (a.machine_id !== b.machine_id) out.push('Machine')
  for (const f of p.fields) if ((a.inputs[f.key] ?? null) !== (b.inputs[f.key] ?? null)) out.push(f.label)
  for (const g of ['job', 'energy', 'cost'] as const) for (const k of Object.keys(b[g])) if (a[g][k] !== b[g][k]) out.push(({ batch_qty: 'Batch quantity', setup_min: 'Setup', load_s: 'Loading', unload_s: 'Unloading', inspect_s: 'Inspection' } as Dict<string>)[k] ?? (k[0].toUpperCase() + k.slice(1)).replace(/_(min|s|pct)$/, '').replace(/_/g, ' '))
  return out.join(', ')
}
