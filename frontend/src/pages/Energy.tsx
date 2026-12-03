import { useState } from 'react'
import { Link } from 'react-router-dom'
import { FileDown } from 'lucide-react'
import { Columns, HBars, Lines } from '../components/charts'
import { Empty, Figures, Input, Load, Notice, Page, Scroll, Section, Select, Tag, useAction } from '../components/ui'
import { Dict, download, money, n, useFetch } from '../lib/api'

export default function Energy() {
  const q = useFetch<Dict>('/energy/summary'), s = useFetch<Dict>('/settings'), mq = useFetch<Dict[]>('/models'); const act = useAction()
  const [id, setId] = useState<number | null>(null); const [tariff, setTariff] = useState<string>('')
  return (
    <Page no={6} title="Energy Intelligence" lead="Electricity per estimate, split into active and idle use. Each figure states whether it was measured or estimated." actions={<button className="btn" disabled={act.busy} onClick={() => act.run(() => download('/reports/energy.xlsx', 'energy-report.xlsx'))}><FileDown size={15} />Energy workbook</button>}>
      <Load q={{ ...q, error: q.error ?? s.error ?? mq.error, data: q.data && s.data && mq.data }}>{() => {
        const es = q.data!.estimates as Dict[]
        const energyModels = mq.data!.filter(m => m.kind === 'energy' || m.kind === 'power')
        const e = es.find(x => x.id === id) ?? es[0]
        const t = tariff === '' ? e?.tariff : Number(tariff)
        return <>
          {!e ? <Empty title="No saved estimate" action={<Link className="btn btn-main" to="/app/estimator">Open the estimator</Link>}>Energy analysis starts from a saved estimate.</Empty> : <>
            <div className="max-w-[420px] mb-5"><Select label="Estimate" value={e.id} onChange={x => setId(+x.target.value)} options={es.map(x => ({ value: x.id, label: `${x.name} (${x.process_name})` }))} /></div>
            <div className="mb-4"><Notice tone={e.is_measured ? 'ok' : 'cyan'}><Tag tone={e.is_measured ? 'ok' : 'amber'}>{e.is_measured ? 'Measured input' : 'Estimated'}</Tag> {e.basis_label}</Notice></div>
            <Figures items={[{ label: 'Batch', value: `${n(e.batch_kwh)} kWh`, accent: true }, { label: 'Per component', value: `${n(e.per_component_kwh, 4)} kWh` }, { label: 'Per kg of part', value: e.part_kg ? `${n(e.per_component_kwh / e.part_kg, 3)} kWh` : '–' }, { label: 'Active / idle power', value: `${n(e.active_power_kw)} / ${n(e.idle_power_kw)}`, sub: 'kW' }, { label: 'Peak demand', value: `${n(e.peak_power_kw)} kW` }, { label: 'Carbon', value: `${n(e.carbon_kg)} kg`, sub: `at ${e.grid_factor} kg/kWh` }]} />
            <div className="grid lg:grid-cols-2 gap-10 mt-8">
              <Section title="Where the energy goes"><HBars label="Energy split" rows={[{ label: 'While processing', value: e.active_kwh, note: `${n(e.active_kwh / e.batch_kwh * 100, 0)} %` }, { label: 'While idle', value: e.idle_kwh, note: `${n(e.idle_kwh / e.batch_kwh * 100, 0)} %` }]} format={v => `${n(v, 3)} kWh`} />{e.useful_share !== null && <p className="text-[13px] text-mute mt-3">{n(e.useful_share * 100, 0)} % reaches the tool, melt or arc; the rest is drive loss and base load.</p>}<p className="text-[13px] text-mute mt-1">Load factor {e.load_factor_actual === null ? '–' : `${n(e.load_factor_actual * 100, 0)} %`} of rated power while processing.</p></Section>
              <Section title="Tariff"><div className="max-w-[240px] mb-3"><Input type="number" step="any" min="0" label="Try another tariff" unit={`${e.currency}/kWh`} placeholder={String(e.tariff)} value={tariff} onChange={x => setTariff(x.target.value)} /></div><p>Batch electricity cost <b className="num">{money(e.batch_kwh * t, e.currency)}</b>, saved estimate {money(e.cost, e.currency)}.</p><Lines height={190} data={[.5, .75, 1, 1.25, 1.5, 2].map(k => ({ tariff: +(s.data!.tariff * k).toFixed(2), cost: e.batch_kwh * s.data!.tariff * k }))} x="tariff" series={[{ key: 'cost', label: 'Electricity cost' }]} xLabel={`Tariff (${e.currency}/kWh)`} format={v => money(v, e.currency)} /></Section>
            </div>
            <Section title="All estimates"><Scroll><table className="tbl"><thead><tr><th>Estimate</th><th>Machine</th><th>Basis</th><th>kWh batch</th><th>kWh each</th><th>Idle share</th><th>Cost</th><th>CO2e</th></tr></thead><tbody>{es.map(x => <tr key={x.id}><td>{x.name}</td><td>{x.machine}</td><td>{x.is_measured ? 'measured' : 'estimated'}</td><td className="num">{n(x.batch_kwh)}</td><td className="num">{n(x.per_component_kwh, 4)}</td><td className="num">{n(x.idle_kwh / x.batch_kwh * 100, 0)} %</td><td className="num">{money(x.cost, x.currency)}</td><td className="num">{n(x.carbon_kg)} kg</td></tr>)}</tbody></table></Scroll></Section></>}
          <Section title="Measured against estimated" className="mt-8" note="Orders with a recorded meter reading.">{q.data!.measured.length ? <Columns data={q.data!.measured} x="order" series={[{ key: 'est_kwh', label: 'Estimated kWh' }, { key: 'act_kwh', label: 'Measured kWh' }]} yLabel="kWh" /> : <Empty title="No meter readings" action={<Link className="btn" to="/app/production">Record actuals</Link>}>Enter actual kWh on an order to compare it with the estimate.</Empty>}</Section>
          <Section title="Power and energy models" note="Trained on measured data. None is used for quoting, because their inputs are live machine signals or their skill is too low."><Scroll><table className="tbl"><thead><tr><th>Model</th><th>Dataset</th><th>Test R²</th><th>Test RMSE</th></tr></thead><tbody>{energyModels.map(m => <tr key={m.id}><td><Link to={`/app/models/${m.id}`}>{m.target_label}</Link></td><td>{m.dataset_name}</td><td className="num">{n(m.metrics.test.r2, 3)}</td><td className="num">{n(m.metrics.test.rmse, 4)} {m.unit}</td></tr>)}</tbody></table></Scroll></Section>
        </>
      }}</Load>
    </Page>
  )
}
