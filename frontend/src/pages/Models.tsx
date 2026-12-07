import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Beeswarm, Cloud, Columns, HBars, Histogram, ShapBars } from '../components/charts'
import { Figures, Input, Load, ModelStatus, Notice, Page, Scroll, Section, Select, Tabs, Tag, useAction } from '../components/ui'
import { api, Dict, download, n, sig, STATUS, useFetch, when } from '../lib/api'
import { FileDown } from 'lucide-react'

type T = 'overview' | 'metrics' | 'visual' | 'shap' | 'config' | 'compare' | 'data' | 'reliability' | 'try'
const TABS: { id: T; label: string }[] = [{ id: 'overview', label: 'Overview' }, { id: 'metrics', label: 'Metrics' }, { id: 'visual', label: 'Evaluation plots' }, { id: 'shap', label: 'SHAP' }, { id: 'config', label: 'Configuration' }, { id: 'compare', label: 'Candidates' }, { id: 'data', label: 'Dataset' }, { id: 'reliability', label: 'Reliability' }, { id: 'try', label: 'Predict' }]
const M: [string, string][] = [['r2', 'R²'], ['mae', 'MAE'], ['mse', 'MSE'], ['rmse', 'RMSE'], ['mape_pct', 'MAPE %']]

export default function Models() {
  const { id } = useParams(); const nav = useNavigate()
  const q = useFetch<Dict[]>('/models'), pq = useFetch<any[]>('/processes'); const act = useAction()
  const [tab, setTab] = useState<T>('overview')
  const c = q.data?.find(x => x.id === id) ?? q.data?.[0]
  const pname = (p: string) => pq.data?.find(x => x.id === p)?.name ?? q.data?.find(x => x.process === p)?.process_name ?? p
  return (
    <Page no={5} title="Model Intelligence Center" lead="How each model was built, how well it does on data it has never seen, and where it should not be trusted." actions={c && <button className="btn" disabled={act.busy} onClick={() => act.run(() => download(`/reports/model/${c.id}.pdf`, `model-${c.id}.pdf`))}><FileDown size={15} />Evaluation report</button>}>
      <Load q={{ ...q, error: q.error ?? pq.error, data: q.data && pq.data }}>{() => !c ? <Notice tone="amber">No trained model is registered. Run <code className="num">python -m ml.training.train</code>, or upload data on the Train a Model page.</Notice> : (
        <div className="grid xl:grid-cols-[280px_1fr] gap-8 items-start">
          <nav aria-label="Models" className="xl:sticky xl:top-6">
            <div className="xl:hidden"><Select label="Model" value={c.id} onChange={e => nav('/app/models/' + e.target.value)} options={q.data!.map(x => ({ value: x.id, label: `${pname(x.process)}: ${x.target_label}` }))} /></div>
            <ul className="hidden xl:block border-t">{q.data!.map(x => <li key={x.id}><button onClick={() => nav('/app/models/' + x.id)} aria-current={x.id === c.id} className={`w-full text-left py-2 px-3 border-b border-l-[3px] transition-colors ${x.id === c.id ? 'bg-raised border-l-amber' : 'border-l-transparent hover:bg-raised/60'}`}><span className="block text-[12px] text-mute">{pname(x.process)}</span><span className="block text-[13px]">{x.target_label}</span><span className="flex justify-between items-center mt-1"><span className="flex gap-1 items-center"><ModelStatus s={x.status} />{x.custom && <Tag tone="cyan" icon={false}>Uploaded</Tag>}</span><span className="num text-[12px]">R² {n(x.metrics.test.r2, 2)}</span></span></button></li>)}</ul>
            {pq.data!.filter(p => p.model_status === 'insufficient_data').map(p => <div key={p.id} className="py-2 px-3 border-b text-[13px]" title={p.search_note}><span className="block text-mute text-[12px]">{p.name}</span><Tag tone="mute">Insufficient data, no model</Tag></div>)}
          </nav>
          <div className="min-w-0">
            <div className="flex flex-wrap gap-3 items-center mb-4"><h2 className="text-[20px]">{pname(c.process)}: {c.target_label}</h2><ModelStatus s={c.status} /></div>
            <Tabs label="Model" value={tab} onChange={setTab} tabs={TABS} />
            <Panel c={c} tab={tab} />
          </div>
        </div>)}</Load>
    </Page>
  )
}

