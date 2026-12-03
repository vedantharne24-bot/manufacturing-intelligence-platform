import { FormEvent, useEffect, useState } from 'react'
import { useAuth, useTheme } from '../App'
import { Input, Load, Page, Scroll, Section, Select, Tabs, Tag, useAction } from '../components/ui'
import { api, Dict, useFetch } from '../lib/api'

const CONS: [string, string, string][] = [['wheel_cost_cm3', 'Grinding wheel', '/cm³'], ['assist_gas_l', 'Assist gas', '/L'], ['abrasive_kg', 'Waterjet abrasive', '/kg'], ['shielding_gas_l', 'Shielding gas', '/L'], ['flux_kg', 'Welding flux', '/kg']]

export default function Settings() {
  const { user, can } = useAuth(); const { theme, toggle } = useTheme(); const act = useAction()
  const [tab, setTab] = useState<'rates' | 'account' | 'users'>('rates')
  const q = useFetch<Dict>('/settings'), uq = useFetch<Dict[]>(can('admin') ? '/users' : null)
  const [v, setV] = useState<Dict | null>(null); const [pw, setPw] = useState({ current: '', new: '' })
  useEffect(() => { if (q.data) setV(q.data) }, [q.data])
  const ro = !can('admin')
  const N = (k: string, label: string, unit: string) => <Input type="number" step="any" label={label} unit={unit} disabled={ro} value={v![k] ?? ''} onChange={e => setV({ ...v!, [k]: e.target.value === '' ? '' : Number(e.target.value) })} />
  const X = (k: string, label: string) => <Input label={label} disabled={ro} value={v![k] ?? ''} onChange={e => setV({ ...v!, [k]: e.target.value })} />
  return (
    <Page no={13} title="Settings" lead="Defaults used by every new estimate. Saved estimates keep the values they were calculated with.">
      <Tabs label="Settings" value={tab} onChange={setTab} tabs={[{ id: 'rates', label: 'Rates and defaults' }, { id: 'account', label: 'Account and display' }, ...(can('admin') ? [{ id: 'users' as const, label: 'Users' }] : [])]} />
      {tab === 'rates' && <Load q={{ ...q, data: q.data && v }}>{() => <form className="max-w-[820px]" onSubmit={(e: FormEvent) => { e.preventDefault(); act.run(async () => { await api.put('/settings', v); q.reload() }, 'Settings saved') }}>
        {ro && <p className="text-mute mb-4">Only administrators can change these.</p>}
        <Section title="Rates"><div className="grid sm:grid-cols-3 gap-4">{X('currency', 'Currency code (3 letters)')}{N('operator_rate', 'Operator', `${v!.currency}/h`)}{N('setup_rate', 'Setup', `${v!.currency}/h`)}{N('inspector_rate', 'Inspection', `${v!.currency}/h`)}{N('overhead_pct', 'Factory overhead', '%')}{N('profit_pct', 'Profit margin on price', '%')}{N('available_hours_month', 'Machine hours per month', 'h')}</div><p className="text-[12px] text-mute mt-2">Changing the currency code relabels values. It does not convert them.</p></Section>
        <Section title="Electricity"><div className="grid sm:grid-cols-3 gap-4">{N('tariff', 'Tariff', `${v!.currency}/kWh`)}{N('grid_factor', 'Grid carbon factor', 'kg/kWh')}</div></Section>
        <Section title="Consumables"><div className="grid sm:grid-cols-3 gap-4">{CONS.map(([k, l, u]) => <Input key={k} type="number" step="any" min="0" label={l} unit={v!.currency + u} disabled={ro} value={v!.consumable_prices[k] ?? ''} onChange={e => setV({ ...v!, consumable_prices: { ...v!.consumable_prices, [k]: Number(e.target.value) } })} />)}</div></Section>
        <Section title="Report heading"><div className="grid sm:grid-cols-2 gap-4">{X('project_name', 'Project name')}{X('organisation', 'Organisation')}</div></Section>
        {!ro && <button className="btn btn-main" disabled={act.busy}>Save settings</button>}</form>}</Load>}
      {tab === 'account' && <div className="max-w-[420px]"><Section title="Account"><p>{user!.name}<br /><span className="text-mute">{user!.email}</span></p><p className="mt-2"><Tag icon={false}>{user!.role}</Tag></p></Section>
        <Section title="Display"><Select label="Theme" value={theme} onChange={toggle} options={[{ value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]} /><p className="text-[12px] text-mute mt-2">Motion follows your operating system's reduced-motion setting.</p></Section>
        <Section title="Change password"><form className="grid gap-4" onSubmit={e => { e.preventDefault(); act.run(async () => { await api.post('/auth/password', pw); setPw({ current: '', new: '' }) }, 'Password changed') }}><Input label="Current password" type="password" autoComplete="current-password" value={pw.current} onChange={e => setPw({ ...pw, current: e.target.value })} /><Input label="New password" type="password" autoComplete="new-password" help="At least 10 characters." value={pw.new} onChange={e => setPw({ ...pw, new: e.target.value })} /><button className="btn justify-self-start" disabled={act.busy || !pw.current || pw.new.length < 10}>Change password</button></form></Section></div>}
      {tab === 'users' && <Load q={uq}>{() => <Scroll><table className="tbl"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Access</th></tr></thead><tbody>{uq.data!.map(u => <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td className="w-[170px]"><select className="inp" aria-label={`Role of ${u.name}`} value={u.role} disabled={u.id === user!.id || act.busy} onChange={e => act.run(async () => { await api.patch(`/users/${u.id}`, { role: e.target.value }); uq.reload() }, 'Role changed')}>{['viewer', 'engineer', 'admin'].map(r => <option key={r}>{r}</option>)}</select></td><td><button className="btn btn-sm" disabled={u.id === user!.id || act.busy} onClick={() => act.run(async () => { await api.patch(`/users/${u.id}`, { active: !u.active }); uq.reload() }, u.active ? 'Access removed' : 'Access restored')}>{u.active ? 'Remove access' : 'Restore access'}</button></td></tr>)}</tbody></table></Scroll>}</Load>}
    </Page>
  )
}
