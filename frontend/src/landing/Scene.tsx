import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'

/** End mill profile extruded with a helical twist: real geometry, no downloaded model. */
function useTool() {
  return useMemo(() => {
    const s = new THREE.Shape(); const N = 96
    for (let i = 0; i <= N; i++) { const a = i / N * Math.PI * 2; const r = .3 + .2 * Math.pow(Math.abs(Math.cos(a * 2)), .55); i ? s.lineTo(Math.cos(a) * r, Math.sin(a) * r) : s.moveTo(r, 0) }
    const g = new THREE.ExtrudeGeometry(s, { depth: 2.1, steps: 70, bevelEnabled: false })
    const p = g.attributes.position, v = new THREE.Vector3()
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const a = v.z * 1.9, c = Math.cos(a), d = Math.sin(a); p.setXYZ(i, v.x * c - v.y * d, v.x * d + v.y * c, v.z) }
    g.computeVertexNormals(); g.rotateX(-Math.PI / 2); return g
  }, [])
}
const RANGE = 2.2
function Cell({ still }: { still: boolean }) {
  const tool = useRef<THREE.Group>(null!), spin = useRef<THREE.Group>(null!), slot = useRef<THREE.Mesh>(null!), chips = useRef<THREE.InstancedMesh>(null!), root = useRef<THREE.Group>(null!)
  const geo = useTool(); const m = useMemo(() => new THREE.Object3D(), [])
  useFrame(({ clock, pointer }) => {
    const t = still ? 3.1 : clock.elapsedTime
    const cyc = (t % 9) / 9, u = Math.min(cyc / .8, 1), x = -RANGE + u * 2 * RANGE, up = cyc > .8 ? Math.sin((cyc - .8) / .2 * Math.PI) : 0
    tool.current.position.set(cyc > .82 ? RANGE - (cyc - .82) / .18 * 2 * RANGE : x, .12 + up * .7, 0)
    spin.current.rotation.y = t * 14
    const w = Math.max((x + RANGE), .001) ; slot.current.scale.x = w; slot.current.position.x = -RANGE + w / 2
    for (let i = 0; i < 46; i++) {
      const p = (t * 1.5 + i * .137) % 1, a = i * 2.4
      m.position.set(x + Math.cos(a) * p * 1.3 - .2, .3 + p * 1.5 * Math.abs(Math.sin(a * 1.7)) - p * p * 1.6, Math.sin(a) * p * 1.3)
      m.rotation.set(t * 6 + i, i, t * 4); m.scale.setScalar(u < 1 && cyc < .8 ? (1 - p) : .0001); m.updateMatrix(); chips.current.setMatrixAt(i, m.matrix)
    }
    chips.current.instanceMatrix.needsUpdate = true
    if (!still) { root.current.rotation.y += ((-.48 + pointer.x * .16) - root.current.rotation.y) * .04; root.current.rotation.x += ((.02 - pointer.y * .05) - root.current.rotation.x) * .04 }
  })
  return (
    <group ref={root} rotation={[.02, -.48, 0]} position={[.9, -.7, 0]} scale={.82}>
      <mesh position={[0, -.55, 0]} receiveShadow castShadow><boxGeometry args={[6, 1, 3]} /><meshStandardMaterial color="#8f969e" metalness={.85} roughness={.34} /></mesh>
      <mesh ref={slot} position={[0, -.045, 0]}><boxGeometry args={[1, .012, 1]} /><meshStandardMaterial color="#dfe3e6" metalness={1} roughness={.16} /></mesh>
      {[-1.7, 1.7].map(z => <mesh key={z} position={[0, -.75, z * 1.06]} castShadow><boxGeometry args={[6.6, 1.1, .5]} /><meshStandardMaterial color="#2b2f34" metalness={.6} roughness={.55} /></mesh>)}
      <group ref={tool}><group ref={spin}>
        <mesh geometry={geo} castShadow position={[0, -.1, 0]}><meshStandardMaterial color="#c9ced3" metalness={1} roughness={.2} side={THREE.DoubleSide} /></mesh>
        <mesh position={[0, 2.5, 0]} castShadow><cylinderGeometry args={[.5, .5, 1, 40]} /><meshStandardMaterial color="#aab0b6" metalness={1} roughness={.25} /></mesh>
        <mesh position={[0, 3.2, 0]} castShadow><cylinderGeometry args={[.95, .7, .7, 6]} /><meshStandardMaterial color="#3a3f45" metalness={.8} roughness={.4} /></mesh>
      </group><mesh position={[0, 4.3, 0]}><cylinderGeometry args={[1.15, 1.15, 1.6, 48]} /><meshStandardMaterial color="#23262a" metalness={.6} roughness={.5} /></mesh></group>
      <instancedMesh ref={chips} args={[undefined, undefined, 46]}><boxGeometry args={[.13, .03, .05]} /><meshStandardMaterial color="#e8980f" metalness={.8} roughness={.3} emissive="#6b3d00" /></instancedMesh>
      <group position={[-2.9, .02, 1.4]}>{([[1, 0, 0, '#e8980f'], [0, 1, 0, '#54bee0'], [0, 0, 1, '#d8d4ca']] as const).map(([x, y, z, c]) => <mesh key={c} position={[x * .5, y * .5, z * .5]} rotation={[z ? Math.PI / 2 : 0, 0, x ? -Math.PI / 2 : 0]}><cylinderGeometry args={[.018, .018, 1]} /><meshBasicMaterial color={c} /></mesh>)}</group>
      <gridHelper args={[40, 80, '#3a4048', '#272b30']} position={[0, -1.3, 0]} />
    </group>
  )
}
/** Studio reflections generated in code; metal reads as black without something to reflect. */
function Studio() {
  const { gl, scene, invalidate } = useThree()
  useEffect(() => { const g = new THREE.PMREMGenerator(gl); const t = g.fromScene(new RoomEnvironment(), .04); scene.environment = t.texture; scene.environmentIntensity = .55; invalidate(); return () => { scene.environment = null; t.dispose(); g.dispose() } }, [gl, scene, invalidate])
  return null
}
export default function Scene({ still }: { still: boolean }) {
  return (
    <Canvas shadows dpr={[1, 1.6]} frameloop={still ? 'demand' : 'always'} camera={{ position: [0, 3.1, 8.4], fov: 38 }} gl={{ antialias: true, powerPreference: 'high-performance' }} aria-hidden>
      <color attach="background" args={['#111214']} /><fog attach="fog" args={['#111214', 11, 24]} />
      <Studio /><hemisphereLight args={['#cfd8e0', '#1b1c1e', .7]} /><spotLight position={[5, 9, 5]} intensity={240} angle={.5} penumbra={.7} castShadow shadow-mapSize={[1024, 1024]} /><pointLight position={[-6, 3, 3]} intensity={60} color="#54bee0" /><pointLight position={[2, 1, 4]} intensity={16} color="#ffb454" />
      <Cell still={still} />
    </Canvas>
  )
}
