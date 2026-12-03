import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, Info, OctagonX, X } from 'lucide-react'
import { createContext, ReactNode, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { STATUS } from '../lib/api'

export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(' ')

export function Page({ no, title, lead, actions, children }: { no: number; title: string; lead?: string; actions?: ReactNode; children: ReactNode }) {
  useEffect(() => { document.title = `${title} · Manufacturing Intelligence` }, [title])
  return (
    <div className="max-w-[1480px] mx-auto px-5 lg:px-8 py-7">
      <div className="flex flex-wrap gap-x-8 gap-y-4 items-end justify-between border-b-2 border-ink/80 pb-4 mb-7">
        <div className="flex gap-5 items-end">
          <span aria-hidden className="num text-[34px] leading-none text-amber">{String(no).padStart(2, '0')}</span>
          <div><h1>{title}</h1>{lead && <p className="text-mute max-w-[72ch] mt-1">{lead}</p>}</div>
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
      {children}
    </div>
  )
}

export function Section({ title, note, right, children, className }: { title: string; note?: ReactNode; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx('mb-9', className)}>
      <div className="flex flex-wrap items-baseline justify-between gap-3 mb-3"><h2>{title}</h2>{right}</div>
      {note && <p className="text-mute text-[13px] mb-3 max-w-[90ch]">{note}</p>}
      {children}
    </section>
  )
}

/** A row of figures divided by rules, like the dimension table on a drawing. */
export function Figures({ items }: { items: { label: string; value: ReactNode; sub?: ReactNode; accent?: boolean }[] }) {
  return (
    <dl className="grid grid-cols-2 md:grid-cols-[repeat(auto-fit,minmax(150px,1fr))] border-y">
      {items.map(i => (
        <div key={i.label} className="py-3 pr-4 min-w-0">
          <dt className="text-[12px] text-mute">{i.label}</dt>
          <dd className={cx('num text-[21px] leading-snug break-words', i.accent && 'text-amber')}>{i.value}</dd>
          {i.sub && <div className="text-[12px] text-mute">{i.sub}</div>}
        </div>
      ))}
    </dl>
  )
}

const TONE = { ok: 'text-ok border-ok/50', amber: 'text-amber border-amber/50', bad: 'text-bad border-bad/50', cyan: 'text-cyan border-cyan/50', mute: 'text-mute border-line' }
const TICON = { ok: CheckCircle2, amber: AlertTriangle, bad: OctagonX, cyan: Info, mute: Info }
export function Tag({ tone = 'mute', children, title, icon = true }: { tone?: keyof typeof TONE; children: ReactNode; title?: string; icon?: boolean }) {
  const I = TICON[tone]
  return <span title={title} className={cx('inline-flex items-center gap-1 px-1.5 h-[22px] rounded border text-[12px] whitespace-nowrap', TONE[tone])}>{icon && <I size={12} aria-hidden />}{children}</span>
}
export const ModelStatus = ({ s }: { s: string }) => { const x = STATUS[s] ?? { label: s, tone: 'mute' as const, text: '' }; return <Tag tone={x.tone} title={x.text}>{x.label}</Tag> }

export function Notice({ tone = 'cyan', children }: { tone?: 'ok' | 'amber' | 'bad' | 'cyan'; children: ReactNode }) {
  const I = TICON[tone]
  return <div role={tone === 'bad' ? 'alert' : 'note'} className={cx('flex gap-2.5 border rounded px-3 py-2.5 text-[13px] bg-panel', TONE[tone])}><I size={16} className="mt-0.5 shrink-0" aria-hidden /><div className="text-ink min-w-0">{children}</div></div>
}

/** Loader: an indicator needle sweeping a dial, rather than a spinner ring. */
export function Loader({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 text-mute py-8">
      <svg width="30" height="30" viewBox="-15 -15 30 30" aria-hidden>
        <circle r="13" fill="none" stroke="currentColor" strokeOpacity=".4" />
        {Array.from({ length: 12 }, (_, i) => <line key={i} y1="-13" y2="-10" stroke="currentColor" transform={`rotate(${i * 30})`} />)}
        <g style={{ animation: 'spin 1.6s cubic-bezier(.6,0,.4,1) infinite' }}><line y1="3" y2="-9" stroke="var(--amber-fill)" strokeWidth="2" /></g>
      </svg>{label}
    </div>
  )
}
export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return <div className="graph border border-dashed rounded px-6 py-10"><h3>{title}</h3><p className="text-mute max-w-[60ch] mt-1">{children}</p>{action && <div className="mt-4">{action}</div>}</div>
}
export function Load({ q, children, label }: { q: { loading: boolean; error: string | null; data: any; reload: () => void }; children: () => ReactNode; label?: string }) {
  if (q.error) return <Notice tone="bad">{q.error} <button className="btn btn-sm ml-2" onClick={q.reload}>Try again</button></Notice>
  if (!q.data) return <Loader label={label} />
  return <>{children()}</>
}

