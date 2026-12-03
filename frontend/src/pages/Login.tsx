import { FormEvent, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../App'
import { Input, Load, Notice } from '../components/ui'
import { api, useFetch } from '../lib/api'
import ProcessAnim from '../process/ProcessAnim'

export default function Login() {
  const { user, signIn } = useAuth()
  const st = useFetch('/auth/status')
  const loc = useLocation() as any
  const [mode, setMode] = useState<'in' | 'up' | null>(null)
  const [f, setF] = useState({ email: '', name: '', password: '', setup_code: '' })
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to={loc.state?.from ?? '/app/overview'} replace />
  const up = mode ? mode === 'up' : st.data ? !st.data.has_users : false
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value })
  async function go(e: FormEvent) {
    e.preventDefault(); setErr(null)
    if (up && f.password.length < 10) return setErr('Use at least 10 characters for the password.')
    setBusy(true)
    try { const r = up ? await api.post('/auth/register', f) : await api.post('/auth/login', new URLSearchParams({ username: f.email, password: f.password })); signIn(r.access_token, r.user) }
    catch (x: any) { setErr(x.message) } finally { setBusy(false) }
  }
  return (
    <div className="min-h-screen grid lg:grid-cols-[1.2fr_1fr]">
      <div className="hidden lg:grid graph border-r place-items-center p-16"><ProcessAnim id="conventional_turning" className="w-full max-w-[620px]" /></div>
      <div className="grid place-items-center p-6"><div className="w-full max-w-[360px]">
        <Link to="/" className="text-[13px]">Back to the start page</Link>
        <Load q={st}>{() => <form onSubmit={go} className="mt-6 grid gap-4" noValidate>
          <h1>{up ? (st.data.has_users ? 'Create an account' : 'Set up the first account') : 'Sign in'}</h1>
          {up && <p className="text-mute">{st.data.has_users ? st.data.default_role === 'engineer' ? 'New accounts can calculate and save. Saved work is visible to everyone using this site.' : 'New accounts can view and calculate. An administrator grants edit rights.' : 'No account exists yet. The first one becomes the administrator.'}</p>}
          {up && <Input label="Name" value={f.name} onChange={set('name')} autoComplete="name" />}
          <Input label="Email" type="email" value={f.email} onChange={set('email')} autoComplete="username" />
          <Input label="Password" type="password" value={f.password} onChange={set('password')} autoComplete={up ? 'new-password' : 'current-password'} help={up ? 'At least 10 characters.' : undefined} />
          {up && !st.data.has_users && st.data.needs_setup_code && <Input label="Setup code" type="text" name="setup-code" spellCheck={false} autoComplete="off" value={f.setup_code} onChange={set('setup_code')} help="Four groups of five characters, such as 1a2b3-4c5d6-7e8f9-0a1b2." />}
          {err && <Notice tone="bad">{err}</Notice>}
          <button className="btn btn-main" disabled={busy || !f.email || !f.password || (up && !f.name)}>{busy ? 'Working' : up ? 'Create account' : 'Sign in'}</button>
          {st.data.has_users && st.data.allow_registration && <button type="button" className="text-cyan text-[13px] text-left hover:underline" onClick={() => { setMode(up ? 'in' : 'up'); setErr(null) }}>{up ? 'I already have an account' : 'Create an account'}</button>}
        </form>}</Load>
      </div></div>
    </div>
  )
}
