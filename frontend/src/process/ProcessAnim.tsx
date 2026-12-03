import { useEffect, useRef, useState } from 'react'

/** Every drawing is a pure function of t in [0,1): one machine cycle. Illustrative motion only; timing is not the estimate. */
type P = { t: number }
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const seg = (t: number, a: number, b: number) => clamp((t - a) / (b - a))
const ease = (x: number) => x * x * (3 - 2 * x)
const INK = 'rgb(var(--ink))', MUTE = 'rgb(var(--mute))', LINE = 'rgb(var(--line))', AMB = 'var(--amber-fill)', CY = 'rgb(var(--cyan))'
const STEEL = 'rgb(var(--raised))'
const D = ({ x, y, children, anchor = 'start' }: any) => <text x={x} y={y} fontSize="7.5" fontFamily="IBM Plex Mono" fill={CY} textAnchor={anchor}>{children}</text>
const Dim = ({ x1, y1, x2, y2, label }: any) => <g stroke={CY} strokeWidth=".7"><line {...{ x1, y1, x2, y2 }} /><line x1={x1 - 3} x2={x1 + 3} y1={y1} y2={y1} /><line x1={x2 - 3} x2={x2 + 3} y1={y2} y2={y2} /><g stroke="none"><D x={x1 + 5} y={(y1 + y2) / 2 + 3}>{label}</D></g></g>
const Hatch = () => <defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line y2="6" stroke={MUTE} strokeWidth=".8" strokeOpacity=".7" /></pattern></defs>
const Body = (p: any) => <><rect {...p} fill={STEEL} /><rect {...p} fill="url(#hatch)" stroke={INK} strokeWidth="1" /></>
const spark = (i: number, t: number) => { const a = (i * 137.5) % 360, r = ((t * 9 + i * .37) % 1); return { x: Math.cos(a) * r * 22, y: Math.abs(Math.sin(a)) * r * -16, o: 1 - r } }

