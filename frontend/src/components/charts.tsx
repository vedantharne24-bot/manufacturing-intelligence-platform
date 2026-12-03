import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { cx } from './ui'
import { sig } from '../lib/api'

export const C = ['var(--c1)', 'var(--c2)', 'var(--c3)', 'var(--c4)']
const axis = { stroke: 'rgb(var(--line))', tick: { fill: 'rgb(var(--mute))', fontSize: 11, fontFamily: 'IBM Plex Mono' }, tickLine: false }
const tip = { contentStyle: { background: 'rgb(var(--panel))', border: '1px solid rgb(var(--line))', borderRadius: 3, fontSize: 12 }, labelStyle: { color: 'rgb(var(--mute))' }, itemStyle: { color: 'rgb(var(--ink))' } }
const fmtTick = (v: any) => typeof v === 'number' ? sig(v, 3) : v
const quiet = () => typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches
/** Round tick values covering a range. */
export function niceTicks([lo, hi]: [number, number], count = 5): number[] {
  const raw = (hi - lo) / count, m = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(k => k * m).find(s => s >= raw) ?? raw
  const out: number[] = []; for (let i = Math.ceil(lo / step - 1e-9); i * step <= hi + step * 1e-9; i++) out.push(+(i * step).toPrecision(12))
  return out
}
const pad = (a: number[]): [number, number] => { const lo = Math.min(...a), hi = Math.max(...a), p = (hi - lo || Math.abs(hi) || 1) * .05; return [lo - p, hi + p] }

/** Horizontal magnitude bars with direct labels. Negative values run left in the warning tone, with their sign shown. */
export function HBars({ rows, format = (v: number) => sig(v), label }: { rows: { label: string; value: number; note?: string }[]; format?: (v: number) => string; label: string }) {
  const max = Math.max(...rows.map(r => Math.abs(r.value)), 1e-12)
  const anyNeg = rows.some(r => r.value < -1e-9)
  return (
    <ul aria-label={label} className="grid gap-1.5">
      {rows.map(r => (
        <li key={r.label} title={`${r.label}: ${format(r.value)}${r.note ? ` (${r.note})` : ''}`} className="grid grid-cols-[minmax(80px,34%)_minmax(24px,1fr)_auto] gap-2 sm:gap-3 items-center text-[13px] group">
          <span className="truncate text-mute group-hover:text-ink transition-colors">{r.label}</span>
          <span className={cx('h-[14px] relative', anyNeg && 'border-l')}>
            <span className="absolute inset-y-0 left-0 rounded-r transition-[width] duration-500" style={{ width: `${Math.max(Math.abs(r.value) / max * 100, .4)}%`, background: r.value < 0 ? 'var(--c4)' : C[0] }} />
          </span>
          <span className="num text-right min-w-[72px]">{format(r.value)}{r.note && <span className="text-mute ml-2">{r.note}</span>}</span>
        </li>
      ))}
    </ul>
  )
}

export function Lines({ data, x, series, height = 250, xLabel, yLabel, logX, format = (v: number) => sig(v) }: { data: any[]; x: string; series: { key: string; label: string }[]; height?: number; xLabel?: string; yLabel?: string; logX?: boolean; format?: (v: number) => string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 18, left: 8 }}>
        <CartesianGrid stroke="rgb(var(--line))" strokeOpacity={.5} vertical={false} />
        <XAxis dataKey={x} {...axis} type={typeof data[0]?.[x] === 'number' ? 'number' : 'category'} scale={logX ? 'log' : 'auto'} domain={['dataMin', 'dataMax']} tickFormatter={fmtTick} label={xLabel ? { value: xLabel, position: 'insideBottom', offset: -8, fill: 'rgb(var(--mute))', fontSize: 11 } : undefined} />
        <YAxis {...axis} tickFormatter={fmtTick} width={66} label={yLabel ? { value: yLabel, angle: -90, position: 'insideLeft', fill: 'rgb(var(--mute))', fontSize: 11, style: { textAnchor: 'middle' } } : undefined} />
        <Tooltip {...tip} formatter={(v: any) => format(v)} />
        {series.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} verticalAlign="top" formatter={v => <span style={{ color: 'rgb(var(--ink))' }}>{v}</span>} />}
        {series.map((s, i) => <Line key={s.key} name={s.label} dataKey={s.key} stroke={C[i]} strokeWidth={2} dot={data.length < 25 ? { r: 3, fill: C[i], strokeWidth: 0 } : false} isAnimationActive={!quiet()} strokeDasharray={i > 1 ? '5 3' : undefined} />)}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function Columns({ data, x, series, height = 250, yLabel, format = (v: number) => sig(v) }: { data: any[]; x: string; series: { key: string; label: string }[]; height?: number; yLabel?: string; format?: (v: number) => string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 8, left: 8 }} barGap={2}>
        <CartesianGrid stroke="rgb(var(--line))" strokeOpacity={.5} vertical={false} />
        <XAxis dataKey={x} {...axis} interval={0} /><YAxis {...axis} tickFormatter={fmtTick} width={66} label={yLabel ? { value: yLabel, angle: -90, position: 'insideLeft', fill: 'rgb(var(--mute))', fontSize: 11, style: { textAnchor: 'middle' } } : undefined} />
        <Tooltip {...tip} cursor={{ fill: 'rgb(var(--raised))' }} formatter={(v: any) => v === null ? '–' : format(v)} />
        {series.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} verticalAlign="top" formatter={v => <span style={{ color: 'rgb(var(--ink))' }}>{v}</span>} />}
        {series.map((s, i) => <Bar key={s.key} name={s.label} dataKey={s.key} fill={C[i]} radius={[3, 3, 0, 0]} maxBarSize={34} isAnimationActive={false} />)}
      </BarChart>
    </ResponsiveContainer>
  )
}