function Panel({ c, tab }: { c: Dict; tab: T }) {
  const pts = c.test_predictions as { actual: number; predicted: number }[]
  const err = pts.map(p => p.predicted - p.actual)
  if (tab === 'overview') return <>
    <Notice tone={STATUS[c.status]?.tone ?? 'cyan'}>{STATUS[c.status]?.text} {c.note}</Notice>
    <div className="mt-5"><Figures items={[{ label: 'Algorithm', value: <span className="text-[16px]">{c.algorithm_label}</span> }, { label: 'Test R²', value: n(c.metrics.test.r2, 3), sub: `95 % interval ${n(c.test_r2_ci[0], 2)} to ${n(c.test_r2_ci[1], 2)}`, accent: true }, { label: 'Test RMSE', value: sig(c.metrics.test.rmse), sub: `${c.unit}; mean baseline ${sig(c.metrics.baseline_test.rmse)}` }, { label: 'Records', value: n(c.n_rows, 0), sub: `${c.n_train} train, ${c.n_validation} validation, ${c.n_test} test` }, { label: 'Trained', value: <span className="text-[16px]">{when(c.trained_at)}</span>, sub: `version ${c.version}` }]} /></div>
    <p className="mt-5 text-[13px] max-w-[80ch]">{c.planning ? 'Its inputs are known before production, so it cross-checks estimates.' : 'Its inputs are machine signals or trial settings, so it is available for exploration here but does not affect estimates.'}</p></>
  if (tab === 'metrics') return <>
    <Scroll><table className="tbl"><thead><tr><th>Metric</th><th>Training</th><th>Validation</th><th>Test</th><th>Predicting the mean (test)</th></tr></thead><tbody>{M.map(([k, l]) => <tr key={k}><td>{l}{['mae', 'rmse'].includes(k) && ` (${c.unit})`}</td>{['train', 'validation', 'test', 'baseline_test'].map(s => <td key={s} className="num">{c.metrics[s][k] === null ? 'not defined' : sig(c.metrics[s][k])}</td>)}</tr>)}</tbody></table></Scroll>
    <p className="text-[13px] text-mute mt-3 max-w-[85ch]">R² is the share of variance explained; it is not a percentage accuracy and can be negative. MAPE is omitted where the target comes close to zero. Training and validation scores come from a fit on the training set; the test score is from the final refit on both, measured once.</p>
    <Section title="R² by data split" className="mt-7"><Columns data={[{ s: 'Train', v: c.metrics.train.r2 }, { s: 'Validation', v: c.metrics.validation.r2 }, { s: 'Test', v: c.metrics.test.r2 }]} x="s" series={[{ key: 'v', label: 'R²' }]} height={220} /></Section></>
  if (tab === 'visual') return <div className="grid lg:grid-cols-2 gap-x-8 gap-y-8">
    <Section title="Actual against predicted" note="Test set. Points on the dashed line are exact." className="mb-0"><Cloud sets={[{ label: 'Test records', points: pts.map(p => ({ x: p.actual, y: p.predicted })) }]} xLabel={`Actual (${c.unit})`} yLabel={`Predicted (${c.unit})`} diagonal /></Section>
    <Section title="Residuals" note="Predicted minus actual. A pattern here means the model misses structure." className="mb-0"><Cloud sets={[{ label: 'Test records', points: pts.map((p, i) => ({ x: p.predicted, y: err[i] })) }]} xLabel={`Predicted (${c.unit})`} yLabel={`Error (${c.unit})`} zero /></Section>
    <Section title="Error distribution" className="mb-0"><Histogram values={err} unit={c.unit} bins={pts.length < 40 ? 8 : 17} /></Section>
    <Section title="Validation across candidates" note="Cross-validated RMSE on the training set, lower is better." className="mb-0"><HBars label="CV RMSE" rows={c.comparison.map((x: Dict) => ({ label: x.label, value: x.cv_rmse }))} /></Section></div>
  if (tab === 'shap') return <Shap c={c} />
  if (tab === 'config') return <KV rows={[['Algorithm', c.algorithm_label], ['Hyperparameters', Object.entries(c.hyperparameters).map(([k, v]) => `${k} = ${typeof v === 'number' ? sig(v) : v}`).join(', ') || 'none'], ['Numeric preprocessing', c.preprocessing.numeric], ['Categorical preprocessing', c.preprocessing.categorical], ['Split', c.split_method], ['Cross-validation', c.cv_method], ['Features', Object.values(c.features).join(', ')], ['Target', `${c.target_label} (${c.unit})`], ['Training duration', `${c.training_seconds} s`], ['Software', `Python ${c.environment.python}, scikit-learn ${c.environment.scikit_learn}`], ['Version', c.version]]} />
  if (tab === 'compare') return <><Scroll><table className="tbl"><thead><tr><th>Algorithm</th><th>CV RMSE</th><th>± std</th><th>Train R²</th><th>Validation R²</th><th>Validation RMSE</th><th>Fit time</th><th>Tuned</th></tr></thead><tbody>{c.comparison.map((x: Dict, i: number) => <tr key={x.algorithm}><td>{x.label} {i === 0 && <Tag tone="ok">Selected</Tag>}</td><td className="num">{sig(x.cv_rmse)}</td><td className="num">{sig(x.cv_rmse_std, 2)}</td><td className="num">{n(x.train.r2, 3)}</td><td className="num">{n(x.validation.r2, 3)}</td><td className="num">{sig(x.validation.rmse)}</td><td className="num">{x.fit_seconds} s</td><td>{x.tuned ? 'Optuna' : 'defaults'}</td></tr>)}</tbody></table></Scroll><p className="text-mute text-[13px] mt-3">Selection uses cross-validated RMSE only. The test set plays no part in it.</p></>
  if (tab === 'data') return <><KV rows={[['Dataset', c.dataset_name], ['Source', c.dataset_url ? <a href={c.dataset_url} target="_blank" rel="noreferrer">{c.dataset_url}</a> : `${c.source_file}, uploaded${c.trained_by ? ' by ' + c.trained_by : ''}`], ['Licence', c.license], ['Rows used', n(c.n_rows, 0)], ['Dropped for missing values', c.n_dropped_missing], ['Repeated rows kept', c.n_duplicates], ['Groups', c.n_groups ?? 'no group identifier'], ['Target range', `${sig(c.target_stats.min)} to ${sig(c.target_stats.max)} ${c.unit}, mean ${sig(c.target_stats.mean)}`], ['Outliers (3 IQR)', c.target_stats.outliers_3iqr]]} /><h3 className="mt-6 mb-2">Training ranges</h3><Scroll><table className="tbl"><thead><tr><th>Feature</th><th>Minimum</th><th>Median</th><th>Maximum</th></tr></thead><tbody>{Object.entries<any>(c.ranges).map(([k, r]) => <tr key={k}><td>{c.features[k]}</td><td className="num">{sig(r.min)}</td><td className="num">{sig(r.median)}</td><td className="num">{sig(r.max)}</td></tr>)}{Object.entries<any>(c.levels).map(([k, l]) => <tr key={k}><td>{c.features[k]}</td><td colSpan={3}>{l.join(', ')}</td></tr>)}</tbody></table></Scroll></>
  if (tab === 'reliability') return <>
    <Figures items={[{ label: 'Interval half-width', value: `± ${sig(c.interval.half_width)}`, sub: c.unit }, { label: 'Intended coverage', value: `${c.interval.level * 100} %` }, { label: 'Coverage on test set', value: `${n(c.interval.test_coverage * 100, 0)} %`, accent: true }, { label: 'Gap, train to test R²', value: n(c.metrics.train.r2 - c.metrics.test.r2, 3) }, { label: 'CV RMSE spread', value: `± ${sig(c.cv_rmse_std, 2)}`, sub: 'between folds' }]} />
    <p className="text-[13px] text-mute mt-3">{c.interval.method}. One constant width is used for all inputs.</p>
    {c.interval.test_coverage < .85 && <div className="mt-3"><Notice tone="amber">The interval covers fewer test records than intended, so it is too narrow.</Notice></div>}
    {c.metrics.train.r2 - c.metrics.test.r2 > .2 && <div className="mt-3"><Notice tone="amber">Training is much better than test: the model overfits or the test groups differ.</Notice></div>}
    <h3 className="mt-6 mb-1">Limitations</h3><ul className="list-disc pl-5 max-w-[85ch]">{c.limitations.map((x: string) => <li key={x}>{x}</li>)}{c.material_scope && <li>Trained on {c.material_scope} only.</li>}</ul>
    <h3 className="mt-6 mb-1">Out-of-distribution and drift</h3><p className="max-w-[85ch] text-[13px]">Every prediction is checked against the training range of each feature, with 2 % tolerance, and flagged when outside. Drift cannot be monitored yet: that needs a stream of production measurements, which this installation does not have.</p></>
  return <Try c={c} />
}