function CNC({ t }: P) {
  const pts: [number, number][] = [[60, 62], [200, 62], [200, 84], [60, 84], [60, 106], [200, 106]]
  const len = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1])); const tot = len.reduce((a, b) => a + b)
  let d = seg(t, .04, .92) * tot, i = 0
  while (i < len.length - 1 && d > len[i]) { d -= len[i]; i++ }
  const f = clamp(d / len[i]); const x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f
  const cut = pts.slice(0, i + 1).map(p => p.join(',')).join(' ') + ` ${x},${y}`
  return <><Body x="40" y="42" width="180" height="84" /><polyline points={pts.map(p => p.join(',')).join(' ')} fill="none" stroke={CY} strokeDasharray="3 3" strokeWidth=".8" />
    <polyline points={cut} fill="none" stroke="rgb(var(--bg))" strokeWidth="16" strokeLinecap="round" strokeLinejoin="round" /><polyline points={cut} fill="none" stroke={AMB} strokeWidth="1" />
    <g transform={`translate(${x} ${y})`}><circle r="8" fill={AMB} fillOpacity=".25" stroke={AMB} /><g transform={`rotate(${t * 3600})`}>{[0, 90, 180, 270].map(a => <path key={a} d="M0 0L8 -2" stroke={INK} strokeWidth="1.5" transform={`rotate(${a})`} />)}</g></g>
    {[0, 1, 2, 3, 4].map(k => { const s = spark(k, t); return <rect key={k} x={x + s.x} y={y + s.y} width="3" height="1.2" fill={MUTE} opacity={s.o} /> })}
    <D x="40" y="140">X {x.toFixed(1)}  Y {y.toFixed(1)}</D></>
}
function Turning({ t }: P) {
  const c = ease(seg(t, .1, .8)), x = 205 - c * 120
  return <><rect x="24" y="45" width="34" height="70" fill={STEEL} stroke={INK} /><line x1="24" x2="58" y1={45 + (t * 900) % 70} y2={45 + (t * 900) % 70} stroke={MUTE} />
    <rect x="58" y="58" width={x - 58} height="44" fill={STEEL} stroke={INK} /><rect x={x} y="65" width={215 - x} height="30" fill={STEEL} stroke={INK} />
    {[0, 1, 2, 3].map(k => <line key={k} x1="58" x2={x} y1={58 + ((t * 300 + k * 11) % 44)} y2={58 + ((t * 300 + k * 11) % 44)} stroke={LINE} />)}
    <line x1="14" x2="240" y1="80" y2="80" stroke={CY} strokeDasharray="9 3 2 3" strokeWidth=".8" />
    <path d={`M${x} 96l10 8v22h-22v-22z`} fill={AMB} /><path d={`M${x} 102q-14 ${6 + 5 * Math.sin(t * 60)} -4 16t-10 10`} fill="none" stroke={MUTE} strokeWidth="1.6" opacity={c > 0 && c < 1 ? 1 : 0} />
    <D x="62" y="50">n</D><D x={x + 14} y="136">f</D></>
}
function Milling({ t }: P) {
  const x = 30 + ease(seg(t, .05, .9)) * 210
  return <><Body x="40" y="90" width="180" height="40" /><rect x="40" y="78" width={180} height="12" fill={STEEL} stroke={INK} /><rect x="39" y="76" width={clamp(x - 39, 0, 182)} height="14" fill="rgb(var(--bg))" /><line x1="40" x2={clamp(x, 40, 220)} y1="90" y2="90" stroke={AMB} />
    <g transform={`translate(${x} 62)`}><rect x="-9" y="-50" width="18" height="36" fill={STEEL} stroke={INK} /><rect x="-26" y="-14" width="52" height="28" fill={STEEL} stroke={INK} />{[0, 1, 2, 3, 4].map(k => { const u = Math.cos((t * 40 + k * 1.2566)); return <rect key={k} x={u * 24 - 3} y="8" width="6" height="20" fill={AMB} opacity={Math.sin(t * 40 + k * 1.2566) > 0 ? 1 : .3} /> })}</g>
    {x > 40 && x < 220 && [0, 1, 2, 3].map(k => { const s = spark(k, t); return <rect key={k} x={x + 20 + s.x} y={84 + s.y} width="4" height="1.4" fill={MUTE} opacity={s.o} /> })}<Dim x1="232" y1="78" x2="232" y2="90" label="ap" /></>
}
function Drilling({ t }: P) {
  const d = t < .6 ? ease(seg(t, .08, .6)) : 1 - ease(seg(t, .68, .9)); const deep = t < .6 ? d : 1; const y = 22 + d * 68
  return <><Body x="50" y="72" width="150" height="62" /><path d={`M115 72V${72 + deep * 52}l10 6l10 -6V72z`} fill="rgb(var(--bg))" stroke={INK} opacity={deep > .02 ? 1 : 0} />
    <g transform={`translate(125 ${y - 24})`}><rect x="-13" y="-18" width="26" height="18" fill={STEEL} stroke={INK} /><path d="M-9 0H9V52L0 59L-9 52Z" fill={STEEL} stroke={INK} />{[0, 1, 2, 3, 4].map(k => <path key={k} d={`M-9 ${(k * 12 + t * 260) % 50}L9 ${(k * 12 + t * 260) % 50 - 7}`} stroke={AMB} strokeWidth="2" />)}</g>
    <line x1="222" x2="222" y1="72" y2="134" stroke={CY} /><path d={`M222 ${72 + d * 52}l8 -4v8z`} fill={AMB} />{[0, .25, .5, .75, 1].map(k => <line key={k} x1="218" x2="222" y1={72 + k * 52} y2={72 + k * 52} stroke={CY} />)}<D x="234" y={75 + d * 52}>{(d * 100).toFixed(0)}%</D></>
}
function Grinding({ t }: P) {
  const x = 60 * Math.sin(t * Math.PI * 4), on = Math.abs(x) < 58
  return <><g transform={`translate(${x} 0)`}><Body x="60" y="98" width="140" height="24" /></g><rect x="20" y="122" width="220" height="9" fill={STEEL} stroke={INK} />
    <g transform={`translate(130 52) rotate(${t * 1440})`}><circle r="44" fill={STEEL} stroke={INK} /><circle r="44" fill="none" stroke={MUTE} strokeWidth="5" strokeDasharray="1.5 2.5" /><circle r="10" fill="rgb(var(--bg))" stroke={INK} /><line x1="10" x2="36" stroke={MUTE} /><line x1="-10" x2="-36" stroke={MUTE} /></g>
    {on && Array.from({ length: 16 }, (_, k) => { const r = (t * 14 + k * .19) % 1; return <line key={k} x1={136 + r * 62} y1={97 - r * (4 + k % 6 * 2)} x2={141 + r * 66} y2={96 - r * (4 + k % 6 * 2.2)} stroke={AMB} opacity={1 - r} /> })}<D x="182" y="30">vs</D></>
}
function Sheet({ t }: P) {
  const cut = seg(t, .03, .45), b = ease(seg(t, .55, .8)), a = b * 45, lx = 40 + cut * 170
  if (t < .5) return <><path d="M30 92L70 62H240L200 92Z" fill={STEEL} stroke={INK} /><path d={`M40 ${90}L${lx} 90`} stroke={AMB} strokeWidth="1.6" transform="translate(6 -12)" /><g transform={`translate(${lx + 6} 78)`}><path d="M-9 -46H9L4 -18H-4Z" fill={STEEL} stroke={INK} /><line y1="-18" y2="0" stroke={CY} strokeWidth="1.6" />{[0, 1, 2, 3, 4, 5].map(k => { const s = spark(k, t); return <line key={k} x2={s.x * .6} y2={-s.y * .8} stroke={AMB} opacity={s.o} /> })}</g><D x="30" y="126">1 cut profile</D></>
  const py = 34 + b * 34
  return <><path d="M80 128V100H112L130 124L148 100H180V128Z" fill={STEEL} stroke={INK} /><g transform={`translate(130 ${96 + b * 17})`}><path d={`M0 0L${-72 * Math.cos(a * Math.PI / 180)} ${-72 * Math.sin(a * Math.PI / 180)}`} stroke={INK} strokeWidth="5" /><path d={`M0 0L${72 * Math.cos(a * Math.PI / 180)} ${-72 * Math.sin(a * Math.PI / 180)}`} stroke={INK} strokeWidth="5" /></g><path d={`M118 ${py - 22}H142V${py + 22}L130 ${py + 44}L118 ${py + 22}Z`} fill={AMB} fillOpacity=".85" stroke={INK} /><D x="30" y="126">2 bend</D><D x="196" y="66">{(a * 2).toFixed(0)} deg</D></>
}
function Welding({ t }: P) {
  const c = seg(t, .06, .9), x = 40 + c * 180, on = c > 0 && c < 1, fl = .75 + .25 * Math.sin(t * 400)
  return <><Body x="30" y="100" width="200" height="26" /><rect x="30" y="60" width="200" height="40" fill={STEEL} stroke={INK} opacity=".6" />
    {Array.from({ length: Math.floor((x - 40) / 6) }, (_, k) => <ellipse key={k} cx={43 + k * 6} cy="100" rx="6" ry="4.5" fill={STEEL} stroke={INK} strokeWidth=".8" />)}
    {on && <><circle cx={x} cy="99" r={18 * fl} fill={AMB} opacity=".18" /><circle cx={x} cy="99" r={7 * fl} fill={AMB} opacity=".85" /><circle cx={x} cy="99" r="2.5" fill="#fff" />{Array.from({ length: 9 }, (_, k) => { const s = spark(k, t); return <circle key={k} cx={x + s.x * 1.4} cy={97 + s.y * 1.6} r="1.1" fill={AMB} opacity={s.o} /> })}</>}
    <g transform={`translate(${x} 92) rotate(24)`}><path d="M-6 -8L-9 -58H9L6 -8Z" fill={STEEL} stroke={INK} /><line y1="-8" y2="4" stroke={INK} strokeWidth="1.6" /></g><D x="30" y="142">v →</D></>
}
function Injection({ t }: P) {
  const close = t < .75 ? ease(seg(t, 0, .12)) : 1 - ease(seg(t, .78, .9)), mx = 60 - close * 24 + 24 - 24, fill = ease(seg(t, .14, .34)), cool = seg(t, .34, .75), ej = seg(t, .88, .99)
  const gap = (1 - close) * 36; const screw = fill * 34 - seg(t, .4, .72) * 34
  const col = `color-mix(in oklab, ${AMB} ${100 - cool * 75}%, ${CY})`
  const stage = t < .12 ? 'close' : t < .34 ? 'inject' : t < .75 ? 'cool' : t < .88 ? 'open' : 'eject'
  return <><rect x={44 - gap} y="40" width="36" height="72" fill={STEEL} stroke={INK} /><path d="M84 40H118V112H84V94H92V58H84Z" fill={STEEL} stroke={INK} />
    <rect x="80" y="58" width="12" height="36" fill="none" stroke={MUTE} strokeDasharray="2 2" /><rect x={80 - ej * 26} y={94 - 36 * fill + ej * 44} width="12" height={36 * fill} fill={col} opacity={t > .985 ? 0 : 1} />
    <path d="M118 66L130 60H222V92H130L118 86Z" fill="rgb(var(--bg))" stroke={INK} /><g transform={`translate(${-screw} 0)`}><line x1="166" x2="246" y1="76" y2="76" stroke={INK} strokeWidth="4" />{[0, 1, 2, 3, 4].map(k => <line key={k} x1={170 + k * 11} y1="64" x2={176 + k * 11} y2="88" stroke={INK} strokeWidth="1.6" />)}</g>
    <rect x="130" y="62" width={Math.max(34 - screw, 4)} height="28" fill={AMB} opacity=".7" /><path d="M206 60L198 36H230L222 60" fill="none" stroke={INK} />{[0, 1, 2].map(k => <circle key={k} cx={208 + k * 6} cy={46 + (t * 40 + k * 5) % 12} r="2" fill={MUTE} />)}<D x="20" y="136">{stage}</D></>
}
function Compression({ t }: P) {
  const c = t < .7 ? ease(seg(t, .16, .34)) : 1 - ease(seg(t, .8, .94)), cure = seg(t, .34, .78), ch = t < .16 ? seg(t, .02, .12) : 1, hot = c * (t > .3 && t < .8 ? 1 : .3)
  const y = 20 + c * 34, squash = t > .16 ? ease(seg(t, .24, .36)) : 0
  return <><rect x="60" y="96" width="140" height="36" fill={STEEL} stroke={INK} /><path d="M84 96V116H176V96" fill="rgb(var(--bg))" stroke={INK} />
    <ellipse cx="130" cy={116 - 8 + (1 - ch) * -60} rx={18 + squash * 28} ry={10 - squash * 3} fill={`color-mix(in oklab, ${AMB}, ${MUTE} ${cure * 70}%)`} opacity={ch} />
    <path d={`M60 ${y}H200V${y + 32}H172V${y + 50}H88V${y + 32}H60Z`} fill={STEEL} stroke={INK} /><rect x="116" y="0" width="28" height={y} fill={STEEL} stroke={INK} />
    {[78, 112, 146, 180].map(x => <g key={x}><circle cx={x} cy={y + 15} r="4" fill={AMB} opacity={.2 + .8 * hot} stroke={INK} /><circle cx={x} cy="124" r="4" fill={AMB} opacity={.2 + .8 * hot} stroke={INK} /></g>)}
    <circle cx="228" cy="100" r="14" fill="none" stroke={LINE} strokeWidth="3" /><circle cx="228" cy="100" r="14" fill="none" stroke={AMB} strokeWidth="3" strokeDasharray={`${cure * 88} 88`} transform="rotate(-90 228 100)" /><D x="228" y="130" anchor="middle">cure</D></>
}
function Extrusion({ t }: P) {
  const ph = (t * 8) % 1
  return <><rect x="30" y="62" width="140" height="36" fill="rgb(var(--bg))" stroke={INK} /><rect x="30" y="56" width="140" height="6" fill={AMB} opacity=".45" /><rect x="30" y="98" width="140" height="6" fill={AMB} opacity=".45" />
    <path d="M44 56L34 30H76L66 56" fill="none" stroke={INK} />{[0, 1, 2, 3].map(k => <circle key={k} cx={46 + k * 6} cy={36 + (t * 120 + k * 6) % 22} r="2.2" fill={MUTE} />)}
    <rect x="30" y="74" width="132" height={12} fill={STEEL} stroke={INK} />{Array.from({ length: 9 }, (_, k) => { const x = 30 + ((k + ph) * 15) % 135; return <path key={k} d={`M${x} 63L${x + 9} 97`} stroke={INK} strokeWidth="2.2" /> })}
    <path d="M170 62L192 74V86L170 98Z" fill={STEEL} stroke={INK} /><rect x="192" y="75" width="62" height="10" fill={AMB} opacity=".8" />{[0, 1, 2, 3, 4].map(k => <line key={k} x1={192 + ((k * 14 + t * 140) % 62)} x2={192 + ((k * 14 + t * 140) % 62)} y1="75" y2="85" stroke="rgb(var(--bg))" strokeWidth="1.4" />)}
    <D x="196" y="102">→ profile</D><D x="80" y="122">heated barrel</D></>
}
function Mixing({ t }: P) {
  const a = t * Math.PI * 8, mix = seg(t, .05, .9)
  return <><path d="M70 36V104Q70 130 130 130Q190 130 190 104V36" fill="none" stroke={INK} strokeWidth="2" /><path d="M71 58H189V104Q189 128 130 128Q71 128 71 104Z" fill={STEEL} />
    {Array.from({ length: 70 }, (_, k) => { const left = k % 2, r = 10 + (k * 7.3) % 44, th = k * 2.4 + a * (.4 + 12 / r); const hx = (left ? 100 : 160) + ((k * 13) % 23 - 11) * 1.2, hy = 66 + (k * 17) % 50; const x = hx * (1 - mix) + (130 + Math.cos(th) * r) * mix, y = hy * (1 - mix) + (94 + Math.sin(th) * r * .55) * mix; return <circle key={k} cx={x} cy={clamp(y, 62, 122)} r="2.1" fill={left ? AMB : CY} /> })}
    <line x1="130" x2="130" y1="14" y2="108" stroke={INK} strokeWidth="3" />{[0, 1].map(k => <ellipse key={k} cx={130 + Math.cos(a + k * Math.PI) * 17} cy="106" rx={Math.abs(Math.cos(a)) * 17 + 2} ry="4" fill={INK} opacity={Math.sin(a + k * Math.PI) > 0 ? 1 : .5} />)}<rect x="112" y="8" width="36" height="16" fill={STEEL} stroke={INK} /></>
}
function Press({ t }: P) {
  const c = t < .62 ? ease(seg(t, .05, .28)) * .62 + ease(seg(t, .28, .5)) * .38 : 1 - ease(seg(t, .66, .92)), form = t > .62 ? 1 : ease(seg(t, .28, .5)), p = t > .28 && t < .64 ? ease(seg(t, .28, .46)) * (1 - seg(t, .6, .64)) : 0
  const y = 22 + c * 48
  return <><path d="M54 8H206V20H54ZM54 8V136M206 8V136M46 136H214" fill={STEEL} stroke={INK} strokeWidth="2" /><rect x="112" y="18" width="36" height={y - 10} fill={STEEL} stroke={INK} /><rect x="92" y={y} width="76" height="14" fill={STEEL} stroke={INK} /><rect x="108" y={y + 14} width="44" height="22" fill={AMB} fillOpacity=".85" stroke={INK} />
    <path d="M70 136V102H106V128H154V102H190V136Z" fill={STEEL} stroke={INK} /><path d={`M${78 + form * 16} 100H106V${100 + form * 22}H154V100H${182 - form * 16}`} fill="none" stroke={INK} strokeWidth="4" strokeLinejoin="round" />
    <g transform="translate(234 48)"><circle r="20" fill="none" stroke={CY} />{[-120, -60, 0, 60, 120].map(a => <line key={a} y1="-20" y2="-16" stroke={CY} transform={`rotate(${a})`} />)}<line y2="-15" stroke={AMB} strokeWidth="2" transform={`rotate(${-120 + p * 200})`} /></g><D x="234" y="82" anchor="middle">pressure</D></>
}