export function Cloud({ sets, xLabel, yLabel, height = 290, diagonal, zero, format = (v: number) => sig(v) }: { sets: { label: string; points: { x: number; y: number }[]; big?: boolean }[]; xLabel: string; yLabel: string; height?: number; diagonal?: boolean; zero?: boolean; format?: (v: number) => string }) {
  const all = sets.flatMap(s => s.points)
  if (!all.length) return <p className="text-mute">No points to plot.</p>
  const dx = pad(diagonal ? all.flatMap(p => [p.x, p.y]) : all.map(p => p.x))
  const dy = diagonal ? dx : pad([...all.map(p => p.y), ...(zero ? [0] : [])])
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 8, right: 16, bottom: 20, left: 8 }}>
        <CartesianGrid stroke="rgb(var(--line))" strokeOpacity={.45} />
        <XAxis type="number" dataKey="x" domain={dx} ticks={niceTicks(dx)} name={xLabel} {...axis} tickFormatter={fmtTick} label={{ value: xLabel, position: 'insideBottom', offset: -10, fill: 'rgb(var(--mute))', fontSize: 11 }} />
        <YAxis type="number" dataKey="y" domain={dy} ticks={niceTicks(dy)} name={yLabel} {...axis} tickFormatter={fmtTick} width={66} label={{ value: yLabel, angle: -90, position: 'insideLeft', fill: 'rgb(var(--mute))', fontSize: 11, style: { textAnchor: 'middle' } }} />
        {diagonal && <ReferenceLine segment={[{ x: dx[0], y: dx[0] }, { x: dx[1], y: dx[1] }]} stroke="rgb(var(--mute))" strokeDasharray="4 4" />}
        {zero && <ReferenceLine y={0} stroke="rgb(var(--mute))" strokeDasharray="4 4" />}
        <Tooltip {...tip} formatter={(v: any) => format(v)} cursor={{ strokeDasharray: '3 3' }} />
        {sets.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} verticalAlign="top" formatter={v => <span style={{ color: 'rgb(var(--ink))' }}>{v}</span>} />}
        {sets.map((s, i) => <Scatter key={s.label} name={s.label} data={s.points} fill={C[i]} fillOpacity={s.big ? 1 : .55} shape={s.big ? (i % 2 ? 'diamond' : 'triangle') : 'circle'} isAnimationActive={false} />)}
      </ScatterChart>
    </ResponsiveContainer>
  )
}

export function Histogram({ values, unit, bins = 15, height = 220 }: { values: number[]; unit: string; bins?: number; height?: number }) {
  const data = useMemo(() => histogram(values, bins), [values, bins])
  return <Columns data={data} x="bin" series={[{ key: 'count', label: `Records (bin centre, ${unit})` }]} height={height} yLabel="Records" format={v => String(v)} />
}
export function histogram(values: number[], bins: number) {
  if (!values.length) return []
  const lo = Math.min(...values), hi = Math.max(...values), w = (hi - lo || 1) / bins
  const c = new Array(bins).fill(0)
  values.forEach(v => c[Math.min(bins - 1, Math.floor((v - lo) / w))]++)
  return c.map((count, i) => ({ bin: sig(lo + (i + .5) * w, 3), count }))
}

