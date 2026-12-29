'use client'
import { useEffect, useRef, useState, type RefObject } from 'react'
import { pcAsset } from './pcAsset'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

// Hardware callouts share the generator's rear / floor / cable-side origin, in mm.
const part = (x: number, y: number, z: number) =>
  new THREE.Vector3(x - 226.5, y - 233, z - 115).multiplyScalar(0.00623)
const anchors = {
  cpu: part(143, 356, 208),
  gpu: part(82, 215, 185),
  ram: part(224, 337, 106),
  psu: part(88, 73, 221),
  case: part(406, 78, 226),
}
function disposeScene(root: THREE.Object3D) {
  const materials = new Set<THREE.Material>(),
    geometries = new Set<THREE.BufferGeometry>()
  root.traverse((object) => {
    if (object instanceof THREE.Mesh) {
      geometries.add(object.geometry)
      for (const material of [object.material].flat()) materials.add(material)
    }
  })
  geometries.forEach((g) => g.dispose())
  const textures = new Set<THREE.Texture>()
  materials.forEach((m) => {
    Object.values(m).forEach((value) => {
      if (value instanceof THREE.Texture) textures.add(value)
    })
    m.dispose()
  })
  textures.forEach((texture) => {
    texture.dispose()
    if (typeof ImageBitmap !== 'undefined' && texture.image instanceof ImageBitmap) texture.image.close()
  })
}

// Capture broad softboxes once. The result lights the PBR surfaces but never
// becomes the visible background. A 64px face is sufficient at this roughness.
function studio(renderer: THREE.WebGLRenderer, scene: THREE.Scene) {
  if (
    !renderer.extensions.has('EXT_color_buffer_float') &&
    !renderer.extensions.has('EXT_color_buffer_half_float')
  ) {
    const key = new THREE.DirectionalLight(0xfff8ea, 2.1)
    key.position.set(4, 6, 3)
    scene.add(key, new THREE.HemisphereLight(0xffffff, 0x75849b, 1.9))
    return
  }
  const room = new THREE.Scene()
  room.background = new THREE.Color(0.1, 0.11, 0.14)
  const panel = new THREE.PlaneGeometry()
  function softbox(x: number, y: number, z: number, w: number, h: number, tint: number, power: number) {
    const light = new THREE.Mesh(
      panel,
      new THREE.MeshBasicMaterial({ color: new THREE.Color(tint).multiplyScalar(power) }),
    )
    light.position.set(x, y, z)
    light.scale.set(w, h, 1)
    light.lookAt(0, 0, 0)
    room.add(light)
  }
  softbox(-3, 5, 4, 6, 4, 0xfff3e7, 12)
  softbox(5, 2, 2, 2, 6, 0xe1eeff, 7)
  softbox(-5, 1, -2, 1.7, 7, 0xcddfff, 8)
  softbox(1, 4, -4, 7, 1.6, 0xf1f5ff, 10)
  softbox(0.5, -2, 5, 4, 1, 0xaecbff, 2)
  const generator = new THREE.PMREMGenerator(renderer)
  try {
    const env = generator.fromScene(room, 0.035, 0.1, 20, { size: 64 })
    scene.environment = env.texture
    return env
  } finally {
    generator.dispose()
    disposeScene(room)
  }
}

function terrain(scene: THREE.Scene) {
  const floorY = part(0, 0, 0).y
  const geometry = new THREE.PlaneGeometry(30, 30, 32, 32)
  geometry.rotateX(-Math.PI / 2)
  const vertices = geometry.getAttribute('position')
  for (let i = 0; i < vertices.count; i++) {
    const x = vertices.getX(i),
      z = vertices.getZ(i)
    const distance = Math.min(1, Math.max(0, (Math.hypot(x, z) - 3) / 7))
    vertices.setY(
      i,
      floorY +
        distance *
          (0.8 * Math.sin(x * 0.65) + 0.58 * Math.cos(z * 0.8 + x * 0.42) + 0.24 * Math.sin(i * 31)),
    )
  }
  scene.add(
    new THREE.Mesh(
      geometry,
      new THREE.MeshBasicMaterial({
        color: 0x717783,
        wireframe: true,
        opacity: 0.15,
        transparent: true,
      }),
    ),
  )
}

