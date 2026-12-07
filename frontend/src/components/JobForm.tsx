import { useMemo } from 'react'
import { checkField, defaultsOf, Dict, FieldDef, ProcessInfo } from '../lib/api'
import { Check, Input, Select } from './ui'

export interface Job { process: string; material_id: number; machine_id: number; inputs: Dict; job: Dict; energy: Dict; cost: Dict }
export const JOB0 = { batch_qty: 100, scrap_rate: .02, setup_min: 30, changeover_min: 0, load_s: 20, unload_s: 15, inspect_s: 20, inspect_fraction: .1, inspect_parallel: true, tool_change_min: 5, operators: 1, setup_operators: 1, attended_fraction: 1 }
export const ENERGY0 = { basis: 'physics', load_factor: null, measured_kwh_per_part: null, tariff: null, grid_factor: null }
export const COST0 = { material_price: null, scrap_recovery_price: null, operator_rate: null, setup_rate: null, inspector_rate: null, tooling_fixed: 0, overhead_pct: null, profit_pct: null }

const rank = (p: ProcessInfo, m: any) => p.material_classes.indexOf(m.material_class)
export const fitMaterials = (p: ProcessInfo, ms: any[]) => ms.filter(m => rank(p, m) >= 0).sort((a, b) => rank(p, a) - rank(p, b) || a.id - b.id)
/** A data-driven process may run on any machine: its own machines first, then the rest. */
export const fitMachines = (p: ProcessInfo, ms: any[]) => ms.filter(m => m.process === p.id || p.data_driven).sort((a, b) => +(b.process === p.id) - +(a.process === p.id) || a.id - b.id)
export const newJob = (p: ProcessInfo, mats: any[], macs: any[]): Job => ({ process: p.id, material_id: fitMaterials(p, mats)[0]?.id ?? 0, machine_id: fitMachines(p, macs)[0]?.id ?? 0, inputs: defaultsOf(p), job: { ...JOB0 }, energy: { ...ENERGY0 }, cost: { ...COST0 } })
export function localErrors(p: ProcessInfo, j: Job): Dict<string> {
  const e: Dict<string> = {}
  p.fields.forEach(f => { const m = checkField(f, j.inputs[f.key]); if (m) e[f.key] = m })
  if (!j.material_id) e.material_id = 'Add a compatible material first.'
  if (!j.machine_id) e.machine_id = 'Add a compatible machine first.'
  if (!(Number.isInteger(j.job.batch_qty) && j.job.batch_qty >= 1)) e.batch_qty = 'Must be a whole number of at least 1.'
  if (!(j.job.scrap_rate >= 0 && j.job.scrap_rate < 1)) e.scrap_rate = 'Must be from 0 to under 100 %.'
  for (const k of ['setup_min', 'changeover_min', 'load_s', 'unload_s', 'inspect_s', 'tool_change_min', 'operators', 'setup_operators'] as const) if (!(j.job[k] >= 0)) e[k] = 'Must be zero or more.'
  for (const k of ['inspect_fraction', 'attended_fraction'] as const) if (!(j.job[k] >= 0 && j.job[k] <= 1)) e[k] = 'Must be from 0 to 100 %.'
  if (j.energy.basis === 'measured' && !(j.energy.measured_kwh_per_part >= 0 && j.energy.measured_kwh_per_part !== null)) e.measured_kwh_per_part = 'Enter the measured value.'
  return e
}
export const num = (s: string) => s === '' ? null : Number(s)