const KV = ({ rows }: { rows: [string, any][] }) => <dl className="grid sm:grid-cols-[220px_1fr] text-[13px]">{rows.map(([k, v]) => <div key={k} className="contents"><dt className="text-mute py-2 border-b">{k}</dt><dd className="py-2 border-b break-words">{v}</dd></div>)}</dl>

function Shap({ c }: { c: Dict }) {
  const feats = c.explain.importance as Dict[]
  const [f, setF] = useState(feats[0].feature)
  useEffect(() => setF(feats[0].feature), [c.id]) // eslint-disable-line
  const pts = c.explain.beeswarm[f] as { v: any; s: number }[] | undefined
  const numeric = pts && typeof pts[0].v === 'number'
  return <>
    <p className="text-[13px] text-mute mb-4">{c.explain.method} on {c.explain.n_samples} records. Values show association in this model, not cause.</p>
    <div className="grid lg:grid-cols-2 gap-8">
      <Section title="Feature importance" note={`Mean absolute SHAP value (${c.unit})`} className="mb-0"><HBars label="Importance" rows={feats.map(x => ({ label: x.label, value: x.mean_abs_shap }))} /></Section>
      <Section title="Dependence" className="mb-0"><Select label="Feature" value={f} onChange={e => setF(e.target.value)} options={feats.map(x => ({ value: x.feature, label: x.label }))} />{pts && (numeric ? <Cloud sets={[{ label: 'Records', points: pts.map(p => ({ x: p.v, y: p.s })) }]} xLabel={c.features[f]} yLabel={`SHAP (${c.unit})`} zero height={240} /> : <div className="mt-3"><HBars label="Mean SHAP per level" rows={[...new Set(pts.map(p => p.v))].map(v => { const g = pts.filter(p => p.v === v); return { label: String(v), value: g.reduce((a, b) => a + b.s, 0) / g.length } })} /></div>)}</Section></div>
    <Section title="Summary plot" className="mt-8"><Beeswarm unit={c.unit} rows={feats.map(x => ({ label: x.label, points: c.explain.beeswarm[x.feature] }))} /></Section></>
}

