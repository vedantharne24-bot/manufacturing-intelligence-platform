import { useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileUp, Trash2 } from 'lucide-react'
import { useAuth } from '../App'
import { Check, Confirm, Figures, Input, Load, ModelStatus, Notice, Page, Scroll, Section, Select, Tag, useAction } from '../components/ui'
import { api, Dict, n, sig, STATUS, useFetch, when } from '../lib/api'

const ACCEPT = '.csv,.tsv,.txt,.xlsx,.xlsm,.json,.pdf,.docx'
const NEW = '__new__'
type Kind = 'time' | 'power' | 'energy' | 'other'
const UNITS: Record<Exclude<Kind, 'other'>, string[]> = { time: ['s', 'min', 'h'], power: ['W', 'kW'], energy: ['J', 'kJ', 'MJ', 'Wh', 'kWh'] }
const KINDS = [{ value: 'time', label: 'Processing time per part' }, { value: 'power', label: 'Power while processing' }, { value: 'energy', label: 'Energy per part' }, { value: 'other', label: 'Something else (quality, force, wear…)' }]
/** Reads a unit in brackets at the end of a header, e.g. "Machining time (s)", and what it measures. */
function guess(col: string): { unit: string; kind: Kind } {
  const u = (col.match(/\(([^)]+)\)\s*$/) ?? [])[1]?.trim() ?? ''
  const k = (Object.keys(UNITS) as Exclude<Kind, 'other'>[]).find(k => UNITS[k].includes(u))
  return { unit: u, kind: k ?? 'other' }
}
interface Col { name: string; key: string; kind: 'number' | 'text'; missing: number; unique: number; min: number | null; max: number | null; sample: any[]; role: 'feature' | 'target' | 'ignore'; reason?: string | null }
interface Profile { file: string; notes: string[]; rows: number; columns: Col[]; suggested_target: string | null; preview: { columns: string[]; rows: any[][] } }

