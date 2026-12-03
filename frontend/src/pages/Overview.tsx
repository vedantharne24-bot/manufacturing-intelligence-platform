import { Link } from 'react-router-dom'
import { Columns, HBars, Lines } from '../components/charts'
import { Empty, Figures, Load, ModelStatus, Page, Scroll, Section, Tag } from '../components/ui'
import { Dict, dur, money, n, useFetch, when } from '../lib/api'
import ProcessAnim from '../process/ProcessAnim'

export default function Overview() {
  const a = useFetch<Dict>('/analytics'), e = useFetch<Dict[]>('/estimates'), m = useFetch<Dict[]>('/models'), p = useFetch<Dict[]>('/processes')
  return (
    <Page no={1} title="Overview" lead="Production and cost from your own orders. Recorded actuals are used where they exist, estimates otherwise." actions={<Link className="btn btn-main" to="/app/estimator">New estimate</Link>}>
      <Load q={{ ...a, error: a.error ?? e.error ?? m.error ?? p.error, data: a.data && e.data && m.data && p.data }}>{() => {
        const d = a.data!, c = d.currency
        return <>
          {d.orders === 0 ? (
            <div className="grid lg:grid-cols-[1.25fr_1fr] gap-8 mb-10 items-stretch">
              <div className="graph border rounded p-4"><ProcessAnim id="cnc_machining" className="w-full max-h-[340px]" /></div>
              <div className="self-center"><h2 className="text-[20px]">No orders yet</h2><p className="text-mute my-3">This page fills from orders. Nothing here is sample data.</p>
                <ol className="border-t">{([['Estimate a job', 'Choose a process and enter its parameters', '/app/estimator'], ['Save it', e.data!.length ? `${e.data!.length} saved so far` : 'So it can be ordered, compared and reported', '/app/reports'], ['Create an order', 'Then record actual time, cost and energy', '/app/production']] as const).map(([t, s, to], i) => <li key={t} className="border-b"><Link to={to} className="flex gap-4 py-3 text-ink no-underline hover:no-underline hover:bg-raised transition-colors px-2"><span className="num text-amber">{i + 1}</span><span>{t}<span className="block text-mute text-[13px]">{s}</span></span></Link></li>)}</ol></div>
            </div>) : <>
            <div className="mb-9"><Figures items={[{ label: 'Orders', value: n(d.orders, 0), sub: `${d.completed} completed` }, { label: 'Components', value: n(d.quantity, 0) }, { label: 'Total cost', value: money(d.total_cost, c), accent: true }, { label: 'Cost per component', value: money(d.cost_per_component, c) }, { label: 'Machine time', value: dur(d.total_time_s) }, { label: 'Labour (estimated)', value: dur(d.total_labour_s) }, { label: 'Electricity', value: `${n(d.total_kwh, 1)} kWh`, sub: `${n(d.carbon_kg, 1)} kg CO2e` }, { label: 'Time efficiency', value: d.efficiency === null ? '–' : `${n(d.efficiency * 100, 0)} %`, sub: d.efficiency === null ? 'needs recorded times' : 'estimated / actual' }]} /></div>
            <div className="grid xl:grid-cols-2 gap-x-10">
              <Section title="Cost by process" note={`Most expensive: ${d.most_expensive_process}. Most time-consuming: ${d.most_time_consuming_process}.`}><HBars label="Cost by process" rows={[...d.by_process].sort((x: Dict, y: Dict) => y.cost - x.cost).map((x: Dict) => ({ label: x.name, value: x.cost, note: dur(x.time_s) }))} format={v => money(v, c)} /></Section>
              <Section title="Cost breakdown" note="Orders linked to a saved estimate.">{d.cost_breakdown.length ? <HBars label="Cost breakdown" rows={d.cost_breakdown.map((x: Dict) => ({ label: x.label, value: x.amount }))} format={v => money(v, c)} /> : <p className="text-mute">Link orders to estimates to see this.</p>}</Section>
              <Section title="Monthly cost">{d.monthly.length > 1 ? <Lines data={d.monthly} x="month" series={[{ key: 'cost', label: 'Cost' }]} yLabel={c} format={v => money(v, c)} /> : <Columns data={d.monthly} x="month" series={[{ key: 'cost', label: 'Cost' }]} yLabel={c} format={v => money(v, c)} />}</Section>
              <Section title="Monthly electricity">{d.monthly.length > 1 ? <Lines data={d.monthly} x="month" series={[{ key: 'kwh', label: 'kWh' }]} yLabel="kWh" /> : <Columns data={d.monthly} x="month" series={[{ key: 'kwh', label: 'kWh' }]} yLabel="kWh" />}</Section>
              <Section title="Machine utilisation" note={`Orders created in the last 30 days against ${d.available_hours_month} available hours per month.`}>{d.utilisation.length ? <HBars label="Utilisation" rows={d.utilisation.map((x: Dict) => ({ label: x.machine, value: x.share * 100, note: `${n(x.hours, 1)} h` }))} format={v => `${n(v, 1)} %`} /> : <p className="text-mute">Assign machines to orders to see this.</p>}</Section>
              <Section title="Estimated against actual cost">{d.actual_vs_estimated.filter((x: Dict) => x.act_cost !== null).length ? <Columns data={d.actual_vs_estimated.filter((x: Dict) => x.act_cost !== null)} x="order" series={[{ key: 'est_cost', label: 'Estimated' }, { key: 'act_cost', label: 'Actual' }]} yLabel={c} format={v => money(v, c)} /> : <Empty title="No actuals recorded" action={<Link className="btn" to="/app/production">Record actuals</Link>}>Comparison needs at least one order with a recorded actual cost.</Empty>}</Section>
            </div></>}
          <Section title="Model readiness by process" right={<Link to="/app/models">Model Intelligence Center</Link>}><Scroll><table className="tbl"><thead><tr><th>Process</th><th>Models</th><th>Best test R²</th><th>Status of that model</th><th>Used in estimates</th></tr></thead><tbody>{p.data!.map(x => <tr key={x.id}><td><Link className="text-ink" to={`/app/estimator?process=${x.id}`}>{x.name}</Link></td><td>{x.models.length ? x.models.length : <Tag tone="mute">Insufficient data</Tag>}</td>{(() => { const b = [...x.models].sort((i: Dict, j: Dict) => j.test_r2 - i.test_r2)[0]; return <><td className="num">{b ? n(b.test_r2, 3) : '–'}</td><td>{b ? <ModelStatus s={b.status} /> : '–'}</td></> })()}<td>{x.models.some((k: Dict) => k.planning) ? 'As a cross-check' : 'No, physics only'}</td></tr>)}</tbody></table></Scroll></Section>
          {e.data!.length > 0 && <Section title="Recent estimates" right={<Link to="/app/reports">All estimates</Link>}><Scroll><table className="tbl"><thead><tr><th>Name</th><th>Process</th><th>Cost each</th><th>Time each</th><th>Saved</th></tr></thead><tbody>{e.data!.slice(0, 6).map(x => <tr key={x.id}><td><Link to={`/app/estimator?estimate=${x.id}`}>{x.name}</Link></td><td>{x.result.process_name}</td><td className="num">{money(x.result.cost.per_component, x.result.currency)}</td><td className="num">{dur(x.result.time.per_component_s)}</td><td>{when(x.created_at)}</td></tr>)}</tbody></table></Scroll></Section>}
        </>
      }}</Load>
    </Page>
  )
}