/** SHAP summary: one lane per feature, colour = feature value (low to high), stacked so points never hide each other. */
export function Beeswarm({ rows, unit }: { rows: { label: string; points: { v: number | string; s: number }[] }[]; unit: string }) {
  const [hov, setHov] = useState<string | null>(null)
  const all = rows.flatMap(r => r.points.map(p => p.s))
  const m = Math.max(...all.map(Math.abs), 1e-12) * 1.05
  const W = 760, L = 210, lane = 38, H = rows.length * lane + 34
  const X = (s: number) => L + (s + m) / (2 * m) * (W - L - 12)
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`SHAP summary plot in ${unit}`}>
        <line x1={X(0)} x2={X(0)} y1={4} y2={H - 28} stroke="rgb(var(--mute))" strokeDasharray="3 3" />
        {rows.map((r, ri) => {
          const nums = r.points.map(p => p.v).filter((v): v is number => typeof v === 'number')
          const lo = Math.min(...nums), hi = Math.max(...nums)
          const lv = [...new Set(r.points.map(p => String(p.v)))].sort()
          const slots: Record<number, number> = {}
          const cy = ri * lane + lane / 2 + 4
          return (
            <g key={r.label}>
              <text x={L - 12} y={cy + 4} textAnchor="end" fontSize="12" fill="rgb(var(--ink))">{r.label.length > 30 ? r.label.slice(0, 29) + '…' : r.label}</text>
              {r.points.map((p, i) => {
                const b = Math.round(X(p.s) / 4); const k = (slots[b] = (slots[b] ?? 0) + 1)
                const off = Math.min(Math.ceil((k - 1) / 2) * 2.6, lane / 2 - 4) * (k % 2 ? 1 : -1)
                const t = typeof p.v === 'number' ? (hi > lo ? (p.v - lo) / (hi - lo) : .5) : lv.length > 1 ? lv.indexOf(String(p.v)) / (lv.length - 1) : .5
                return <circle key={i} cx={X(p.s)} cy={cy + off} r={2.4} fill={`color-mix(in oklab, var(--c2), var(--c1) ${t * 100}%)`} onMouseEnter={() => setHov(`${r.label} = ${typeof p.v === 'number' ? sig(p.v) : p.v}, SHAP ${p.s > 0 ? '+' : ''}${sig(p.s)} ${unit}`)} />
              })}
            </g>
          )
        })}
        {[-m / 1.05, 0, m / 1.05].map(v => <text key={v} x={X(v)} y={H - 12} fontSize="11" textAnchor="middle" fontFamily="IBM Plex Mono" fill="rgb(var(--mute))">{sig(v, 3)}</text>)}
      </svg>
      <figcaption className="flex flex-wrap gap-4 items-center text-[12px] text-mute">
        <span className="inline-flex items-center gap-2">Feature value: low <span className="w-24 h-2 rounded" style={{ background: 'linear-gradient(90deg in oklab, var(--c2), var(--c1))' }} /> high</span>
        <span className="num">{hov ?? `SHAP value (${unit}); hover a point`}</span>
      </figcaption>
    </figure>
  )
}

export function ShapBars({ base, prediction, rows, unit }: { base: number; prediction: number; rows: { label: string; value: any; shap: number }[]; unit: string }) {
  const m = Math.max(...rows.map(r => Math.abs(r.shap)), 1e-12)
  return (
    <div>
      <p className="text-[13px] text-mute mb-2">Average prediction <b className="num text-ink">{sig(base)}</b>, this prediction <b className="num text-ink">{sig(prediction)}</b> {unit}</p>
      <ul className="grid gap-1.5">
        {rows.map(r => (
          <li key={r.label} className="grid grid-cols-[minmax(120px,40%)_1fr_80px] gap-3 items-center text-[13px]">
            <span className="truncate" title={r.label}>{r.label} <span className="num text-mute">= {typeof r.value === 'number' ? sig(r.value) : r.value}</span></span>
            <span className="relative h-[14px] bg-raised/60"><span className="absolute inset-y-0 left-1/2 border-l border-mute" />
              <span className="absolute inset-y-0 transition-all duration-500" style={{ width: `${Math.abs(r.shap) / m * 50}%`, left: r.shap < 0 ? `${50 - Math.abs(r.shap) / m * 50}%` : '50%', background: r.shap < 0 ? C[1] : C[0] }} /></span>
            <span className="num text-right">{r.shap > 0 ? '+' : ''}{sig(r.shap, 3)}</span>
          </li>
        ))}
      </ul>
      <p className="text-[12px] text-mute mt-2">Amber raises the prediction, cyan lowers it.</p>
    </div>
  )
}
