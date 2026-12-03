import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { ArrowRight } from 'lucide-react'
import { Component, lazy, ReactNode, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../App'
import ProcessAnim, { ANIMATED } from '../process/ProcessAnim'

gsap.registerPlugin(ScrollTrigger)
const Scene = lazy(() => import('./Scene'))
class Safe extends Component<{ children: ReactNode; fallback: ReactNode }> { state = { bad: false }; static getDerivedStateFromError() { return { bad: true } } render() { return this.state.bad ? this.props.fallback : this.props.children } }
const NAMES: Record<string, string> = { cnc_machining: 'CNC machining', conventional_turning: 'Turning', milling: 'Milling', drilling: 'Drilling', grinding: 'Grinding', sheet_metal: 'Sheet metal', welding: 'Welding', injection_moulding: 'Injection moulding', compression_moulding: 'Compression moulding', plastic_extrusion: 'Extrusion', mixing_blending: 'Mixing', hydraulic_pressing: 'Hydraulic pressing' }

function Ruler() {
  return <svg className="ruler absolute left-0 right-0 bottom-0 h-[34px] w-full" aria-hidden preserveAspectRatio="none" viewBox="0 0 1200 34">{Array.from({ length: 121 }, (_, i) => <line key={i} x1={i * 10} x2={i * 10} y1="34" y2={i % 10 ? (i % 5 ? 27 : 22) : 14} stroke="#5d646c" strokeWidth="1" />)}</svg>
}

export default function Landing() {
  const { user } = useAuth()
  const root = useRef<HTMLDivElement>(null)
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches
  const [facts, setFacts] = useState<{ processes: number; models: number; datasets: number; records: number; weak: number } | null>(null)
  useEffect(() => { fetch('/api/public/facts').then(r => r.ok ? r.json() : null).then(setFacts).catch(() => {}) }, [])
  useEffect(() => { document.title = 'Manufacturing Intelligence Platform' }, [])
  useLayoutEffect(() => {
    if (still) return
    const c = gsap.context(() => {
      gsap.timeline({ defaults: { ease: 'power3.out' } }).from('.hl span', { yPercent: 110, duration: 1, stagger: .12, delay: .15 }).from('.hs', { opacity: 0, y: 18, duration: .7, stagger: .1 }, '-=.5').from('.ruler line', { scaleY: 0, transformOrigin: 'bottom', duration: .5, stagger: .004 }, '-=1')
      gsap.to('.stage', { yPercent: 16, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } })
      gsap.to('.herotext', { yPercent: -22, opacity: .15, ease: 'none', scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true } })
      gsap.utils.toArray<HTMLElement>('.rise').forEach(e => gsap.from(e, { opacity: 0, y: 34, duration: .7, scrollTrigger: { trigger: e, start: 'top 88%' } }))
      gsap.utils.toArray<SVGPathElement>('.draw').forEach(e => { const l = e.getTotalLength(); gsap.fromTo(e, { strokeDasharray: l, strokeDashoffset: l }, { strokeDashoffset: 0, ease: 'none', scrollTrigger: { trigger: e, start: 'top 80%', end: 'bottom 45%', scrub: true } }) })
    }, root)
    return () => c.revert()
  }, [still])
  useLayoutEffect(() => {
    if (!facts || still) return
    const c = gsap.context(() => gsap.utils.toArray<HTMLElement>('[data-count]').forEach(e => { const o = { v: 0 }; gsap.to(o, { v: Number(e.dataset.count), duration: 1.3, ease: 'power2.out', scrollTrigger: { trigger: e, start: 'top 92%' }, onUpdate: () => { e.textContent = Math.round(o.v).toLocaleString('en-IN') } }) }), root)
    ScrollTrigger.refresh(); return () => c.revert()
  }, [facts, still])
  const go = user ? '/app/overview' : '/login'
  return (
    <div ref={root} data-theme="dark" className="bg-[#111214] text-[#eeeae2] overflow-x-clip">
      <header className="absolute z-20 inset-x-0 top-0 flex justify-between items-center px-6 lg:px-12 h-20"><span className="font-head">Manufacturing Intelligence</span><Link className="btn" to={go}>{user ? 'Open workspace' : 'Sign in'}</Link></header>
      <section className="hero relative h-[100svh] min-h-[620px] overflow-hidden">
        <div className="stage absolute inset-0 lg:left-[34%] opacity-50 lg:opacity-100"><Safe fallback={<div className="h-full grid place-items-center p-10"><ProcessAnim id="cnc_machining" className="w-full max-w-[640px]" /></div>}><Suspense fallback={null}><Scene still={still} /></Suspense></Safe></div>
        <div className="absolute inset-0 pointer-events-none bg-gradient-to-r from-[#111214] via-[#111214]/75 lg:via-[#111214]/30 to-transparent" />
        <div className="herotext relative z-10 h-full flex flex-col justify-center px-6 lg:px-12 max-w-[1000px]">
          <h1 className="font-head font-medium text-[clamp(40px,6.6vw,92px)] leading-[.98] tracking-[-.03em]">{['Know the time,', 'cost and energy', 'before the cut.'].map(l => <span key={l} className="hl block overflow-hidden pb-[.08em]"><span className="block">{l}</span></span>)}</h1>
          <p className="hs mt-7 max-w-[52ch] text-[17px] text-[#c4c2bb]">Engineering calculations and measured-data models for twelve manufacturing processes, each result shown with its formula, its source and its limits.</p>
          <div className="hs mt-8 flex gap-3"><Link className="btn btn-main h-11 px-5 text-[14px]" to={go}>Start an estimate <ArrowRight size={16} /></Link><a className="btn h-11 px-5 text-[14px]" href="#processes">See the processes</a></div>
        </div><Ruler />
      </section>

      <section id="processes" className="px-6 lg:px-12 py-24 max-w-[1500px] mx-auto">
        <h2 className="rise font-head text-[clamp(28px,3.4vw,46px)] tracking-tight leading-tight max-w-[22ch]">Twelve processes, each with its own physics</h2>
        <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-4 border-t border-l border-[#34383e]">
          {ANIMATED.map(id => <Link to={user ? `/app/estimator?process=${id}` : '/login'} key={id} className="rise group border-r border-b border-[#34383e] p-5 text-[#eeeae2] no-underline hover:no-underline hover:bg-[#191b1e] transition-colors"><ProcessAnim id={id} className="w-full" /><div className="mt-3 flex justify-between text-[15px] font-head">{NAMES[id]}<ArrowRight size={16} className="opacity-0 -translate-x-2 group-hover:opacity-100 group-hover:translate-x-0 transition-all text-[#f0a428]" /></div></Link>)}
        </div>
      </section>

      <section className="px-6 lg:px-12 py-24 border-t border-[#34383e] graph">
        <div className="max-w-[1400px] mx-auto grid lg:grid-cols-[1fr_1.3fr] gap-14 items-center">
          <div className="rise"><h2 className="font-head text-[clamp(28px,3.4vw,46px)] tracking-tight leading-tight">Nothing is hidden behind a score</h2><p className="mt-5 text-[#c4c2bb] text-[16px] max-w-[52ch]">Physics does the quoting. Machine learning cross-checks it only where real, documented data exists, with an interval and a warning when your job lies outside what the model has seen. Weak models are labelled weak.</p></div>
          <svg viewBox="0 0 640 300" className="w-full" role="img" aria-label="Inputs pass through process physics to time, energy and cost; trained models cross-check the result">
            <g fill="none" stroke="#f0a428" strokeWidth="2"><path className="draw" d="M120 150H220" /><path className="draw" d="M340 150C390 150 380 60 440 60" /><path className="draw" d="M340 150H440" /><path className="draw" d="M340 150C390 150 380 240 440 240" /></g><path className="draw" d="M70 180V270H280V182" fill="none" stroke="#54bee0" strokeWidth="1.5" />
            {([[20, 120, 100, 60, 'Inputs'], [220, 120, 120, 60, 'Physics'], [440, 34, 150, 52, 'Time'], [440, 124, 150, 52, 'Energy'], [440, 214, 150, 52, 'Cost']] as const).map(([x, y, w, h, l]) => <g key={l}><rect x={x} y={y} width={w} height={h} fill="#191b1e" stroke="#5d646c" /><text x={x + w / 2} y={y + h / 2 + 5} textAnchor="middle" fill="#eeeae2" fontSize="16" fontFamily="Space Grotesk">{l}</text></g>)}<text x="176" y="262" textAnchor="middle" fill="#54bee0" fontSize="12" fontFamily="IBM Plex Mono">measured-data models</text>
          </svg>
        </div>
      </section>

      {facts && <section className="px-6 lg:px-12 py-20 border-t border-[#34383e]"><dl className="max-w-[1400px] mx-auto grid grid-cols-2 lg:grid-cols-5 gap-y-8">
        {([['Processes', facts.processes], ['Real datasets in use', facts.datasets], ['Records used for modelling', facts.records], ['Models trained', facts.models], ['of those labelled weak', facts.weak]] as const).map(([l, v]) => <div key={l} className="border-l-2 border-[#f0a428] pl-4"><dd data-count={v} className="font-mono text-[34px] leading-none">{v.toLocaleString('en-IN')}</dd><dt className="text-[#9aa0a8] mt-2 text-[13px]">{l}</dt></div>)}</dl></section>}
      <footer className="px-6 lg:px-12 py-10 border-t border-[#34383e] flex flex-wrap gap-5 justify-between items-center text-[#9aa0a8] text-[13px]"><span>Estimates are engineering calculations and are not validated on a production line.</span><Link className="btn" to={go}>{user ? 'Open workspace' : 'Sign in'}</Link></footer>
    </div>
  )
}
