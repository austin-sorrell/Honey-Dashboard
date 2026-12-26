import { useLayoutEffect, useRef } from 'react'

// The long arc stays circular. The last quarter bends inward to form the crescent.
function outline(day: number) {
  const r = 9 - 4.5 * day
  const edge = 12 + r
  const handle = 12 + r * 0.552285
  const x = 15 + (edge - 15) * day
  const y = 15 + (12 - r * 0.552285 - 15) * day
  return `M12 ${12-r} A${r} ${r} 0 1 0 ${edge} 12 C${x} ${y} ${9+(handle-9)*day} ${9+(12-r-9)*day} 12 ${12-r}Z`
}

export function AppearanceGlyph({light}: {light:boolean}) {
  const path = useRef<SVGPathElement>(null)
  const progress = useRef(Number(light))
  useLayoutEffect(()=>{
    const from = progress.current
    const to = Number(light)
    if (from === to) return
    const start = performance.now()
    let frame = 0
    const draw = (time:number) => {
      const t = Math.max(0, Math.min(1, (time-start)/360))
      progress.current = from + (to-from)*t*t*(3-2*t)
      path.current?.setAttribute('d', outline(progress.current))
      if (t < 1) frame = requestAnimationFrame(draw)
    }
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) draw(start+360)
    else frame = requestAnimationFrame(draw)
    return ()=>cancelAnimationFrame(frame)
  },[light])

  return <svg className="appearance-glyph" aria-hidden="true" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path ref={path} d={outline(0)}/>
    <g className="sun-rays">
      {Array.from({length:8},(_,i)=><path key={i} transform={`rotate(${45*i} 12 12)`} d="M12 1.5V4"/>)}
    </g>
  </svg>
}