/** Hide fields that the chosen option makes irrelevant, so the form follows the process. */
export function visible(process: string, f: FieldDef, v: Dict): boolean {
  if (f.key === 'passes') return !(v.finished_diameter || v.stock_to_remove || v.stock_allowance)
  if (process === 'cnc_machining' && f.key === 'path_length') return !v.removal_volume
  if (process === 'mixing_blending' && f.key === 'mixing_duration') return !v.target_revolutions
  if (process === 'plastic_extrusion' && f.key === 'flow_efficiency') return !v.output_rate
  if (process === 'sheet_metal') {
    const cut = v.cutting_method, thermal = ['laser', 'plasma', 'waterjet'].includes(cut)
    if (['cutting_speed', 'speed_thickness', 'beam_power', 'source_efficiency', 'pierce_time'].includes(f.key)) return thermal
    if (f.key === 'gas_flow') return cut === 'laser' || cut === 'plasma'
    if (f.key === 'stroke_time') return !thermal
  }
  if (process === 'welding') {
    if (f.key === 'weld_size') return v.weld_type === 'fillet'
    const wired = ['GMAW', 'FCAW', 'SAW'].includes(v.process)
    if (f.key === 'speed_basis') return wired
    if (f.key === 'travel_speed') return !wired || v.speed_basis !== 'deposition'
    if (f.key === 'root_gap') return v.weld_type !== 'fillet'
    if (f.key === 'wire_feed_speed') return ['GMAW', 'FCAW', 'SAW'].includes(v.process)
  }
  if (process === 'hydraulic_pressing') {
    if (f.key === 'blank_width') return v.operation !== 'deep_draw'
    if (f.key === 'punch_diameter') return v.operation !== 'compaction'
    if (f.key === 'form_pressure') return v.operation === 'compaction'
  }
  if (process === 'mixing_blending') {
    const wet = ['propeller', 'pitched_blade', 'rushton'].includes(v.mixer_type)
    if (['impeller_diameter', 'viscosity'].includes(f.key)) return wet
    if (f.key === 'reference_speed') return !wet
  }
  return true
}