export default function Train() {
  const { can, user } = useAuth()
  const procs = useFetch<Dict[]>('/processes'), mine = useFetch<Dict[]>('/training/models')
  const [file, setFile] = useState<File | null>(null)
  const [prof, setProf] = useState<Profile | null>(null)
  const [target, setTarget] = useState(''), [feats, setFeats] = useState<string[]>([]), [group, setGroup] = useState('')
  const [proc, setProc] = useState(NEW), [newProc, setNewProc] = useState(''), [label, setLabel] = useState(''), [unit, setUnit] = useState(''), [desc, setDesc] = useState('')
  const [kind, setKind] = useState<Kind>('other')
  const [result, setResult] = useState<Dict | null>(null), [del, setDel] = useState<Dict | null>(null)
  const reading = useAction(), training = useAction(), removing = useAction()
  const input = useRef<HTMLInputElement>(null)

  const load = (f: File | undefined) => {
    if (!f) return
    setFile(f); setProf(null); setResult(null)
    reading.run(async () => {
      const fd = new FormData(); fd.append('file', f)
      const p = await api.post<Profile>('/training/inspect', fd)
      setProf(p)
      const t = p.suggested_target ?? ''
      setTarget(t); setLabel(t.replace(/\s*\([^)]*\)\s*$/, '')); const g = guess(t); setUnit(g.unit); setKind(g.kind)
      setFeats(p.columns.filter(c => c.role === 'feature').map(c => c.name)); setGroup('')
    })
  }
  const numeric = useMemo(() => prof?.columns.filter(c => c.kind === 'number') ?? [], [prof])
  const pickTarget = (t: string) => { setTarget(t); setLabel(t.replace(/\s*\([^)]*\)\s*$/, '')); const g = guess(t); setUnit(g.unit); setKind(g.kind); setFeats(f => f.filter(x => x !== t)) }
  const pickKind = (k: Kind) => { setKind(k); if (k !== 'other' && !UNITS[k].includes(unit)) setUnit(UNITS[k][k === 'power' ? 1 : 0]) }
  const usable = feats.filter(f => f !== target && f !== group)
  const ready = !!file && !!prof && !!target && usable.length > 0 && (proc !== NEW || newProc.trim().length > 0) && (kind === 'other' || UNITS[kind].includes(unit))
  const chosen = procs.data?.find(x => x.id === proc)
  const newKind = proc === NEW || chosen?.data_driven

  const train = () => training.run(async () => {
    const fd = new FormData(); fd.append('file', file!)
    fd.append('config', JSON.stringify({ process: proc === NEW ? '' : proc, new_process: proc === NEW ? newProc : '', target, target_label: label, unit, features: usable, group, description: desc, kind }))
    setResult(null)
    const c = await api.post<Dict>('/training/train', fd)
    setResult(c); mine.reload()
  }, 'Model trained and registered.')

  if (!can('engineer')) return <Page no={14} title="Train a Model" lead="Upload measured data for a process and train a prediction model from it."><Notice tone="amber">Training models needs the engineer role. Ask an administrator.</Notice></Page>
  return (
    <Page no={14} title="Train a Model" lead="Upload measured data for any process, existing or new, choose what to predict, and the platform trains, tests and registers a model from it.">
      <Section title="1. Upload data" note={<>CSV, TSV, TXT, Excel (.xlsx), JSON, Word (.docx) table, or PDF with a text table. One row per run or part, one column per measurement. Up to 4 MB on the hosted site.</>}>
        <div className={`border-2 border-dashed rounded p-6 text-center transition-colors ${reading.busy ? 'opacity-60' : 'hover:bg-raised/60'}`} onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); load(e.dataTransfer.files[0]) }}>
          <FileUp className="mx-auto mb-2 text-amber" size={26} aria-hidden />
          <p className="mb-3">{file ? <><span className="font-medium">{file.name}</span> <span className="text-mute">({n(file.size / 1024, 0)} KB)</span></> : 'Drop a file here, or'}</p>
          <button className="btn" disabled={reading.busy} onClick={() => input.current?.click()}>{reading.busy ? 'Reading…' : file ? 'Choose another file' : 'Choose file'}</button>
          <input ref={input} type="file" accept={ACCEPT} className="hidden" onChange={e => { load(e.target.files?.[0]); e.target.value = '' }} />
        </div>
      </Section>

      {prof && <>
        <Section title={`Data found: ${n(prof.rows, 0)} rows, ${prof.columns.length} columns`}>
          {prof.notes.map(x => <div key={x} className="mb-3"><Notice tone="amber">{x}</Notice></div>)}
          <Scroll><table className="tbl"><thead><tr>{prof.preview.columns.map(c => <th key={c} className={c === target ? '!text-amber' : ''}>{c}{c === target && ' (target)'}</th>)}</tr></thead>
            <tbody>{prof.preview.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className="num whitespace-nowrap max-w-[200px] truncate">{typeof v === 'number' ? sig(v, 5) : v ?? 'missing'}</td>)}</tr>)}</tbody></table></Scroll>
          <p className="text-[12px] text-mute mt-2">First {prof.preview.rows.length} rows.</p>
        </Section>

        <Section title="2. Describe the model">
          <div className="grid md:grid-cols-2 gap-4 max-w-[860px]">
            <Select label="Process" value={proc} onChange={e => setProc(e.target.value)} options={[{ value: NEW, label: 'New process…' }, ...(procs.data ?? []).map(p => ({ value: p.id, label: p.data_driven ? `${p.name} (from uploaded data)` : p.name }))]} />
            {proc === NEW ? <Input label="New process name" placeholder="e.g. Laser cutting" value={newProc} onChange={e => setNewProc(e.target.value)} maxLength={120} /> : <div />}
            <Select label="Column to predict (target)" value={target} onChange={e => pickTarget(e.target.value)} options={[{ value: '', label: 'Choose a numeric column', disabled: true }, ...numeric.map(c => ({ value: c.name, label: c.name }))]} />
            <div className="grid grid-cols-[1fr_120px] gap-3"><Input label="Name shown for it" value={label} onChange={e => setLabel(e.target.value)} maxLength={120} />
              {kind === 'other' ? <Input label="Unit" value={unit} onChange={e => setUnit(e.target.value)} maxLength={30} /> : <Select label="Unit" value={unit} onChange={e => setUnit(e.target.value)} options={UNITS[kind].map(u => ({ value: u, label: u }))} />}</div>
            <Select label="This column measures" value={kind} onChange={e => pickKind(e.target.value as Kind)} options={KINDS} />
            <p className="text-[12px] text-mute self-end pb-1">{newKind ? (kind === 'time' ? 'This model will drive time and cost estimates for the process in the Time & Cost Estimator.' : kind === 'other' ? 'Shown alongside estimates. To estimate a new process, it also needs a processing-time model.' : 'Used for the energy part of estimates; a processing-time model is also needed.') : 'For an existing process, estimates stay with the engineering equations; this model is shown alongside them.'}</p>
            <Select label="Group column (optional)" value={group} onChange={e => setGroup(e.target.value)} options={[{ value: '', label: 'None: rows are independent' }, ...prof.columns.filter(c => c.name !== target).map(c => ({ value: c.name, label: `${c.name} (${n(c.unique, 0)} values)` }))]} />
            <Input label="Notes (optional)" placeholder="Machine, material, how the data was measured" value={desc} onChange={e => setDesc(e.target.value)} maxLength={600} />
          </div>
          <p className="text-[12px] text-mute mt-2 max-w-[85ch]">A group column (batch, experiment, part or machine) keeps all rows of one group on the same side of the train/test split, so the test score shows how the model does on a group it has never seen.</p>
          <h3 className="mt-6 mb-2">Inputs the model may use</h3>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-x-6 max-w-[960px]">
            {prof.columns.filter(c => c.name !== target && c.name !== group).map(c => <div key={c.name} className="flex items-center justify-between gap-2 border-b py-1">
              <Check label={c.name} checked={feats.includes(c.name)} onChange={v => setFeats(f => v ? [...f, c.name] : f.filter(x => x !== c.name))} />
              <span className="text-[12px] text-mute whitespace-nowrap" title={c.reason ? `Left out by default: ${c.reason}.` : undefined}>{c.reason ? <span className="text-amber">not usable: {c.reason.replace(/^it (is|has|holds) /, '')}</span> : <>{c.kind === 'number' ? (c.min !== null ? `${sig(c.min, 3)} to ${sig(c.max, 3)}` : 'number') : `text, ${c.unique} values`}{c.missing > 0 && `, ${c.missing} missing`}</>}</span></div>)}
          </div>
          <p className="text-[12px] text-mute mt-2 max-w-[85ch]">Identifiers, row numbers, dates, constant and mostly empty columns are left out automatically, even if ticked. Also leave out anything measured after the result (it would leak the answer). Text columns become categories, rare values are pooled, and gaps in inputs are filled; only rows without the predicted value are dropped.</p>
        </Section>

        <Section title="3. Train">
          <div className="flex flex-wrap gap-4 items-center">
            <button className="btn btn-main" disabled={!ready || training.busy} onClick={train}>{training.busy ? 'Training… this can take up to a minute' : 'Train model'}</button>
            {!ready && <span className="text-mute text-[13px]">{!target ? 'Choose the column to predict.' : !usable.length ? 'Choose at least one input.' : proc === NEW && !newProc.trim() ? 'Name the new process.' : 'Choose the unit.'}</span>}
          </div>
          <p className="text-[12px] text-mute mt-2 max-w-[85ch]">The data is split into training, validation and test sets. Linear, ridge, random forest, extra trees and gradient boosting models are compared by cross-validation, the best one is refitted and scored once on the test set, and SHAP explanations are computed.</p>
        </Section>
      </>}

      {result && <Section title="Result">
        <Notice tone={STATUS[result.status]?.tone ?? 'cyan'}><ModelStatus s={result.status} /> {STATUS[result.status]?.text}</Notice>
        <div className="mt-4"><Figures items={[{ label: 'Process', value: <span className="text-[16px]">{result.process_name}</span> }, { label: 'Selected algorithm', value: <span className="text-[16px]">{result.algorithm_label}</span> },
          { label: 'Test R²', value: n(result.metrics.test.r2, 3), sub: `mean baseline RMSE ${sig(result.metrics.baseline_test.rmse)}`, accent: true }, { label: 'Test RMSE', value: sig(result.metrics.test.rmse), sub: result.unit },
          { label: 'Records', value: n(result.n_rows, 0), sub: `${result.n_train} train, ${result.n_validation} validation, ${result.n_test} test` }]} /></div>
        {result.note && <p className="text-[13px] mt-3 max-w-[85ch]">{result.note}</p>}
        <div className="flex flex-wrap gap-3 mt-4"><Link className="btn btn-main" to={`/app/models/${result.id}`}>Open in Model Intelligence: metrics, SHAP, predict</Link>
          {result.kind === 'time' && <Link className="btn" to={`/app/estimator?process=${result.process}`}>Estimate time and cost for {result.process_name}</Link>}</div>
      </Section>}

      <Section title="Models trained from uploads">
        <Load q={mine}>{() => !mine.data!.length ? <p className="text-mute">None yet.</p> : <Scroll><table className="tbl"><thead><tr><th>Process</th><th>Predicts</th><th>Measures</th><th>Algorithm</th><th>Test R²</th><th>Status</th><th>Rows</th><th>File</th><th>Trained</th><th /></tr></thead>
          <tbody>{mine.data!.map(m => <tr key={m.id}><td>{m.process_name}</td><td><Link to={`/app/models/${m.id}`}>{m.target_label}</Link>{m.unit && <span className="text-mute"> ({m.unit})</span>}</td><td>{(user?.role === 'admin' || m.created_by === user?.id) ? <Measures m={m} done={mine.reload} /> : m.kind === 'time' ? 'Processing time' : m.kind === 'power' ? 'Power' : m.kind === 'energy' ? 'Energy' : 'Something else'}</td><td>{m.algorithm}</td><td className="num">{n(m.test_r2, 3)}</td><td><ModelStatus s={m.status} /></td><td className="num">{n(m.n_rows, 0)}</td><td className="max-w-[180px] truncate">{m.source_name}</td><td>{when(m.created_at)}{m.created_by_name && <span className="text-mute"> by {m.created_by_name}</span>}</td>
            <td>{(user?.role === 'admin' || m.created_by === user?.id) && <button className="btn btn-sm" aria-label={`Delete ${m.target_label}`} disabled={removing.busy} onClick={() => setDel(m)}><Trash2 size={14} /></button>}</td></tr>)}</tbody></table></Scroll>}</Load>
        <p className="text-[12px] text-mute mt-2"><Tag tone="mute">Note</Tag> For a new process, its processing-time model drives the Time & Cost Estimator. For the built-in processes, estimates still come from the engineering equations and uploaded models are shown alongside them.</p>
      </Section>
      {del && <Confirm title="Delete model" text={`Delete the model for ${del.target_label} (${del.process_name})? It cannot be recovered; you can train it again from the file.`} action="Delete" onNo={() => setDel(null)} onYes={() => { const m = del; setDel(null); removing.run(async () => { await api.del(`/training/models/${m.id}`); mine.reload(); if (result?.id === m.id) setResult(null) }, 'Model deleted.') }} />}
    </Page>
  )
}

