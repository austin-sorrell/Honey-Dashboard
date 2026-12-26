import { useRef, useState, type ReactNode } from 'react'

let lastTick = -Infinity
export function selectionTick() {
  const now = performance.now()
  if (now - lastTick < 180 || !navigator.vibrate || !matchMedia('(pointer:coarse)').matches) return
  lastTick = now
  navigator.vibrate(8)
}

export function PhoneDock({children}: {children: ReactNode}) {
  const [hidden, setHidden] = useState(false)
  const toggle = useRef<HTMLInputElement>(null)
  const drag = useRef<{id:number; start:number} | null>(null)
  const moved = useRef(false)

  function reset(el: HTMLElement) {
    drag.current = null
    el.removeAttribute('data-dragging')
    el.style.removeProperty('--pull')
  }

  return <div className="phone-dock" data-hidden={hidden}
    onPointerDown={e=>{
      if (!e.isPrimary || e.button !== 0) return
      moved.current = false
      if (e.target instanceof Element) e.target.setPointerCapture(e.pointerId)
      drag.current = {id:e.pointerId, start:e.clientY}
    }}
    onPointerMove={e=>{
      const d = drag.current
      if (!d || e.pointerId !== d.id) return
      const dy = e.clientY - d.start
      if (!moved.current && Math.abs(dy) < 7) return
      moved.current = true
      const el = e.currentTarget
      el.setPointerCapture(d.id)
      el.dataset.dragging = 'true'
      el.style.setProperty('--pull', Math.max(-56,Math.min(56,dy))+'px')
    }}
    onPointerCancel={e=>reset(e.currentTarget)}
    onLostPointerCapture={e=>{if (e.target===e.currentTarget) reset(e.currentTarget)}}
    onPointerUp={e=>{
      const d = drag.current
      if (!d || e.pointerId !== d.id) return
      const distance = (e.clientY - d.start) * (hidden ? -1 : 1)
      reset(e.currentTarget)
      if (moved.current && distance >= 24) toggle.current?.click()
    }}
    onClickCapture={e=>{
      if (moved.current && e.detail) {
        e.preventDefault()
        e.stopPropagation()
      }
    }}>
    <label className="dock-grip" title={hidden?'Show navigation':'Hide navigation'}>
      <input ref={toggle} type="checkbox" {...{switch:''}} role="switch"
        aria-label="Show navigation" checked={!hidden}
        onChange={e=>{setHidden(!e.target.checked); selectionTick()}}/>
    </label>
    <nav className="phone-tabs" aria-label="Quick navigation" inert={hidden}>
      {children}
    </nav>
  </div>
}