export default function JobForm({ p, job, set, errors, materials, machines, currency, settings }: { p: ProcessInfo; job: Job; set: (j: Job) => void; errors: Dict<string>; materials: any[]; machines: any[]; currency: string; settings: Dict }) {
  const groups = useMemo(() => [...new Set(p.fields.map(f => f.group))], [p])
  const inp = (k: string, v: any) => set({ ...job, inputs: { ...job.inputs, [k]: v } })
  const jb = (k: string, v: any) => set({ ...job, job: { ...job.job, [k]: v } })
  const co = (k: string, v: any) => set({ ...job, cost: { ...job.cost, [k]: v } })
  const en = (k: string, v: any) => set({ ...job, energy: { ...job.energy, [k]: v } })
  const mat = materials.find(m => m.id === job.material_id), mac = machines.find(m => m.id === job.machine_id)
  const J = (k: string, label: string, unit: string, scale = 1) => <Input type="number" step="any" label={label} unit={unit} error={errors[k]} value={job.job[k] === null ? '' : +(job.job[k] * scale).toFixed(6)} onChange={e => jb(k, e.target.value === '' ? null : Number(e.target.value) / scale)} />
  const K = (k: string, label: string, unit: string, dflt: any) => <Input type="number" step="any" label={label} unit={unit} error={errors[k]} placeholder={`${dflt ?? ''} (default)`} value={job.cost[k] ?? ''} onChange={e => co(k, k === 'tooling_fixed' ? num(e.target.value) ?? 0 : num(e.target.value))} />
  const grid = 'grid grid-cols-2 gap-x-4 gap-y-3 items-start'
  return (
    <div className="grid gap-6">
      <fieldset className={grid}>
        <legend className="font-head text-[15px] mb-2">Material and machine</legend>
        <Select label="Material" error={errors.material_id} value={job.material_id} onChange={e => set({ ...job, material_id: +e.target.value })} options={fitMaterials(p, materials).map(m => ({ value: m.id, label: m.name }))} />
        <Select label="Machine" error={errors.machine_id} value={job.machine_id} onChange={e => set({ ...job, machine_id: +e.target.value })} options={fitMachines(p, machines).map(m => ({ value: m.id, label: m.name }))} />
        {mac && <p className="col-span-2 text-[12px] text-mute">{mac.power_kw} kW rated, idle {mac.idle_kw} kW, {currency} {mac.hourly_rate}/h{mac.is_template ? '. Generic template: replace with your own data.' : ''}</p>}
      </fieldset>
      {groups.map(g => {
        const fs = p.fields.filter(f => f.group === g && visible(p.id, f, job.inputs))
        return fs.length ? (
          <fieldset key={g} className={grid}><legend className="font-head text-[15px] mb-2">{g}</legend>
            {fs.map(f => f.type === 'select'
              ? <Select key={f.key} label={f.label} error={errors[f.key]} value={job.inputs[f.key]} onChange={e => inp(f.key, e.target.value)} options={f.options} />
              : <Input key={f.key} type="number" step="any" label={f.label + (f.optional ? ' (optional)' : '')} unit={f.unit} help={f.help} error={errors[f.key]} value={job.inputs[f.key] ?? ''} onChange={e => inp(f.key, num(e.target.value))} />)}
          </fieldset>) : null
      })}
      <fieldset className={grid}><legend className="font-head text-[15px] mb-2">Batch and handling</legend>
        {J('batch_qty', 'Batch quantity', 'pcs')}{J('scrap_rate', 'Scrap rate', '%', 100)}{J('setup_min', 'Setup', 'min')}{J('changeover_min', 'Changeover', 'min')}{J('load_s', 'Loading', 's')}{J('unload_s', 'Unloading', 's')}{J('inspect_s', 'Inspection', 's')}{J('inspect_fraction', 'Parts inspected', '%', 100)}{J('tool_change_min', 'Tool change', 'min')}{J('operators', 'Operators', '')}{J('setup_operators', 'Setup operators', '')}{J('attended_fraction', 'Operator attendance', '%', 100)}
        <div className="col-span-2"><Check label="Inspect while the machine runs the next part" checked={job.job.inspect_parallel} onChange={v => jb('inspect_parallel', v)} /></div>
      </fieldset>
      <fieldset className={grid}><legend className="font-head text-[15px] mb-2">Electricity</legend>
        <Select label="Basis" value={job.energy.basis} onChange={e => en('basis', e.target.value)} options={[{ value: 'physics', label: 'Estimated from process physics' }, { value: 'load_factor', label: 'Estimated from load factor' }, { value: 'measured', label: 'Measured with a meter' }]} />
        {job.energy.basis === 'load_factor' && <Input type="number" step="any" label="Load factor" unit="0–1" placeholder={`${mac?.load_factor ?? ''} (machine)`} value={job.energy.load_factor ?? ''} error={errors.load_factor} onChange={e => en('load_factor', num(e.target.value))} />}
        {job.energy.basis === 'measured' && <Input type="number" step="any" label="Measured energy per part" unit="kWh" error={errors.measured_kwh_per_part} value={job.energy.measured_kwh_per_part ?? ''} onChange={e => en('measured_kwh_per_part', num(e.target.value))} />}
        <Input type="number" step="any" label="Tariff" unit={`${currency}/kWh`} placeholder={`${settings.tariff} (default)`} value={job.energy.tariff ?? ''} error={errors.tariff} onChange={e => en('tariff', num(e.target.value))} />
        <Input type="number" step="any" label="Grid carbon factor" unit="kg/kWh" placeholder={`${settings.grid_factor} (default)`} value={job.energy.grid_factor ?? ''} error={errors.grid_factor} onChange={e => en('grid_factor', num(e.target.value))} />
      </fieldset>
      <details className="group border-t pt-3"><summary className="cursor-pointer font-head text-[15px]">Rates and prices</summary>
        <div className={grid + ' mt-3'}>{K('material_price', 'Material price', `${currency}/kg`, mat?.price)}{K('scrap_recovery_price', 'Scrap recovery', `${currency}/kg`, mat?.recovery_price)}{K('operator_rate', 'Operator rate', `${currency}/h`, settings.operator_rate)}{K('setup_rate', 'Setup rate', `${currency}/h`, settings.setup_rate)}{K('inspector_rate', 'Inspector rate', `${currency}/h`, settings.inspector_rate)}{K('tooling_fixed', 'Fixed tooling for batch', currency, 0)}{K('overhead_pct', 'Factory overhead', '%', settings.overhead_pct)}{K('profit_pct', 'Profit margin on price', '%', settings.profit_pct)}</div>
      </details>
    </div>
  )
}
