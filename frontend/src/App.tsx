import { motion } from 'framer-motion'
import { createContext, lazy, ReactNode, Suspense, useCallback, useContext, useEffect, useState } from 'react'
import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Boxes, BrainCircuit, Calculator, ClipboardList, Database, Factory, FileText, GitCompareArrows, LayoutDashboard, LogOut, Menu, MessageSquareText, Moon, Settings2, SlidersHorizontal, Sun, Upload, X, Zap } from 'lucide-react'
import { api, getToken, setToken } from './lib/api'
import { cx, Loader, ToastHost } from './components/ui'

const Landing = lazy(() => import('./landing/Landing'))
const Login = lazy(() => import('./pages/Login'))
const P = {
  Overview: lazy(() => import('./pages/Overview')), Processes: lazy(() => import('./pages/Processes')), Estimator: lazy(() => import('./pages/Estimator')), Comparison: lazy(() => import('./pages/Comparison')), Models: lazy(() => import('./pages/Models')),
  Energy: lazy(() => import('./pages/Energy')), Optimization: lazy(() => import('./pages/Optimization')), Production: lazy(() => import('./pages/Production')), Resources: lazy(() => import('./pages/Resources')),
  Datasets: lazy(() => import('./pages/Datasets')), Assistant: lazy(() => import('./pages/Assistant')), Reports: lazy(() => import('./pages/Reports')), Settings: lazy(() => import('./pages/Settings')), Train: lazy(() => import('./pages/Train')),
}

export interface User { id: number; name: string; email: string; role: 'viewer' | 'engineer' | 'admin' }
const Auth = createContext<{ user: User | null; signIn: (t: string, u: User) => void; signOut: () => void; can: (r: User['role']) => boolean }>({ user: null, signIn: () => {}, signOut: () => {}, can: () => false })
export const useAuth = () => useContext(Auth)
const RANK = { viewer: 0, engineer: 1, admin: 2 }

export function useTheme() {
  const [theme, set] = useState(document.documentElement.dataset.theme || 'dark')
  const toggle = () => { const t = theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; try { localStorage.setItem('mip-theme', t) } catch { /* not persisted */ } set(t) }
  return { theme, toggle }
}

const NAV: { group: string; items: { to: string; label: string; icon: any }[] }[] = [
  { group: 'Plan', items: [{ to: 'overview', label: 'Overview', icon: LayoutDashboard }, { to: 'processes', label: 'Manufacturing Processes', icon: Factory }, { to: 'estimator', label: 'Time & Cost Estimator', icon: Calculator }, { to: 'comparison', label: 'Process Comparison', icon: GitCompareArrows }] },
  { group: 'Understand', items: [{ to: 'models', label: 'Model Intelligence', icon: BrainCircuit }, { to: 'train', label: 'Train a Model', icon: Upload }, { to: 'energy', label: 'Energy Intelligence', icon: Zap }, { to: 'optimization', label: 'Optimization', icon: SlidersHorizontal }, { to: 'datasets', label: 'Dataset Explorer', icon: Database }, { to: 'assistant', label: 'AI Assistant', icon: MessageSquareText }] },
  { group: 'Run', items: [{ to: 'production', label: 'Production Management', icon: ClipboardList }, { to: 'resources', label: 'Materials & Machines', icon: Boxes }, { to: 'reports', label: 'Reports', icon: FileText }, { to: 'settings', label: 'Settings', icon: Settings2 }] },
]