export function Input({ label, unit, error, help, ...p }: { label: string; unit?: string; error?: string | null; help?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId()
  return (
    <div className="min-w-0">
      <label className="lab" htmlFor={id}>{label}{p.required === false && <span className="opacity-70"> (optional)</span>}</label>
      <div className="relative">
        <input id={id} {...p} required={undefined} className={cx('inp', p.type === 'number' && 'num', unit && 'pr-16', p.className)} aria-invalid={!!error} aria-describedby={error || help ? id + 'h' : undefined} />
        {unit && <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[12px] text-mute num pointer-events-none">{unit}</span>}
      </div>
      {(error || help) && <p id={id + 'h'} className={cx('text-[12px] mt-1', error ? 'text-bad' : 'text-mute')}>{error || help}</p>}
    </div>
  )
}
export function Select({ label, options, error, ...p }: { label: string; options: { value: string | number; label: string; disabled?: boolean }[]; error?: string | null } & React.SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId()
  return (
    <div className="min-w-0"><label className="lab" htmlFor={id}>{label}</label>
      <select id={id} {...p} className="inp" aria-invalid={!!error}>{options.map(o => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>)}</select>
      {error && <p className="text-[12px] mt-1 text-bad">{error}</p>}
    </div>
  )
}
export function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return <label className="flex items-center gap-2 text-[13px] cursor-pointer min-h-[28px]"><input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)} className="size-4 accent-[var(--amber-fill)]" />{label}</label>
}
export function Tabs<T extends string>({ value, onChange, tabs, label }: { value: T; onChange: (v: T) => void; tabs: { id: T; label: string }[]; label: string }) {
  return (
    <div role="tablist" aria-label={label} className="flex flex-wrap gap-x-5 border-b mb-5">
      {tabs.map(t => (
        <button key={t.id} role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)} className={cx('relative py-2 text-[13px] font-medium transition-colors', value === t.id ? 'text-ink' : 'text-mute hover:text-ink')}>
          {t.label}{value === t.id && <motion.span layoutId={'tab' + label} className="absolute inset-x-0 -bottom-px h-[2px] bg-amber" />}
        </button>
      ))}
    </div>
  )
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null)
  const still = useReducedMotion()
  const close = useRef(onClose); close.current = onClose
  useEffect(() => {
    const prev = document.activeElement as HTMLElement
    const f = () => [...(ref.current?.querySelectorAll<HTMLElement>('button,input,select,textarea,a[href]') ?? [])].filter(e => !e.hasAttribute('disabled'))
    ;(f().find(e => e.matches('input,select,textarea')) ?? f()[0])?.focus()
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close.current()
      if (e.key === 'Tab') { const l = f(); if (!l.length) return; if (e.shiftKey && document.activeElement === l[0]) { e.preventDefault(); l[l.length - 1].focus() } else if (!e.shiftKey && document.activeElement === l[l.length - 1]) { e.preventDefault(); l[0].focus() } }
    }
    document.addEventListener('keydown', k)
    return () => { document.removeEventListener('keydown', k); prev?.focus?.() }
  }, [])
  return createPortal(
    <motion.div className="fixed inset-0 z-50 bg-black/55 grid place-items-center p-4 overflow-y-auto" initial={{ opacity: 0 }} animate={{ opacity: 1 }} onMouseDown={e => e.target === e.currentTarget && onClose()}>
      <motion.div ref={ref} role="dialog" aria-modal aria-label={title} initial={still ? false : { y: 14, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ duration: .2 }} className={cx('panel w-full shadow-2xl', wide ? 'max-w-[860px]' : 'max-w-[460px]')}>
        <div className="flex justify-between items-center border-b px-5 py-3"><h2>{title}</h2><button className="btn btn-sm" aria-label="Close" onClick={onClose}><X size={15} /></button></div>
        <div className="p-5">{children}</div>
      </motion.div>
    </motion.div>, document.body)
}
export function Confirm({ title, text, action, onYes, onNo }: { title: string; text: string; action: string; onYes: () => void; onNo: () => void }) {
  return <Modal title={title} onClose={onNo}><p className="mb-5">{text}</p><div className="flex justify-end gap-2"><button className="btn" onClick={onNo}>Keep it</button><button className="btn btn-bad" onClick={onYes}>{action}</button></div></Modal>
}

const Toast = createContext<(m: string, bad?: boolean) => void>(() => {})
export const useToast = () => useContext(Toast)
export function ToastHost({ children }: { children: ReactNode }) {
  const [list, set] = useState<{ id: number; m: string; bad?: boolean }[]>([])
  const push = useCallback((m: string, bad?: boolean) => { const id = Date.now() + Math.random(); set(l => [...l, { id, m, bad }]); setTimeout(() => set(l => l.filter(x => x.id !== id)), bad ? 7000 : 3500) }, [])
  return <Toast.Provider value={push}>{children}
    <div aria-live="polite" className="fixed right-5 bottom-5 z-[60] flex flex-col gap-2 max-w-[360px]">
      <AnimatePresence>{list.map(t => <motion.div key={t.id} initial={{ x: 30, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ opacity: 0 }}><Notice tone={t.bad ? 'bad' : 'ok'}>{t.m}</Notice></motion.div>)}</AnimatePresence>
    </div></Toast.Provider>
}

/** Runs an async action with a busy flag and an error toast. */
export function useAction() {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const run = useCallback(async (f: () => Promise<any>, done?: string) => {
    setBusy(true)
    try { const r = await f(); if (done) toast(done); return r } catch (e: any) { toast(e.message, true) } finally { setBusy(false) }
  }, [toast])
  return { busy, run }
}
export const Scroll = ({ children }: { children: ReactNode }) => <div className="overflow-x-auto" tabIndex={0}>{children}</div>