const MAP: Record<string, (p: P) => JSX.Element> = { cnc_machining: CNC, conventional_turning: Turning, milling: Milling, drilling: Drilling, grinding: Grinding, sheet_metal: Sheet, welding: Welding, injection_moulding: Injection, compression_moulding: Compression, plastic_extrusion: Extrusion, mixing_blending: Mixing, hydraulic_pressing: Press }
export const ANIMATED = Object.keys(MAP)
const PERIOD: Record<string, number> = { injection_moulding: 8, compression_moulding: 8, mixing_blending: 9 }

/** Frames run only while visible; with reduced motion a single representative frame is drawn. */
export default function ProcessAnim({ id, className, playing = true }: { id: string; className?: string; playing?: boolean }) {
  const [t, setT] = useState(.45)
  const ref = useRef<SVGSVGElement>(null)
  useEffect(() => {
    const still = typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches
    if (!playing || still || typeof IntersectionObserver === 'undefined') return
    let raf = 0, seen = false, last = 0
    const period = (PERIOD[id] ?? 6) * 1000
    const loop = (now: number) => { if (now - last > 30) { last = now; setT((now % period) / period) } raf = requestAnimationFrame(loop) }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting && !seen) { seen = true; raf = requestAnimationFrame(loop) } else if (!e.isIntersecting) { seen = false; cancelAnimationFrame(raf) } })
    if (ref.current) io.observe(ref.current)
    return () => { io.disconnect(); cancelAnimationFrame(raf) }
  }, [id, playing])
  const S = MAP[id]
  return <svg ref={ref} viewBox="0 0 260 148" className={className} role="img" aria-label={`Animated schematic of ${id.replace(/_/g, ' ')}`}><Hatch />{S ? <S t={t} /> : null}</svg>
}