export function PcScene({ stage }: { stage: RefObject<HTMLDivElement | null> }) {
  const mount = useRef<HTMLDivElement>(null)
  const [unavailable, setUnavailable] = useState(false)
  useEffect(() => {
    const host = mount.current!,
      frame = stage.current!
    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
    } catch {
      setUnavailable(true)
      return
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.25))
    renderer.domElement.setAttribute('aria-label', 'Rotatable PC model')
    delete host.dataset.loaded
    host.appendChild(renderer.domElement)
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0x000000)
    scene.fog = new THREE.FogExp2(0x000000, 0.07)
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 80)
    camera.position.set(3.94, 2.37, 5.41)
    const rotors: THREE.Object3D[] = []
    const phase = { value: 0 }
    // The LED meshes share a batch with the memory and the power switch.
    // Tint only the fan regions, in assembly space, without extra passes.
    function fanLighting(shader: THREE.WebGLProgramParametersWithUniforms) {
      shader.uniforms.fanPhase = phase
      shader.vertexShader = 'uniform float fanPhase;\n' + shader.vertexShader.replace(
        '#include <color_vertex>',
        `#include <color_vertex>
        vec3 p = (modelMatrix * vec4(position, 1.)).xyz;
        if ((p.x < -.18 || p.x > .96 || p.y < 0.) && p.y < 1.35) {
          vec3 wave = .5 + .5*cos(fanPhase + p.y*1.45 + p.z*.9 + vec3(0.,-2.0944,2.0944));
          vColor.rgb = vColor.b * (.08 + .92 * wave);
        }`,
      )
    }
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    let env: THREE.WebGLRenderTarget | undefined
    let blades: THREE.Material | undefined
    function syncMotion() {
      // Vertex alpha feathers the moving edges. A stopped rotor is fully solid.
      if (blades) {
        blades.transparent = !motion.matches
        blades.depthWrite = motion.matches
        blades.needsUpdate = true
      }
      dirty = true
      schedule()
    }
    const controller = new AbortController()
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
    async function loadModel() {
      try {
        const bytes = await pcAsset()
        if (controller.signal.aborted) return
        const model = await loader.parseAsync(bytes, '/models/')
        if (controller.signal.aborted) {
          disposeScene(model.scene)
          return
        }
        model.scene.traverse((object) => {
          if (object.name.startsWith('Rotor')) rotors.push(object)
          if (!(object instanceof THREE.Mesh)) return
          const material = object.material
          if (material.map)
            material.map.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy())
          if (!material.transparent && object.geometry.getAttribute('color')?.itemSize === 4) {
            // The fourth channel of opaque surfaces stores the baked visibility
            // of the surrounding studio. Occlude reflected light as well as paint.
            material.onBeforeCompile = (shader: THREE.WebGLProgramParametersWithUniforms) => {
              shader.fragmentShader = shader.fragmentShader.replace(
                '#include <opaque_fragment>',
                `
                outgoingLight *= vColor.a;
                #include <opaque_fragment>`,
              )
            }
          }
          if (['rotor', 'light', 'halo'].includes(material.name)) material.onBeforeCompile = fanLighting
          if (material.name === 'rotor') {
            blades = material
            material.forceSinglePass = true
          }
          if (material.name === 'halo') {
            material.blending = THREE.AdditiveBlending
            material.depthWrite = false
            object.renderOrder = 1
          }
          if (material.name === 'glass') {
            material.depthWrite = false
            object.renderOrder = 2
            material.onBeforeCompile = (shader: THREE.WebGLProgramParametersWithUniforms) => {
              shader.fragmentShader = shader.fragmentShader.replace(
                '#include <opaque_fragment>',
                `
                float incidence = abs(dot(normal, normalize(vViewPosition)));
                float grazing = pow(1.0-incidence, 4.0);
                vec3 ray = inverseTransformDirection(reflect(-normalize(vViewPosition), normal), viewMatrix);
                float strip = dot(ray, normalize(vec3(.91, .39, .37)));
                float reflection = smoothstep(-.34, -.30, strip) * (1.0 - smoothstep(-.30, -.09, strip));
                outgoingLight += vec3(.075, .09, .112)*reflection;
                diffuseColor.a = 0.093 + 0.48*grazing;
                #include <opaque_fragment>`,
              )
            }
          }
        })
        syncMotion()
        env = studio(renderer, scene)
        scene.add(model.scene)
        await renderer.compileAsync(scene, camera)
        if (controller.signal.aborted) return
        host.dataset.loaded = 'true'
        dirty = true
        schedule()
      } catch {
        if (!controller.signal.aborted) setUnavailable(true)
      }
    }
    loadModel()
    terrain(scene)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.target.y = -0.14
    controls.enablePan = false
    controls.enableDamping = true
    controls.minDistance = 3.8
    controls.maxDistance = 9
    controls.minPolarAngle = 0.3
    controls.maxPolarAngle = Math.PI * 0.56
    controls.autoRotateSpeed = 0.28
    let idleAfter = performance.now() + 5000,
      dragging = false,
      dirty = true
    controls.rotateSpeed = 0.55
    controls.addEventListener('change', () => {
      dirty = true
      schedule()
    })
    controls.addEventListener('start', () => {
      dragging = true
      schedule()
    })
    controls.addEventListener('end', () => {
      dragging = false
      idleAfter = performance.now() + 5000
    })
    const links = Object.entries(anchors).map(([id, point]) => {
      const node = frame.querySelector<SVGGElement>('[data-leader="' + id + '"]')!
      return {
        point,
        label: frame.querySelector<HTMLElement>('[data-component="' + id + '"]')!,
        line: node.querySelector('polyline')!,
        dot: node.querySelector('circle')!,
        left: id === 'cpu' || id === 'gpu' || id === 'psu',
        x: 0,
        y: 0,
      }
    })
    let tick = 0,
      last = 0,
      visible = true
    let width = 1,
      height = 1
    function resize() {
      width = host.clientWidth
      height = host.clientHeight
      if (!width || !height) return
      renderer.setSize(width, height, false)
      camera.aspect = width / height
      dirty = true
      schedule()
      camera.zoom = Math.min(1.0, camera.aspect * 1.05)
      camera.updateProjectionMatrix()
      const rect = host.getBoundingClientRect()
      for (const link of links) {
        const box = link.label.getBoundingClientRect()
        link.x = (link.left ? box.right : box.left) - rect.left
        link.y = (box.top + box.bottom) / 2 - rect.top
      }
    }
    const observer = new ResizeObserver(resize)
    observer.observe(host)
    links.forEach((link) => observer.observe(link.label))
    resize()
    const projected = new THREE.Vector3()
    let slowFrames = 0
    function draw(now: number) {
      tick = 0
      if (document.hidden || !visible || !host.dataset.loaded) return
      if (now - last < 1000 / 60 - 1) {
        schedule()
        return
      }
      if (!motion.matches || dragging) schedule()
      // Lower only the drawing buffer on devices that repeatedly miss the frame budget.
      if (!motion.matches && rotors.length && now - last > 90) slowFrames++
      else slowFrames = 0
      if (slowFrames >= 4 && renderer.getPixelRatio() > 0.8) {
        renderer.setPixelRatio(Math.max(0.8, renderer.getPixelRatio() - 0.25))
        slowFrames = 0
        dirty = true
      }
      controls.enableDamping = !motion.matches
      controls.dampingFactor = 0.14
      const delta = Math.min(0.065, (now - last) / 1000)
      last = now
      controls.autoRotate = !motion.matches && !dragging && now > idleAfter
      if (!motion.matches) {
        phase.value = (phase.value + delta * .82) % (Math.PI * 2)
        // Stay below half a blade spacing per frame to avoid apparent reversal.
        for (const rotor of rotors) {
          if (rotor.name.startsWith('RotorX'))
            rotor.rotation.x += Math.min(.337, delta * (rotor.name === 'RotorX4' ? 14.04 : 12.78))
          else rotor.rotation.y -= Math.min(.232, delta * 9.72)
        }
      }
      controls.update(delta)
      if (!dirty && (motion.matches || !rotors.length)) return
      renderer.render(scene, camera)
      // The fans spin independently. Only move the SVG anchors with the camera.
      if (!dirty) return
      dirty = false
      for (const l of links) {
        projected.copy(l.point).project(camera)
        const x = ((projected.x + 1) * width) / 2,
          y = ((1 - projected.y) * height) / 2
        const elbow = l.x + (l.left ? 1 : -1) * Math.min(30, width * 0.03)
        l.line.setAttribute(
          'points',
          l.x + ',' + l.y + ' ' + elbow + ',' + l.y + ' ' + x.toFixed(1) + ',' + y.toFixed(1),
        )
        l.dot.setAttribute('cx', x.toFixed(1))
        l.dot.setAttribute('cy', y.toFixed(1))
      }
    }
    function schedule() {
      if (!tick && !document.hidden && visible) tick = requestAnimationFrame(draw)
    }
    const intersection = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      schedule()
    })
    motion.addEventListener('change', syncMotion)
    intersection.observe(host)
    document.addEventListener('visibilitychange', schedule)
    schedule()
    return () => {
      motion.removeEventListener('change', syncMotion)
      cancelAnimationFrame(tick)
      observer.disconnect()
      intersection.disconnect()
      document.removeEventListener('visibilitychange', schedule)
      controls.dispose()
      controller.abort()
      env?.dispose()
      disposeScene(scene)
      renderer.dispose()
      renderer.forceContextLoss()
      renderer.domElement.remove()
    }
  }, [stage])
  return (
    <div className="pc-scene" ref={mount}>
      {unavailable && <small>3D view unavailable on this device.</small>}
    </div>
  )
}
