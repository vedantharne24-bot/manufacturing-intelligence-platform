import { FormEvent, useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'
import { Load, Loader, Notice, Page, Scroll, Select, useAction } from '../components/ui'
import { api, Dict, useFetch } from '../lib/api'

const START = ['Why is this estimate expensive?', 'Which cost component contributes the most?', 'Which machine is more economical?', 'How can processing time be reduced?', 'Why is electricity consumption high?', 'What happens if batch quantity increases?', 'Which parameters influence the prediction?', 'Compare my last two estimates']

export default function Assistant() {
  const eq = useFetch<Dict[]>('/estimates'); const act = useAction()
  const [id, setId] = useState<number | null>(null); const [text, setText] = useState(''); const [log, setLog] = useState<{ q: string; a: Dict }[]>([])
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (log.length) end.current?.scrollIntoView({ block: 'end', behavior: 'smooth' }) }, [log])
  const ask = (q: string) => act.run(async () => { const a = await api.post('/assistant', { question: q, estimate_id: id ?? eq.data?.[0]?.id ?? null }); setLog(l => [...l, { q, a }]); setText('') })
  const sug = log.length ? log[log.length - 1].a.suggestions : START
  return (
    <Page no={11} title="AI Manufacturing Assistant" lead="Answers are written from this platform's calculations, records and model cards. It recognises a fixed set of questions; no language model is called and nothing leaves the server.">
      <Load q={eq}>{() => <div className="max-w-[900px]">
        {eq.data!.length > 0 ? <div className="max-w-[440px] mb-6"><Select label="About estimate" value={id ?? eq.data![0].id} onChange={e => setId(+e.target.value)} options={eq.data!.map(x => ({ value: x.id, label: `${x.name} (${x.result.process_name})` }))} /></div> : <div className="mb-6"><Notice>Save an estimate first; most questions are about one.</Notice></div>}
        <div aria-live="polite">{log.map((x, i) => <article key={i} className="mb-8"><h3 className="text-[16px] mb-2 border-l-2 border-amber pl-3">{x.q}</h3>{x.a.text.filter(Boolean).map((t: string) => <p key={t} className="mb-2 max-w-[80ch]">{t}</p>)}{x.a.tables.map((t: Dict) => <div key={t.title} className="my-4"><h3 className="mb-1">{t.title}</h3><Scroll><table className="tbl"><thead><tr>{t.columns.map((c: string, k: number) => <th key={k}>{c}</th>)}</tr></thead><tbody>{t.rows.map((r: any[], k: number) => <tr key={k}>{r.map((v, j) => <td key={j} className={j ? 'num' : ''}>{v}</td>)}</tr>)}</tbody></table></Scroll></div>)}{x.a.sources.length > 0 && <p className="text-[12px] text-mute">Based on: {x.a.sources.join('; ')}</p>}</article>)}</div>
        {act.busy && <Loader label="Calculating" />}<div className="flex flex-wrap gap-2 mb-4">{sug.map((s: string) => <button key={s} className="btn btn-sm" disabled={act.busy} onClick={() => ask(s)}>{s}</button>)}</div>
        <form ref={end as any} onSubmit={(e: FormEvent) => { e.preventDefault(); if (text.trim().length > 1) ask(text.trim()) }} className="flex gap-2"><input className="inp h-11" aria-label="Question" placeholder="Ask about cost, time, electricity, machines, batch size or model" maxLength={600} value={text} onChange={e => setText(e.target.value)} /><button className="btn btn-main h-11" disabled={act.busy || text.trim().length < 2} aria-label="Ask"><Send size={16} /></button></form>
      </div>}</Load>
    </Page>
  )
}