function Try({ c }: { c: Dict }) {
  const init = () => ({ ...Object.fromEntries(Object.entries<any>(c.ranges).map(([k, r]) => [k, +r.median.toPrecision(5)])), ...Object.fromEntries(Object.entries<any>(c.levels).map(([k, l]) => [k, l[0]])) })
  const [v, setV] = useState<Dict>(init); const [r, setR] = useState<Dict | null>(null); const act = useAction()
  useEffect(() => { setV(init()); setR(null) }, [c.id]) // eslint-disable-line
  return <div className="grid lg:grid-cols-[1fr_1.2fr] gap-9">
    <form onSubmit={e => { e.preventDefault(); act.run(async () => setR(await api.post(`/models/${c.id}/predict`, { features: v }))) }} className="grid gap-3 content-start">
      {c.numeric.filter((k: string) => k in v).map((k: string) => <Input key={k} type="number" step="any" label={c.features[k]} help={`Training range ${sig(c.ranges[k].min)} to ${sig(c.ranges[k].max)}`} value={v[k] ?? ''} onChange={e => setV({ ...v, [k]: e.target.value === '' ? null : Number(e.target.value) })} />)}
      {c.categorical.filter((k: string) => k in v).map((k: string) => <Select key={k} label={c.features[k]} value={v[k]} onChange={e => setV({ ...v, [k]: e.target.value })} options={c.levels[k].map((x: string) => ({ value: x, label: x }))} />)}
      <button className="btn btn-main justify-self-start" disabled={act.busy}>Predict</button></form>
    <div aria-live="polite">{r && r.model_id === c.id && r.shap ? <><p className="text-mute text-[12px]">{r.target}</p><p className="num text-[30px] leading-tight">{sig(r.prediction)} <span className="text-[16px]">{r.unit}</span></p><p className="text-mute mb-3">90 % interval {sig(r.low)} to {sig(r.high)}</p>{!r.in_domain && <div className="mb-4"><Notice tone="bad">Outside the training range: {r.out_of_domain.map((o: Dict) => o.label).join(', ')}. This is an extrapolation.</Notice></div>}<h3 className="mb-2">Why this value</h3><ShapBars base={r.shap.base} prediction={r.prediction} rows={r.shap.contributions} unit={r.unit} /></> : <p className="text-mute">Set the inputs and predict to see the value, its interval and the SHAP explanation for that single case.</p>}</div>
  </div>
}
