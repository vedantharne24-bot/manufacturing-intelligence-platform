import { Canvas, useThree } from '@react-three/fiber'
import { useEffect, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'
import { useAuth } from '../App'
import { api, Dict, n, ProcessInfo, useFetch } from '../lib/api'
import { Confirm, Empty, Load, Loader, Notice, useAction } from './ui'

function Orbit() {
  const { camera, gl, invalidate } = useThree()
  useEffect(() => { const c = new OrbitControls(camera, gl.domElement); c.addEventListener('change', () => invalidate()); return () => c.dispose() }, [camera, gl, invalidate])
  return null
}
export function Viewer({ id }: { id: number }) {
  const [geo, setGeo] = useState<THREE.BufferGeometry | null>(null); const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let live = true; setGeo(null); setErr(null)
    api.blob(`/cad/${id}/mesh`).then(b => b.arrayBuffer()).then(a => { const g = new STLLoader().parse(a); g.center(); g.computeVertexNormals(); g.computeBoundingSphere(); if (live) setGeo(g) }).catch(e => live && setErr(e.message))
    return () => { live = false }
  }, [id])
  if (err) return <Notice tone="bad">{err}</Notice>
  if (!geo) return <Loader label="Loading the mesh" />
  const r = geo.boundingSphere?.radius || 1
  return <div className="h-[300px] border rounded bg-[#15171a]"><Canvas frameloop="demand" camera={{ position: [r * 1.5, r * 1.2, r * 1.9], near: r / 100, far: r * 30, fov: 40 }}><hemisphereLight args={['#fff', '#333', 1.4]} /><directionalLight position={[r * 3, r * 4, r * 2]} intensity={2} /><mesh geometry={geo}><meshStandardMaterial color="#b8bec4" metalness={.55} roughness={.4} /></mesh><Orbit /></Canvas></div>
}

/** Only fields whose meaning matches a measured quantity are offered, and the user decides. */
function mapping(p: ProcessInfo | undefined, g: Dict): Dict<number> {
  if (!p) return {}
  const [a, b, c] = [...g.bbox_mm].sort((x: number, y: number) => y - x).map((x: number) => +x.toFixed(2))
  const has = (k: string) => p.fields.some(f => f.key === k), out: Dict<number> = {}
  const put = (k: string, v: number | null) => { if (v !== null && has(k)) out[k] = +v.toFixed(3) }
  if (p.id === 'cnc_machining') put('stock_volume', g.bbox_volume_cm3)
  if (p.id === 'milling' || p.id === 'grinding') { put('workpiece_length', a); put('workpiece_width', b); put('grinding_width', b); put('workpiece_height', c) }
  if (p.id === 'conventional_turning') { put('workpiece_length', a); put('workpiece_diameter', b) }
  if (p.id === 'sheet_metal') { put('sheet_length', a); put('sheet_width', b); put('thickness', c) }
  return out
}

export default function CadPanel({ process, onUse }: { process?: ProcessInfo; onUse?: (v: Dict<number>) => void }) {
  const { can } = useAuth(); const list = useFetch<any[]>('/cad'); const [sel, setSel] = useState<any>(null); const [del, setDel] = useState<any>(null); const act = useAction()
  const cur = sel ?? list.data?.[0]
  const up = (f?: File) => f && act.run(async () => { const fd = new FormData(); fd.append('file', f); const r = await api.post('/cad', fd); setSel(r); list.reload() }, 'Part measured')
  const g = cur?.geometry, map = g ? mapping(process, g) : {}
  return <div>
    <div className="flex flex-wrap gap-3 items-center mb-4"><label className={'btn btn-main ' + (can('engineer') && !act.busy ? 'cursor-pointer' : 'opacity-45 pointer-events-none')}>{act.busy ? 'Measuring' : 'Upload STEP or STL'}<input type="file" accept=".stl,.step,.stp" className="sr-only" disabled={!can('engineer') || act.busy} onChange={e => { up(e.target.files?.[0]); e.target.value = '' }} /></label>
      {!!list.data?.length && <select aria-label="Uploaded parts" className="inp !w-auto" value={cur?.id ?? ''} onChange={e => setSel(list.data!.find(x => x.id === +e.target.value))}>{list.data.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select>}
      {cur && can('engineer') && <button className="btn btn-bad" onClick={() => setDel(cur)}>Delete part</button>}</div>
    <Load q={list}>{() => !cur ? <Empty title="No part uploaded">Upload a STEP or STL file to read its size, volume and area. The process is never guessed from geometry.</Empty> : <div className="grid md:grid-cols-[1.2fr_1fr] gap-5">
      <Viewer id={cur.id} />
      <div className="text-[13px]"><dl className="grid grid-cols-2 gap-y-2">{([['Format', g.format], ['Units', g.units], ['Bounding box', g.bbox_mm.map((x: number) => n(x, 2)).join(' × ') + ' mm'], ['Volume', g.volume_cm3 === null ? 'not available' : `${n(g.volume_cm3, 3)} cm³`], ['Surface area', `${n(g.area_cm2, 2)} cm²`], ['Bodies', g.bodies], ['Fill of bounding box', g.fill_ratio === null ? '–' : `${n(g.fill_ratio * 100, 1)} %`], ['Planar area', `${n(g.planar_area_share * 100, 1)} %`], ['Through features', g.through_hole_estimate ?? '–'], ['Triangles', n(g.triangles, 0)]] as const).map(([a, b]) => <div key={a} className="contents"><dt className="text-mute">{a}</dt><dd className="num">{b}</dd></div>)}</dl>
        <ul className="mt-3 text-[12px] text-mute list-disc pl-4">{g.notes.map((x: string) => <li key={x}>{x}</li>)}</ul>
        {onUse && Object.keys(map).length > 0 && <div className="mt-4"><p className="mb-2">Copy into {process!.name}: {Object.entries(map).map(([k, v]) => `${process!.fields.find(f => f.key === k)!.label} ${v}`).join(', ')}</p><button className="btn" onClick={() => onUse(map)}>Use these dimensions</button></div>}
      </div></div>}</Load>
    {del && <Confirm title="Delete part" text={`Delete ${del.name} and its measurements?`} action="Delete part" onNo={() => setDel(null)} onYes={() => act.run(async () => { await api.del(`/cad/${del.id}`); setDel(null); setSel(null); list.reload() }, 'Part deleted')} />}
  </div>
}
