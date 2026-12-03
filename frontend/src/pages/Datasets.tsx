import { useMemo, useState } from 'react'
import { Histogram } from '../components/charts'
import { Load, Notice, Page, Scroll, Section, Select, Tabs, Tag } from '../components/ui'
import { Dict, n, sig, useFetch } from '../lib/api'

const CAT: Dict<string> = { A: 'Real measured data', B: 'Simulated or digital-twin data', C: 'Synthetic or calculated data' }

export default function Datasets() {
  const q = useFetch<Dict>('/datasets'), mq = useFetch<Dict[]>('/models'), pq = useFetch<Dict[]>('/processes')
  const [tab, setTab] = useState<'used' | 'rejected' | 'none'>('used'); const [sel, setSel] = useState<string | null>(null)
  return (
    <Page no={10} title="Dataset Explorer" lead="Every dataset behind the models, with its origin, licence, preparation and limits. Also the ones rejected, and why.">
      <Load q={{ ...q, error: q.error ?? mq.error, data: q.data && mq.data && pq.data }}>{() => {
        const ds = q.data!.datasets as Dict[], d = ds.find(x => x.id === sel) ?? ds[0]
        const pn = (id: string) => pq.data!.find(p => p.id === id)?.name ?? id
        return <><Tabs label="Datasets" value={tab} onChange={setTab} tabs={[{ id: 'used', label: `In use (${ds.length})` }, { id: 'rejected', label: `Rejected (${q.data!.rejected.length})` }, { id: 'none', label: `No data found (${Object.keys(q.data!.search_log).length})` }]} />
          {tab === 'rejected' && <Scroll><table className="tbl"><thead><tr><th>Dataset</th><th>Process</th><th>Reason</th></tr></thead><tbody>{q.data!.rejected.map((r: Dict) => <tr key={r.name}><td>{r.url ? <a href={r.url} target="_blank" rel="noreferrer">{r.name}</a> : r.name}</td><td>{pn(r.process)}</td><td className="max-w-[80ch]">{r.reason}</td></tr>)}</tbody></table></Scroll>}
          {tab === 'none' && <dl className="grid gap-4 max-w-[90ch]">{Object.entries<string>(q.data!.search_log).map(([k, v]) => <div key={k} className="border-l-2 border-amber pl-4"><dt className="font-head">{pn(k)}</dt><dd className="text-mute">{v}</dd></div>)}<p>No synthetic data was substituted. These processes are estimated with engineering calculations only.</p></dl>}
          {tab === 'used' && <div className="grid xl:grid-cols-[290px_1fr] gap-9 items-start">
            <nav aria-label="Datasets" className="border-t">{ds.map(x => <button key={x.id} aria-current={x.id === d.id} onClick={() => setSel(x.id)} className={`block w-full text-left px-3 py-2 border-b border-l-[3px] transition-colors ${x.id === d.id ? 'border-l-amber bg-raised' : 'border-l-transparent hover:bg-raised/60'}`}><span className="block text-[12px] text-mute">{pn(x.process)}</span>{x.name}</button>)}</nav>
            <div className="min-w-0"><h2 className="text-[20px] mb-2">{d.name}</h2><div className="mb-3"><Tag tone={d.category === 'A' ? 'ok' : 'amber'}>Category {d.category}: {CAT[d.category]}</Tag></div><p className="max-w-[85ch]">{d.description}</p>
              <dl className="grid sm:grid-cols-[150px_1fr] text-[13px] my-5">{([['Publisher', d.publisher], ['Source', <a href={d.url} target="_blank" rel="noreferrer">{d.url}</a>], ['Licence', d.license], ['Raw files', `${d.files.length} file${d.files.length > 1 ? 's' : ''}, ${n(d.files.reduce((a: number, f: Dict) => a + f.bytes, 0) / 1e6, 1)} MB, checksums on record`]] as [string, any][]).map(([k, v]) => <div key={k} className="contents"><dt className="text-mute py-1.5 border-b">{k}</dt><dd className="py-1.5 border-b break-words">{v}</dd></div>)}</dl>
              <div className="grid lg:grid-cols-2 gap-8"><div><h3>Preparation</h3><ul className="list-disc pl-5 text-[13px]">{d.preprocessing.map((x: string) => <li key={x}>{x}</li>)}</ul></div><div><h3>Limitations</h3><ul className="list-disc pl-5 text-[13px]">{d.limitations.map((x: string) => <li key={x}>{x}</li>)}</ul></div></div>
              {mq.data!.some(m => m.dataset === d.id) ? <Table key={d.id} models={mq.data!.filter(m => m.dataset === d.id)} /> : <div className="mt-6"><Notice>No model uses this dataset.</Notice></div>}</div></div>}</>
      }}</Load>
    </Page>
  )
}

function Table({ models }: { models: Dict[] }) {
  const [id, setId] = useState(models[0].id); const [off, setOff] = useState(0); const [col, setCol] = useState<string | null>(null)
  const m = models.find(x => x.id === id)!
  const q = useFetch<Dict>(`/datasets/table/${id}?offset=${off}&limit=25`), all = useFetch<Dict>(`/datasets/table/${id}?offset=0&limit=200`)
  const numeric = useMemo(() => (all.data?.columns ?? []).filter((_: string, i: number) => all.data!.rows.every((r: any[]) => r[i] === null || typeof r[i] === 'number')), [all.data])
  const c = col && numeric.includes(col) ? col : m.target
  const values = useMemo(() => all.data ? all.data.rows.map((r: any[]) => r[all.data!.columns.indexOf(c)]).filter((x: any) => typeof x === 'number') : [], [all.data, c])
  return <><Section title="Modelling table" className="mt-8"><div className="grid sm:grid-cols-2 gap-4 max-w-[640px] mb-4"><Select label="Table" value={id} onChange={e => { setId(e.target.value); setOff(0); setCol(null) }} options={models.map(x => ({ value: x.id, label: x.target_label }))} /><Select label="Distribution of" value={c} onChange={e => setCol(e.target.value)} options={numeric.map((x: string) => ({ value: x, label: x }))} /></div>
    {values.length > 0 && <><Histogram values={values} unit={c === m.target ? m.unit : c} /><p className="text-[12px] text-mute">First {values.length} of {n(all.data!.total, 0)} rows.</p></>}</Section>
    <Load q={q}>{() => <><Scroll><table className="tbl"><thead><tr>{q.data!.columns.map((x: string) => <th key={x} className={x === m.target ? '!text-amber' : ''}>{x === '_split' ? 'split' : x}{x === m.target && ' (target)'}</th>)}</tr></thead><tbody>{q.data!.rows.map((r: any[], i: number) => <tr key={i}>{r.map((v, j) => <td key={j} className="num whitespace-nowrap max-w-[220px] truncate">{typeof v === 'number' ? sig(v, 5) : v ?? 'missing'}</td>)}</tr>)}</tbody></table></Scroll><div className="flex gap-3 items-center mt-3"><button className="btn btn-sm" disabled={off === 0} onClick={() => setOff(Math.max(0, off - 25))}>Previous</button><span className="num text-[12px]">{off + 1} to {Math.min(off + 25, q.data!.total)} of {n(q.data!.total, 0)}</span><button className="btn btn-sm" disabled={off + 25 >= q.data!.total} onClick={() => setOff(off + 25)}>Next</button></div></>}</Load></>
}