/** What a trained model's output measures, changeable without retraining: a time model is what lets a new process be estimated. */
function Measures({ m, done }: { m: Dict; done: () => void }) {
  const kind: Kind = m.kind === 'time' || m.kind === 'power' || m.kind === 'energy' ? m.kind : 'other'
  const act = useAction()
  const save = (k: Kind, u: string) => act.run(async () => { await api.patch(`/training/models/${m.id}`, { kind: k, unit: u }); done() }, k === 'time' ? 'Marked as processing time: the process can now be estimated.' : 'Updated.')
  const pick = (k: Kind) => save(k, k === 'other' ? m.unit : UNITS[k].includes(m.unit) ? m.unit : guess(m.target_label + ` (${m.unit})`).kind === k ? m.unit : UNITS[k][k === 'power' ? 1 : 0])
  return <div className="flex gap-1 items-center">
    <select aria-label={`What ${m.target_label} measures`} className="inp !h-8 !py-0 text-[12px] w-auto" disabled={act.busy} value={kind} onChange={e => pick(e.target.value as Kind)}>{KINDS.map(k => <option key={k.value} value={k.value}>{k.value === 'other' ? 'Something else' : k.label}</option>)}</select>
    {kind !== 'other' && <select aria-label={`Unit of ${m.target_label}`} className="inp !h-8 !py-0 text-[12px] w-auto" disabled={act.busy} value={UNITS[kind].includes(m.unit) ? m.unit : ''} onChange={e => save(kind, e.target.value)}>{!UNITS[kind].includes(m.unit) && <option value="" disabled>unit?</option>}{UNITS[kind].map(u => <option key={u} value={u}>{u}</option>)}</select>}
  </div>
}