function Shell() {
  const { user, signOut } = useAuth()
  const { theme, toggle } = useTheme()
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  useEffect(() => { setOpen(false); window.scrollTo(0, 0) }, [loc.pathname])
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[236px_1fr]">
      <header className="lg:hidden sticky top-0 z-30 flex items-center justify-between h-14 px-4 bg-panel border-b"><Link to="/" className="font-head text-ink no-underline">Manufacturing Intelligence</Link><button className="btn btn-sm" aria-label="Open navigation" onClick={() => setOpen(true)}><Menu size={16} /></button></header>
      {open && <div className="lg:hidden fixed inset-0 bg-black/50 z-30" onClick={() => setOpen(false)} />}
      <aside className={cx('fixed lg:sticky top-0 left-0 z-40 h-screen w-[236px] bg-panel border-r flex flex-col transition-transform lg:translate-x-0 lg:visible', open ? 'translate-x-0' : '-translate-x-full invisible')}>
        <div className="flex justify-between items-start px-5 pt-5 pb-4">
          <Link to="/" className="font-head text-[15px] leading-tight text-ink no-underline hover:no-underline flex gap-3 items-center">
            <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden><path d="M2 24V2H8L13 11L18 2H24V24H19V11L13 21L7 11V24Z" fill="var(--amber-fill)" /></svg><span>Manufacturing<br />Intelligence</span></Link>
          <button className="lg:hidden btn btn-sm" aria-label="Close navigation" onClick={() => setOpen(false)}><X size={14} /></button>
        </div>
        <nav aria-label="Main" className="flex-1 overflow-y-auto pb-4">
          {NAV.map(g => (
            <div key={g.group} className="mt-3">
              <div className="px-5 pb-1 text-[12px] text-mute">{g.group}</div>
              {g.items.map(i => (
                <NavLink key={i.to} to={'/app/' + i.to} className={({ isActive }) => cx('relative flex items-center gap-3 pl-5 pr-3 h-[34px] text-[13px] no-underline hover:no-underline transition-colors', isActive ? 'text-ink bg-raised font-medium' : 'text-mute hover:text-ink')}>
                  {({ isActive }) => <>{isActive && <motion.span layoutId="rail" className="absolute left-0 inset-y-0 w-[3px] bg-amber" />}<i.icon size={15} aria-hidden className={isActive ? 'text-amber' : ''} />{i.label}</>}
                </NavLink>))}
            </div>))}
        </nav>
        <div className="border-t px-5 py-3 flex items-center justify-between gap-2">
          <div className="min-w-0"><div className="truncate text-[13px]">{user?.name}</div><div className="text-[12px] text-mute">{user?.role}</div></div>
          <div className="flex gap-1"><button className="btn btn-sm" onClick={toggle} aria-label={theme === 'dark' ? 'Use light theme' : 'Use dark theme'}>{theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}</button><button className="btn btn-sm" onClick={signOut} aria-label="Sign out"><LogOut size={14} /></button></div>
        </div>
      </aside>
      <main className="min-w-0"><div key={loc.pathname.split('/')[2]} className="enter"><Suspense fallback={<div className="px-8"><Loader /></div>}><Outlet /></Suspense></div></main>
    </div>
  )
}

function Private({ children }: { children: ReactNode }) {
  const { user } = useAuth(); const loc = useLocation()
  return user ? <>{children}</> : <Navigate to="/login" state={{ from: loc.pathname + loc.search }} replace />
}
function NotFound() { return <div className="px-8 py-16"><h1>Page not found</h1><p className="text-mute my-3">This address does not match any page.</p><Link className="btn" to="/app/overview">Open overview</Link></div> }

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(!getToken())
  const nav = useNavigate()
  useEffect(() => {
    if (getToken()) api.get<User>('/auth/me').then(setUser).catch(() => {}).finally(() => setReady(true))
    const out = () => setUser(null)
    window.addEventListener('mip-signed-out', out); return () => window.removeEventListener('mip-signed-out', out)
  }, [])
  const signOut = useCallback(() => { setToken(null); setUser(null); nav('/') }, [nav])
  const can = (r: User['role']) => !!user && RANK[user.role] >= RANK[r]
  if (!ready) return <div className="px-8"><Loader /></div>
  return (
    <Auth.Provider value={{ user, signIn: (t, u) => { setToken(t); setUser(u) }, signOut, can }}><ToastHost>
      <Suspense fallback={<div className="px-8"><Loader /></div>}>
        <Routes>
          <Route path="/" element={<Landing />} /><Route path="/login" element={<Login />} />
          <Route path="/app" element={<Private><Shell /></Private>}>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<P.Overview />} /><Route path="processes" element={<P.Processes />} /><Route path="estimator" element={<P.Estimator />} /><Route path="comparison" element={<P.Comparison />} /><Route path="models" element={<P.Models />} /><Route path="models/:id" element={<P.Models />} /><Route path="train" element={<P.Train />} />
            <Route path="energy" element={<P.Energy />} /><Route path="optimization" element={<P.Optimization />} /><Route path="production" element={<P.Production />} /><Route path="resources" element={<P.Resources />} /><Route path="datasets" element={<P.Datasets />} /><Route path="assistant" element={<P.Assistant />} /><Route path="reports" element={<P.Reports />} /><Route path="settings" element={<P.Settings />} /><Route path="*" element={<NotFound />} />
          </Route><Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense></ToastHost></Auth.Provider>
  )
}
